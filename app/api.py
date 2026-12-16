from __future__ import annotations

import os

from fastapi import FastAPI, HTTPException, Query

from .agent import FramePilotAgent
from .schemas import (
    ChatAnswer,
    FrameInput,
    FrameRecord,
    ImageQuestion,
    StreamQuestion,
    VideoInput,
)
from .store import FrameStore
from .vision import OpenAIVisionClient


def build_default_agent() -> FramePilotAgent:
    client = OpenAIVisionClient()
    store = FrameStore(os.getenv("FRAMEPILOT_DB", "data/framepilot.db"))
    return FramePilotAgent(client, store)


def create_app(agent: FramePilotAgent | None = None) -> FastAPI:
    app = FastAPI(
        title="FramePilot API",
        description="Grounded image Q&A and video frame-stream timeline agent.",
        version="0.1.0",
    )
    app.state.agent = agent

    def get_agent() -> FramePilotAgent:
        if app.state.agent is None:
            app.state.agent = build_default_agent()
        return app.state.agent

    @app.get("/health")
    def health() -> dict:
        return {
            "status": "ok",
            "vision_model": os.getenv("VISION_MODEL", "Qwen/Qwen3-VL-8B-Instruct"),
            "text_model": os.getenv("TEXT_MODEL", "deepseek-ai/DeepSeek-V4.1-Flash"),
        }

    @app.post("/api/vision/chat")
    def vision_chat(payload: ImageQuestion) -> dict:
        try:
            answer = get_agent().ask_image(payload.image, payload.question)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"answer": answer}

    @app.post("/api/stream/frames", response_model=FrameRecord)
    def ingest_frame(payload: FrameInput) -> FrameRecord:
        try:
            image = payload.resolved_image()
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return get_agent().ingest_frame(payload.timestamp_s, image, source=payload.source)

    @app.post("/api/stream/ingest-video", response_model=list[FrameRecord])
    def ingest_video(payload: VideoInput) -> list[FrameRecord]:
        try:
            return get_agent().ingest_video(
                payload.video,
                interval_s=payload.interval_s,
                max_frames=payload.max_frames,
                source=payload.source,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/stream/timeline", response_model=list[FrameRecord])
    def timeline(
        window_s: float | None = Query(default=None, ge=0),
    ) -> list[FrameRecord]:
        return get_agent().timeline(window_s=window_s)

    @app.post("/api/stream/ask", response_model=ChatAnswer)
    def stream_ask(payload: StreamQuestion) -> ChatAnswer:
        try:
            return get_agent().answer_stream(payload.question, window_s=payload.window_s)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return app


app = create_app()