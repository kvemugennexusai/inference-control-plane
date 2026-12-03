"""The gateway: one FastAPI app that runs the decision pipeline.

    guard.inspect -> admit.should_shed -> place.pick -> queue -> (hop) -> engine -> overflow gate

M2 starts as a streaming pass-through to one worker; each later milestone
inserts one stage. Client disconnect must cancel the upstream request.
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

app = FastAPI(title="inference-control-plane gateway")


@app.get("/healthz")
async def healthz() -> dict:
    return {"ok": True}


@app.get("/metrics")
async def metrics() -> PlainTextResponse:
    return PlainTextResponse(generate_latest().decode(), media_type=CONTENT_TYPE_LATEST)


@app.post("/v1/chat/completions")
async def chat_completions(request: Request) -> JSONResponse:
    """Headers used: X-Tenant, X-Traffic-Class, X-Session-Id, X-Deadline-Ms (see CLAUDE.md)."""
    return JSONResponse({"error": "not implemented yet (M2)"}, status_code=501)
