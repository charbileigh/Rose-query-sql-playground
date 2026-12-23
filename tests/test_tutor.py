"""Tests for the local hint API. No provider or model credentials required."""

import asyncio
import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from httpx import ASGITransport, AsyncClient
from openai import OpenAIError

import hint_model
from tutor import CHALLENGES, app

JOIN = {"challenge_id": "03", "outcome": "too_few", "mode": "clue"}


class HintService(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
        self.addAsyncCleanup(self.client.aclose)
        env = patch.dict(os.environ, {"OPENAI_API_KEY": ""})
        env.start()
        self.addCleanup(env.stop)

    async def test_all_hints_agree_with_static_mode(self):
        catalogue = (await self.client.get("/challenges.json")).json()
        self.assertTrue(catalogue["useHintApi"])
        for challenge in catalogue["challenges"]:
            for issue, text in challenge["feedback"].items():
                payload = {"challenge_id": challenge["id"], "outcome": issue}
                with self.subTest(**payload):
                    response = await self.client.post("/api/hint", json=payload)
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.json(), {"source": "rules", "hint": text})

    async def test_reject_unknown_challenge_invalid_outcome_and_raw_sql(self):
        valid = JOIN
        for change, status in [
            ({"challenge_id": "99"}, 404),
            ({"outcome": "unknown"}, 422),
            ({"outcome": "match"}, 422),
            ({"mode": "grade"}, 422),
            ({"challenge_id": "04", "outcome": "order"}, 422),
            ({"attempt_sql": "SELECT 1"}, 422),
            ({"rows": [["customer"]]}, 422),
        ]:
            with self.subTest(change=change):
                result = await self.client.post("/api/hint", json={**valid, **change})
                self.assertEqual(result.status_code, status)

    async def test_every_outcome_has_a_second_clue_without_credentials(self):
        catalogue = (await self.client.get("/challenges.json")).json()
        self.assertFalse(catalogue["aiClues"])
        with patch("hint_model.AsyncOpenAI") as provider:
            for challenge in catalogue["challenges"]:
                for outcome, first in challenge["feedback"].items():
                    with self.subTest(challenge=challenge["id"], outcome=outcome):
                        payload = {"challenge_id": challenge["id"], "outcome": outcome, "mode": "clue"}
                        response = await self.client.post("/api/hint", json=payload)
                        clue = challenge["clues"][outcome]
                        self.assertNotEqual(first, clue)
                        self.assertEqual(response.json(), {"hint": clue, "source": "rules"})
            provider.assert_not_called()

    async def test_only_explicit_clues_call_openai_with_catalogue_context(self):
        os.environ["OPENAI_API_KEY"] = "test-key"
        clue = "If one customer orders twice, which identifier would repeat on both orders?"
        reply = SimpleNamespace(status="completed", output_parsed=hint_model.Clue(hint=clue))
        with patch("hint_model.AsyncOpenAI") as provider:
            parse = AsyncMock(return_value=reply)
            provider.return_value.__aenter__.return_value.responses.parse = parse
            catalogue = await self.client.get("/challenges.json")
            self.assertTrue(catalogue.json()["aiClues"])
            self.assertNotIn("test-key", catalogue.text)
            first = await self.client.post("/api/hint", json={"challenge_id": "03", "outcome": "too_few"})
            self.assertEqual(first.json()["source"], "rules")
            provider.assert_not_called()
            with self.assertLogs("hint_model", "INFO") as trace:
                result = await self.client.post("/api/hint", json=JOIN)
        self.assertEqual(result.json(), {"source": "openai", "hint": clue})
        parse.assert_awaited_once()
        payload = parse.await_args.kwargs
        self.assertEqual(payload["model"], hint_model.MODEL)
        self.assertIs(payload["text_format"], hint_model.Clue)
        self.assertFalse(payload["store"])
        self.assertNotIn("tools", payload)
        context = json.loads(payload["input"])
        self.assertEqual(set(context), {"task", "schema", "mismatch", "first_hint"})
        self.assertEqual(context["mismatch"], "too_few")
        self.assertEqual(context["task"], CHALLENGES["03"]["task"])
        self.assertEqual(len(context["schema"]), 4)
        self.assertIn("customer_id", " ".join(context["schema"]))
        prompt = payload["input"] + payload["instructions"]
        for excluded in ("INSERT INTO", "SELECT ", "Lerato", "test-key", CHALLENGES["03"]["hint"]):
            self.assertNotIn(excluded, prompt)
        self.assertIn(hint_model.PROMPT_VERSION, trace.output[0])
        self.assertNotIn("test-key", trace.output[0])

    async def test_provider_errors_and_inappropriate_replies_fall_back(self):
        os.environ["OPENAI_API_KEY"] = "test-key"
        fallback = {"source": "rules", "hint": CHALLENGES["03"]["clues"]["too_few"]}

        def reply(text, status="completed"):
            return SimpleNamespace(status=status, output_parsed=hint_model.Clue(hint=text))

        for case, response in [
            ("provider error", OpenAIError("private provider details")),
            ("timeout", asyncio.TimeoutError()),
            ("bad JSON", ValueError("invalid data")),
            ("refusal", SimpleNamespace(status="completed", output_parsed=None)),
            ("incomplete", reply("Partial response", "incomplete")),
            ("blank", reply("  ")),
            ("too long", reply("x" * 300)),
            ("solution", reply(CHALLENGES["03"]["sql"])),
            ("repeated hint", reply(CHALLENGES["03"]["feedback"]["too_few"])),
            ("grading", reply("Your answer is correct.")),
            ("markup", reply("<b>Look here</b>")),
        ]:
            with self.subTest(case=case), patch("hint_model.AsyncOpenAI") as provider:
                parse = AsyncMock(side_effect=[response])
                provider.return_value.__aenter__.return_value.responses.parse = parse
                result = await self.client.post("/api/hint", json=JOIN)
                self.assertEqual(result.status_code, 200)
                self.assertEqual(result.json(), fallback)

    async def test_only_playground_assets_are_served(self):
        for path in ("/", "/app.js", "/worker.js", "/check.js", "/vendor/sql-wasm.wasm"):
            with self.subTest(path=path):
                self.assertEqual((await self.client.get(path)).status_code, 200)
        for path in ("/.env", "/.git/config", "/tutor.py", "/hint_model.py", "/tests/attempts.json"):
            with self.subTest(path=path):
                self.assertEqual((await self.client.get(path)).status_code, 404)
