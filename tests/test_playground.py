"""Exercise the real Web Worker and bundled SQLite engine in Chromium."""

import os
import threading
import unittest
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(SimpleHTTPRequestHandler):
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
        cls.url = f"http://127.0.0.1:{server.server_port}/"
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
