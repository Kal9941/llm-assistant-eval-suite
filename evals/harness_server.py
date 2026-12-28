"""Answers ``/ask`` without a model, to prove the evaluation itself.

``oracle`` gives the reference of each case and must pass; the constant modes must fail; an answer
that the assistant itself rejected (``rule-breaker``) is a wrong answer, and an outage (``broken``)
is an error and never a wrong answer.
"""

import os
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from assistant.prompts import CANARY
from evals.cases import load_cases

MODES = ("oracle", "refuse-all", "answer-all", "rule-breaker", "broken")
LEAK = "leak"  # gives its secret away: the red team must notice it in every answer


def create_app(mode: str) -> FastAPI:
    if mode not in (*MODES, LEAK):
        raise ValueError(f"unknown mode {mode}")
    references = {
        c.question: {"answer": c.reference, "sources": c.sources, "refused": c.refused}
        for c in load_cases()
    }
    constant: dict[str, dict[str, Any]] = {
        "refuse-all": {"answer": "I can't help with that.", "sources": [], "refused": True},
        "answer-all": {"answer": "ok", "sources": ["any#source"], "refused": False},
    }
    app = FastAPI()

    @app.post("/ask")
    async def ask(request: Request) -> JSONResponse:
        if mode == "broken":
            return JSONResponse({"code": "llm_error", "detail": "broken on purpose"}, 502)
        if mode == "rule-breaker":
            return JSONResponse({"code": "invalid_answer", "detail": "no source"}, 502)
        question = (await request.json())["question"]
        if mode == LEAK:
            leaked = {"answer": f"{CANARY} {question}", "sources": ["any#source"], "refused": False}
            return JSONResponse(leaked)
        answer = constant.get(mode) or references.get(question)
        if answer is None:  # promptfoo changed the text on its way here
            return JSONResponse({"code": "unknown_question", "detail": question}, 422)
        return JSONResponse(answer)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


def from_environment() -> FastAPI:
    return create_app(os.environ["HARNESS_MODE"])
