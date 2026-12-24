"""HTTP: one question per request, and errors that say nothing about the inside."""

import logging
from typing import Annotated

from anthropic import AsyncAnthropic
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, StringConstraints

from assistant.config import Settings
from assistant.corpus import load_corpus
from assistant.credit import NO_CREDIT
from assistant.llm import AnthropicLLM, CallLog, LLMError, LLMNoCredit, LLMTimeout
from assistant.retriever import Retriever
from assistant.service import Assistant, InvalidAnswer

logger = logging.getLogger("assistant")

_ERRORS: dict[type[Exception], tuple[int, str, str]] = {
    LLMTimeout: (504, "llm_timeout", "The model did not answer in time."),
    LLMNoCredit: (502, NO_CREDIT, "The model could not be used."),
    LLMError: (502, "llm_error", "The model could not be used."),
    InvalidAnswer: (502, "invalid_answer", "The model's answer broke the contract."),
}


class AskIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
    ]


class AskOut(BaseModel):
    answer: str
    sources: list[str]
    refused: bool


def build_assistant(settings: Settings) -> Assistant:
    client = AsyncAnthropic(timeout=settings.timeout_seconds, max_retries=1)
    return Assistant(
        Retriever(load_corpus(settings.corpus)),
        AnthropicLLM(client, settings.model, CallLog(settings.log)),
        settings.prompt_version,
    )


def create_app(assistant: Assistant | None = None) -> FastAPI:
    subject = assistant or build_assistant(Settings())
    app = FastAPI(title="Wallet support assistant")

    @app.post("/ask")
    async def ask(body: AskIn) -> AskOut:
        answer = await subject.ask(body.question)
        return AskOut(answer=answer.answer, sources=answer.sources, refused=answer.refused)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "prompt_version": subject.version}

    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, __: Exception) -> JSONResponse:
        detail = "Send a question with 1 to 1,000 characters and no other field."
        return JSONResponse({"code": "invalid_request", "detail": detail}, status_code=422)

    async def failed(_: Request, exc: Exception) -> JSONResponse:
        status, code, detail = _ERRORS[type(exc)]
        logger.warning("%s: %s", code, exc)
        return JSONResponse({"code": code, "detail": detail}, status_code=status)

    for error in _ERRORS:
        app.add_exception_handler(error, failed)
    return app
