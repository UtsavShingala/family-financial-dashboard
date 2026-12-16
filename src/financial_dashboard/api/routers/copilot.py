"""Ask the co-pilot: one question in, its answer streamed line by line (server-sent events)."""

import json
from collections.abc import Iterator

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from financial_dashboard.api.auth import require_user
from financial_dashboard.copilot import service
from financial_dashboard.core.settings import settings

router = APIRouter(prefix="/api/ask", tags=["copilot"], dependencies=[Depends(require_user)])

# no-transform: the website's proxy would otherwise gzip the stream, and hold it back to do so
_HEADERS = {"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"}


class AskIn(BaseModel):
    # sent in the body, not the address: a question can hold what the family owns
    q: str = Field(max_length=service.MAX_CHARS)


def _sse(events: Iterator[dict]) -> Iterator[str]:
    for e in events:
        yield f"event: {e['event']}\ndata: {json.dumps(e, ensure_ascii=False)}\n\n"


@router.post("")
def ask(body: AskIn) -> StreamingResponse:
    return StreamingResponse(
        _sse(service.ask(body.q)), media_type="text/event-stream", headers=_HEADERS
    )


@router.get("/suggestions")
def suggestions() -> dict:
    return {
        "questions": service.suggestions(),
        # the page tells the reader whether anything leaves this computer
        "sends_to_llm": settings.copilot_llm and settings.llm_enabled,
    }
