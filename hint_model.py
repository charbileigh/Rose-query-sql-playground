"""Optional OpenAI follow-up clues. Only catalogue data reaches the model."""

import asyncio
import json
import logging
import os
import re
from pathlib import Path
from time import monotonic

from openai import APITimeoutError, AsyncOpenAI, OpenAIError
from pydantic import BaseModel, ConfigDict

MODEL = os.getenv("ROSE_QUERY_MODEL", "gpt-5.4-mini")
PROMPT_VERSION = "clue-v1"
TIMEOUT_SECONDS = 6
LOGGER = logging.getLogger(__name__)

# Keep the schema in sync with the browser's seed without sending sample records.
SCHEMA = [
    line for line in Path(__file__).with_name("seed.js").read_text(encoding="utf-8").splitlines()
    if line.startswith("CREATE TABLE ") and line.endswith(");")
]

INSTRUCTIONS = """You teach beginners practising SQLite in Rose Query.
The browser checked a query and gave the learner a first hint. Give ONE different,
concrete next step in everyday English. Use at most two short sentences and 45 words.
Use the supplied schema and task. You cannot see the query, so suggest something
to inspect without claiming to know what the learner typed or grading the answer.
Do not give the solution, SQL code, a join expression, sample rows, links or Markdown.
For an order and customer relationship, help the learner reason about what each
identifier represents. Avoid writing the two sides of the join for them."""


class Clue(BaseModel):
    model_config = ConfigDict(extra="forbid")
    hint: str


def enabled() -> bool:
    return bool(os.getenv("OPENAI_API_KEY", "").strip())


def checked_text(clue: Clue, first_hint: str) -> str | None:
    """Reject obvious solutions, repeats and formatting that a JSON schema permits."""
    text = clue.hint.strip()
    if (
        not 12 <= len(text) <= 260
        or len(text.split()) > 45
        or text.casefold() == first_hint.casefold()
        or re.search(r"[\n\r`<>=;{}]|https?:|www\.|\bselect\b.*\bfrom\b", text, re.I)
        or re.search(r"\b(?:answer|query|solution) is (?:in)?correct\b", text, re.I)
    ):
        return None
    return text


async def generate_clue(challenge: dict, outcome: str) -> str | None:
    """Ask for a clue, leaving grading and SQL execution to the browser."""
    if not enabled():
        return None

    # Keep the reference query, learner input and worked examples out of the prompt.
    context = {
        "task": challenge["task"],
        "schema": SCHEMA,
        "mismatch": outcome,
        "first_hint": challenge["feedback"][outcome],
    }
    start = monotonic()
    result = "invalid_response"
    try:
        async with AsyncOpenAI(timeout=TIMEOUT_SECONDS, max_retries=0) as client:
            response = await asyncio.wait_for(
                client.responses.parse(
                    model=MODEL,
                    instructions=INSTRUCTIONS,
                    input=json.dumps(context),
                    text_format=Clue,
                    max_output_tokens=180,
                    store=False,
                ),
                timeout=TIMEOUT_SECONDS,
            )
        if response.status != "completed" or response.output_parsed is None:
            result = "no_clue"
            return None
        text = checked_text(response.output_parsed, context["first_hint"])
        if text:
            result = "ok"
        return text
    except (APITimeoutError, asyncio.TimeoutError):
        result = "timeout"
    except OpenAIError:
        result = "provider_error"
    except (ValueError, TypeError, AttributeError):
        # Invalid structured output must never be shown or logged verbatim.
        result = "invalid_response"
    finally:
        LOGGER.info(
            "clue challenge=%s outcome=%s prompt=%s model=%s result=%s latency_ms=%d",
            challenge["id"], outcome, PROMPT_VERSION, MODEL, result, (monotonic() - start) * 1000,
        )
    return None
