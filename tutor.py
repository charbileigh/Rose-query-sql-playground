"""Local hint service for Rose Query. SQL stays in the browser."""

import json
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict

import hint_model

ROOT = Path(__file__).resolve().parent
CATALOGUE = json.loads((ROOT / "challenges.json").read_text(encoding="utf-8"))
CHALLENGES = {item["id"]: item for item in CATALOGUE["challenges"]}
ASSETS = {
    "index.html", "app.js", "style.css", "worker.js", "check.js", "seed.js",
    "vendor/sql-wasm.js", "vendor/sql-wasm.wasm",
}

app = FastAPI(title="Rose Query tutor", version="0.2.0")


class HintRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    challenge_id: str
    outcome: Literal["columns", "too_few", "too_many", "order", "values"]
    mode: Literal["hint", "clue"] = "hint"


class HintResponse(BaseModel):
    hint: str
    source: Literal["rules", "openai"] = "rules"


@app.post("/api/hint")
async def hint(request: HintRequest) -> HintResponse:
    """The first hint is always local. Only a requested follow-up can use a model."""
    challenge = CHALLENGES.get(request.challenge_id)
    if challenge is None:
        raise HTTPException(404, "Unknown challenge.")
    message = challenge["feedback"].get(request.outcome)
    if not message:
        raise HTTPException(422, "This result check does not apply to the challenge.")
    if request.mode == "clue":
        clue = await hint_model.generate_clue(challenge, request.outcome)
        if clue:
            return HintResponse(hint=clue, source="openai")
        message = challenge["clues"][request.outcome]
    return HintResponse(hint=message)


@app.get("/challenges.json", include_in_schema=False)
def challenges():
    # GitHub Pages serves the same catalogue directly, without this flag.
    return {**CATALOGUE, "useHintApi": True, "aiClues": hint_model.enabled()}


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(ROOT / "index.html")


@app.get("/{asset:path}", include_in_schema=False)
def static_file(asset: str):
    # Avoid serving private files such as .env or .git when running locally.
    if asset not in ASSETS:
        raise HTTPException(404)
    return FileResponse(ROOT / asset)
