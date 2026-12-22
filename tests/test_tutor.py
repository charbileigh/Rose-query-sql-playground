"""Tests for the local hint API. No provider or model credentials required."""

import unittest

from httpx import ASGITransport, AsyncClient

from tutor import app


class HintService(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
        self.addAsyncCleanup(self.client.aclose)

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
        valid = {"challenge_id": "03", "outcome": "too_few"}
        for change, status in [
            ({"challenge_id": "99"}, 404),
            ({"outcome": "unknown"}, 422),
            ({"challenge_id": "04", "outcome": "order"}, 422),
            ({"attempt_sql": "SELECT 1"}, 422),
        ]:
            with self.subTest(change=change):
                result = await self.client.post("/api/hint", json={**valid, **change})
                self.assertEqual(result.status_code, status)

    async def test_only_playground_assets_are_served(self):
        for path in ("/", "/app.js", "/worker.js", "/check.js", "/vendor/sql-wasm.wasm"):
            with self.subTest(path=path):
                self.assertEqual((await self.client.get(path)).status_code, 200)
        for path in ("/.env", "/.git/config", "/tutor.py", "/tests/attempts.json"):
            with self.subTest(path=path):
                self.assertEqual((await self.client.get(path)).status_code, 404)
