"""Exercise the real Web Worker and bundled SQLite engine in Chromium."""

import json
import os
import threading
import unittest
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PROJECT = "/Rose-query-sql-playground"


class QuietHandler(SimpleHTTPRequestHandler):
    # Mount the repository at the same subpath as the public GitHub Pages site.
    def translate_path(self, path):
        return super().translate_path(path.removeprefix(PROJECT))

    def log_message(self, *args):
        pass


class Playground(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        handler = partial(QuietHandler, directory=str(ROOT))
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        cls.addClassCleanup(server.server_close)
        cls.addClassCleanup(server.shutdown)
        cls.url = f"http://127.0.0.1:{server.server_port}{PROJECT}/"
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        cls.browser = playwright.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.page = self.browser.new_page()
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(4000)
        self.page.goto(self.url)
        self.status = self.page.locator("#status")
        self.result = self.page.locator("#results")
        self.sql = self.page.locator("#sql")
        expect(self.result.locator("table")).to_have_count(1)

    def run_query(self, sql):
        self.sql.fill(sql)
        self.page.click("#run")
        expect(self.page.locator("#run")).to_be_enabled()

    def rows(self):
        return self.result.locator("tbody tr").evaluate_all(
            "rows => rows.map(row => [...row.cells].map(cell => cell.textContent))"
        )

    def load_example(self, number):
        self.page.locator(".challenge").nth(number - 1).click()
        self.page.click("#solution")
        return self.sql.input_value()

    def test_theme_switch_keeps_the_current_exercise_and_database(self):
        self.run_query("CREATE TABLE notes(id INTEGER); INSERT INTO notes VALUES (7)")
        answer = self.load_example(3)
        self.run_query(answer)
        self.page.click("#check")
        feedback = self.page.locator("#feedback")
        expect(feedback).to_have_class("match")
        rows = self.rows()
        html = self.page.locator("html")
        expect(html).to_have_attribute("data-theme", "rose")
        backgrounds = set()
        self.page.click("#theme-picker summary")
        for theme, mode in (("peach", "light"), ("mint", "light"),
                            ("midnight", "dark"), ("rose", "dark")):
            with self.subTest(theme=theme):
                self.page.locator(f'input[name="theme"][value="{theme}"]').check()
                expect(html).to_have_attribute("data-theme", theme)
                expect(html).to_have_css("color-scheme", mode)
                backgrounds.add(self.page.evaluate("getComputedStyle(document.body).backgroundColor"))
                expect(self.sql).to_have_value(answer)
                expect(feedback).to_have_class("match")
                self.assertEqual(self.rows(), rows)
        self.assertEqual(len(backgrounds), 4)
        self.run_query("SELECT * FROM notes")
        self.assertEqual(self.rows(), [["7"]])
        expect(self.page.locator("#theme-picker fieldset")).to_be_hidden()

    def test_theme_keyboard_navigation_and_saved_choice(self):
        toggle = self.page.locator("#theme-picker summary")
        toggle.press("Enter")
        self.page.keyboard.press("Tab")
        self.page.keyboard.press("ArrowDown")
        expect(self.page.get_by_role("radio", name="Peach Sorbet Light")).to_be_checked()
        self.page.keyboard.press("Escape")
        expect(toggle).to_be_focused()
        expect(self.page.locator("#theme-picker fieldset")).to_be_hidden()
        self.page.reload()
        expect(self.page.locator("html")).to_have_attribute("data-theme", "peach")
        toggle.click()
        expect(self.page.get_by_role("radio", name="Peach Sorbet Light")).to_be_checked()
        self.page.evaluate("localStorage.setItem('rose-query:theme', 'retired-theme')")
        self.page.reload()
        expect(self.page.locator("html")).to_have_attribute("data-theme", "rose")

    def test_theme_picker_on_a_small_screen_without_storage(self):
        self.page.set_viewport_size({"width": 320, "height": 640})
        self.page.add_init_script("""Object.defineProperty(window, 'localStorage', {
            get() { throw new Error('Storage blocked'); }
        })""")
        self.page.reload()
        expect(self.result.locator("table")).to_have_count(1)
        self.assertTrue(self.page.locator(".brand-icon").evaluate(
            "el => el.clientHeight < 2 * parseFloat(getComputedStyle(el).lineHeight)"
        ))
        self.page.click("#theme-picker summary")
        menu = self.page.locator("#theme-picker fieldset").bounding_box()
        self.assertGreaterEqual(menu["x"], 0)
        self.assertLessEqual(menu["x"] + menu["width"], 320)
        self.page.get_by_text("Midnight Bloom").click()
        expect(self.page.locator("html")).to_have_attribute("data-theme", "midnight")
        self.assertLessEqual(self.page.evaluate("document.documentElement.scrollWidth"), 320)
        self.run_query("SELECT 42")
        self.assertEqual(self.rows(), [["42"]])

    def test_stationery_requires_both_filters(self):
        self.run_query(self.load_example(1))
        self.assertEqual(self.rows(), [
            ["Bookmark set", "45"], ["Gel pen set", "65"], ["Rose notebook", "89"]
        ])
        self.run_query("SELECT name, price FROM products WHERE price < 100 ORDER BY price")
        self.assertIn(["Tea towel", "79"], self.rows())
        self.assertEqual(len(self.rows()), 4)

    def test_join_pairs_orders_with_the_actual_customer(self):
        self.run_query(self.load_example(3))
        self.assertEqual(len(self.rows()), 12)
        self.assertEqual(self.rows()[3], ["4", "Lerato Molefe", "Delivered"])
        self.run_query("SELECT o.id, c.name, o.status FROM orders o "
                       "JOIN customers c ON o.id = c.id ORDER BY o.id")
        self.assertEqual(len(self.rows()), 8)
        self.assertEqual(self.rows()[3][1], "Mia Jacobs")

    def test_partial_error_refreshes_schema_and_clears_results(self):
        self.run_query("CREATE TABLE notes (id INTEGER); SELECT * FROM missing;")
        expect(self.status).to_contain_text("no such table")
        expect(self.page.locator("#schema")).to_contain_text("notes")
        expect(self.result).to_be_empty()
        expect(self.page.locator("#timing")).to_be_empty()
        self.run_query("SELECT * FROM notes")
        self.assertEqual(self.rows(), [])

    def test_change_count_and_empty_queries_do_not_reuse_prior_results(self):
        self.run_query("UPDATE products SET price = 79 WHERE id = 2;")
        expect(self.status).to_contain_text("1 row changed")
        self.run_query("CREATE TABLE notes(id INTEGER)")
        expect(self.status).not_to_contain_text("1 row changed")
        self.run_query("-- Just a comment")
        expect(self.status).to_contain_text("Write a query")
        self.run_query("SELECT 1")
        expect(self.page.locator("#count")).to_have_text("1 row")
        self.run_query("   ")
        expect(self.result).to_be_empty()
        expect(self.page.locator("#timing")).to_be_empty()
        expect(self.page.locator("#count")).to_have_text("—")

    def test_timeout_preserves_the_query_without_running_it_again(self):
        # Accelerate only the playground watchdog. The worker runs real SQLite.
        self.page.evaluate("""() => {
            const later = window.setTimeout;
            window.setTimeout = (fn, ms, ...args) => later(fn, ms === 8000 ? 100 : ms, ...args);
        }""")
        sql = "WITH RECURSIVE n(i) AS (VALUES(0) UNION ALL SELECT i+1 FROM n) SELECT sum(i) FROM n"
        self.run_query(sql)
        expect(self.status).to_contain_text("8 seconds")
        expect(self.sql).to_have_value(sql)
        expect(self.result).to_be_empty()
        self.run_query("SELECT COUNT(*) FROM orders")
        self.assertEqual(self.rows(), [["12"]])

    def test_reset_and_result_limit(self):
        self.run_query("DELETE FROM orders WHERE id = 12;")  # referenced by order_items
        expect(self.status).to_contain_text("FOREIGN KEY")
        self.run_query("CREATE TABLE scratch(id INTEGER); SELECT 1; SELECT 2")
        expect(self.result.locator("table")).to_have_count(2)
        self.page.once("dialog", lambda dialog: dialog.accept())
        self.page.click("#reset")
        expect(self.status).to_contain_text("restored")
        expect(self.page.locator("#schema")).not_to_contain_text("scratch")
        self.run_query("SELECT a.id FROM orders a CROSS JOIN orders b CROSS JOIN orders c")
        expect(self.page.locator("#count")).to_have_text("1728 rows")
        self.assertEqual(len(self.rows()), 500)
        expect(self.status).to_contain_text("500")

    def check_answer(self, sql):
        self.sql.fill(sql)
        self.page.click("#check")
        expect(self.page.locator("#check")).to_be_enabled(timeout=10000)
        return self.page.locator("#feedback")

    def test_twelve_learner_attempts_without_a_server_api(self):
        posts = []
        self.page.on("request", lambda req: posts.append(req.url) if req.method == "POST" else None)
        catalogue = json.loads((ROOT / "challenges.json").read_text())["challenges"]
        cases = json.loads((ROOT / "tests/attempts.json").read_text())
        for case in cases:
            with self.subTest(case=case["id"]):
                index = int(case["challenge"]) - 1
                self.page.locator(".challenge").nth(index).click()
                feedback = self.check_answer(case["sql"])
                outcome = case["expected"]
                if outcome == "match":
                    expect(feedback).to_have_class("match")
                elif outcome == "column_error":
                    expect(feedback).to_contain_text("Check the column names")
                else:
                    expect(feedback).to_have_class("retry")
                    expect(feedback).to_contain_text(catalogue[index]["feedback"][outcome])
                    if case["id"] == "03-A":
                        expect(feedback).to_contain_text("8 rows. Expected 12.")
                    if case["id"] == "01-A":
                        expect(feedback).to_contain_text("4 rows. Expected 3.")
        self.assertEqual(posts, [])

    def test_check_uses_a_fresh_shop_and_keeps_edits_in_the_playground(self):
        self.run_query("UPDATE products SET price = 700 WHERE id = 1")
        correct = self.load_example(1)
        expect(self.check_answer("-- a comment\n" + correct)).to_have_class("match")
        for sql in ("DELETE FROM products", "SELECT 1; SELECT 2", "PRAGMA query_only=OFF"):
            expect(self.check_answer(sql)).to_contain_text("one SELECT")
        self.run_query("SELECT price FROM products WHERE id = 1")
        self.assertEqual(self.rows(), [["700"]])
        expect(self.page.locator("#feedback")).to_be_empty()
        self.page.click("#exit-practice")
        expect(self.page.locator("#review")).to_be_hidden()

    def test_check_detects_wrong_values_with_the_right_number_of_rows(self):
        self.load_example(2)
        sql = "SELECT 'Aisha Patel' FROM customers WHERE city = 'Cape Town'"
        expect(self.check_answer(sql)).to_have_class("retry")
        expect(self.check_answer("SELECT id, name FROM customers")).to_contain_text("just the customer names")
        expect(self.check_answer("WITH c AS (SELECT * FROM customers) "
                                 "SELECT name FROM c WHERE city = 'Cape Town' ORDER BY name")).to_have_class("match")

    def test_api_failure_falls_back_to_a_local_hint(self):
        catalogue = json.loads((ROOT / "challenges.json").read_text())
        catalogue["useHintApi"] = True
        self.page.route("**/challenges.json*", lambda route: route.fulfill(json=catalogue))
        self.page.route("**/api/hint", lambda route: route.fulfill(status=503))
        self.page.reload()
        expect(self.page.locator("#tutor-mode")).to_have_text("Written hints")
        self.page.click("#tutor-info summary")
        expect(self.page.locator("#tutor-help")).to_contain_text("not configured on this server")
        self.load_example(1)
        with self.page.expect_request("**/api/hint") as request:
            message = self.check_answer("SELECT name, price FROM products WHERE price < 100")
        self.assertEqual(request.value.post_data_json, {"challenge_id": "01", "outcome": "too_many"})
        expect(message).to_contain_text("both category and price")

    def test_pages_uses_matching_files_even_if_unversioned_scripts_are_stale(self):
        requests = []
        self.page.context.on("request", lambda req: requests.append(urlsplit(req.url)))
        # Previously the browser could reuse an older app.js that never started the tutor.
        self.page.route("**/app.js", lambda route: route.fulfill(
            content_type="application/javascript", body="// previous release"
        ))
        self.page.goto(self.url + "?from=portfolio")
        expect(self.page.locator("#tutor-mode")).to_have_text("Written hints")
        self.page.get_by_role("button", name="Try a JOIN").click()
        expect(self.page.locator("#feedback")).to_contain_text("8 rows. Expected 12.")
        assets = ("app.js", "style.css", "challenges.json", "worker.js", "check.js", "seed.js")
        versions = set()
        for asset in assets:
            queries = [req.query for req in requests if req.path == f"{PROJECT}/{asset}"]
            self.assertTrue(queries, asset)
            versions.update(queries)
        self.assertEqual(len(versions), 1)
        self.assertRegex(versions.pop(), r"^v=.+")

    def test_tutor_is_visible_on_pages_and_can_demonstrate_a_join(self):
        self.page.set_viewport_size({"width": 320, "height": 640})
        posts = []
        self.page.on("request", lambda req: posts.append(req.url) if req.method == "POST" else None)
        expect(self.page.locator("#tutor-name")).to_be_in_viewport()
        expect(self.page.locator("#tutor-mode")).to_have_text("Written hints")
        self.page.click("#tutor-info summary")
        expect(self.page.locator("#tutor-help")).to_contain_text("written in advance")
        self.page.get_by_role("button", name="Try a JOIN").click()
        expect(self.page.locator("#feedback")).to_contain_text("8 rows. Expected 12.")
        expect(self.result.locator("th").first).to_have_text("id")
        self.assertEqual(len(self.rows()), 8)
        self.page.get_by_text("Get another clue").click()
        expect(self.page.locator("#clue-text")).to_contain_text("Orders 1 and 4")
        self.assertLessEqual(self.page.evaluate("document.documentElement.scrollWidth"), 320)
        self.assertEqual(posts, [])
        self.page.click("#exit-practice")
        expect(self.page.get_by_role("button", name="Try a JOIN")).to_be_visible()

    def test_tutor_offers_written_hints_before_checking_any_answer(self):
        tutor = self.page.locator("#tutor")
        hint = tutor.locator("#hint")
        challenges = json.loads((ROOT / "challenges.json").read_text())["challenges"]
        for index, challenge in enumerate(challenges):
            self.page.locator(".challenge").nth(index).click()
            expect(hint).to_have_attribute("aria-expanded", "false")
            expect(tutor.locator("#hint-text")).to_be_hidden()
            hint.click()
            expect(hint).to_have_attribute("aria-expanded", "true")
            expect(tutor.locator("#hint-text")).to_be_visible()
            expect(tutor.locator("#hint-text")).to_have_text(challenge["hint"])
            expect(tutor.locator("#feedback")).to_be_empty()

    def test_tutor_keeps_a_draft_when_choosing_a_challenge(self):
        draft = "SELECT * FROM orders WHERE id = 7"
        self.sql.fill(draft)
        choose = self.page.get_by_role("button", name="Choose a challenge")
        choose.click()
        first = self.page.locator(".challenge").first
        expect(first).to_be_focused()
        first.press("Enter")
        expect(self.page.locator("#review")).to_be_visible()
        expect(self.sql).to_have_value(draft)
        self.page.click("#exit-practice")
        expect(choose).to_be_visible()
        expect(self.sql).to_have_value(draft)

    def test_retry_loads_written_hints_without_resetting_the_editor_or_shop(self):
        self.page.route("**/challenges.json*", lambda route: route.fulfill(status=404), times=1)
        self.page.reload()
        expect(self.page.locator("#tutor-mode")).to_have_text("Tutor unavailable")
        expect(self.page.locator("#tutor-action")).to_be_hidden()
        expect(self.page.locator("#results table")).to_have_count(1)
        self.run_query("CREATE TABLE draft AS SELECT 42 AS num")
        sql = "SELECT num FROM draft"
        self.sql.fill(sql)
        retry = self.page.get_by_role("button", name="Retry hints")
        retry.click()
        expect(self.page.locator("#tutor-mode")).to_have_text("Written hints")
        expect(retry).to_be_hidden()
        expect(self.page.locator(".challenge")).to_have_count(4)
        expect(self.sql).to_have_value(sql)
        self.page.click("#run")
        expect(self.page.locator("#run")).to_be_enabled()
        self.assertEqual(self.rows(), [["42"]])
        self.page.locator(".challenge").nth(2).click()
        self.page.click("#hint")
        expect(self.page.locator("#hint-text")).to_contain_text("orders.customer_id")

    def test_stalled_challenge_download_offers_retry_instead_of_loading_forever(self):
        pending = []
        self.page.route("**/challenges.json*", lambda route: pending.append(route), times=1)
        self.page.reload()
        expect(self.page.locator("#results table")).to_have_count(1)
        expect(self.page.locator("#tutor-mode")).to_have_text("Loading…")
        retry = self.page.get_by_role("button", name="Retry hints")
        expect(retry).to_be_visible(timeout=10000)
        pending.pop().abort()
        retry.click()
        expect(self.page.locator("#tutor-mode")).to_have_text("Written hints")
        expect(self.page.get_by_role("button", name="Try a JOIN")).to_be_enabled()

    def test_static_join_clue_is_local_and_disappears_on_correction(self):
        posts = []
        self.page.on("request", lambda req: posts.append(req.url) if req.method == "POST" else None)
        self.page.set_viewport_size({"width": 375, "height": 812})
        correct = self.load_example(3)
        wrong = correct.replace("o.customer_id", "o.id")
        expect(self.check_answer(wrong)).to_contain_text("8 rows. Expected 12.")
        self.page.get_by_text("Get another clue").click()
        expect(self.page.locator("#clue-text")).to_contain_text("Orders 1 and 4")
        expect(self.sql).to_have_value(wrong)
        self.assertLessEqual(self.page.evaluate("document.documentElement.scrollWidth"), 375)
        expect(self.check_answer(correct)).to_have_class("match")
        expect(self.page.locator("#extra-clue")).to_be_hidden()
        expect(self.page.locator("#clue-text")).to_be_empty()
        self.assertEqual(posts, [])

    def enable_clue_api(self, handler):
        catalogue = json.loads((ROOT / "challenges.json").read_text())
        catalogue.update(useHintApi=True, aiClues=True)
        self.page.route("**/challenges.json*", lambda route: route.fulfill(json=catalogue))
        self.page.route("**/api/hint", handler)
        self.page.reload()
        expect(self.page.locator("#tutor-mode")).to_have_text("OpenAI configured")
        return self.load_example(3)

    def test_ai_clue_is_requested_once_and_never_grades(self):
        payloads = []
        reply = "Which value on an order identifies the buyer?"

        def respond(route):
            body = route.request.post_data_json
            payloads.append(body)
            if body.get("mode") == "clue":
                route.fulfill(json={"source": "openai", "hint": reply})
            else:
                route.fulfill(json={"source": "rules", "hint": "Check the join."})

        correct = self.enable_clue_api(respond)
        expect(self.check_answer(correct)).to_have_class("match")
        self.assertEqual(payloads, [])
        expect(self.page.locator("#extra-clue")).to_be_hidden()
        wrong = "-- private draft\n" + correct.replace("o.customer_id", "o.id")
        expect(self.check_answer(wrong)).to_contain_text("Check the join.")
        request = {"challenge_id": "03", "outcome": "too_few"}
        self.assertEqual(payloads, [request])
        self.page.get_by_text("Ask AI for another clue", exact=True).click()
        expect(self.page.locator("#clue-text")).to_have_text(reply)
        expect(self.page.locator("#clue-label")).to_have_text("AI clue · OpenAI")
        expect(self.page.locator("#tutor-mode")).to_have_text("OpenAI active")
        self.page.click("#clue-label")
        self.page.click("#clue-label")
        expect(self.page.locator("#clue-text")).to_be_visible()
        self.assertEqual(payloads, [request, {**request, "mode": "clue"}])
        expect(self.page.locator("#feedback")).to_have_class("retry")
        expect(self.sql).to_have_value(wrong)

    def test_unavailable_ai_and_late_responses_leave_the_editor_usable(self):
        pending = []

        def respond(route):
            if route.request.post_data_json.get("mode") == "clue":
                pending.append(route)
            else:
                route.fulfill(json={"source": "rules", "hint": "Check the join."})

        correct = self.enable_clue_api(respond)
        for edit in (False, True):
            self.check_answer(correct.replace("o.customer_id", "o.id"))
            with self.page.expect_request("**/api/hint"):
                self.page.click("#clue-label")
            expect(self.page.locator("#clue-text")).to_have_text("Getting a clue…")
            if edit:
                self.sql.fill(correct)
                pending.pop().fulfill(json={"source": "openai", "hint": "Outdated clue"})
                expect(self.page.locator("#extra-clue")).to_be_hidden()
                expect(self.page.locator("#clue-text")).to_be_empty()
            else:
                pending.pop().fulfill(status=503)
                expect(self.page.locator("#clue-text")).to_contain_text("Orders 1 and 4")
                expect(self.page.locator("#clue-label")).to_contain_text("AI unavailable")
                expect(self.page.locator("#tutor-mode")).to_have_text("AI unavailable")
        expect(self.check_answer(correct)).to_have_class("match")

    def test_all_example_answers_on_a_small_screen(self):
        self.page.set_viewport_size({"width": 375, "height": 812})
        for i in range(1, 5):
            with self.subTest(challenge=i):
                expect(self.check_answer(self.load_example(i))).to_have_class("match")
                self.assertLessEqual(self.page.evaluate("document.documentElement.scrollWidth"), 375)
