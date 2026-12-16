from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class Citation(BaseModel):
    timestamp_s: float
    quote: str = ""


class FrameObservation(BaseModel):
    timestamp_s: float
    scene: str = ""
    visible_text: list[str] = Field(default_factory=list)
    products: list[str] = Field(default_factory=list)
    price: str | None = None
    promotions: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    summary: str = ""


class ChatAnswer(BaseModel):
    answer: str
    grounded: bool = True
    citations: list[Citation] = Field(default_factory=list)


class ImageQuestion(BaseModel):
    image: str
    question: str


class FrameInput(BaseModel):
    timestamp_s: float
    image: str | None = None
    image_url: str | None = None
    source: str = ""

    def resolved_image(self) -> str:
        value = self.image or self.image_url
        if not value:
            raise ValueError("image or image_url is required")
        return value


class StreamQuestion(BaseModel):
    question: str
    window_s: float | None = None


class VideoInput(BaseModel):
    video: str
    interval_s: float = Field(default=10.0, gt=0)
    max_frames: int = Field(default=12, ge=1, le=60)
    source: str = ""


class FrameRecord(FrameObservation):
    source: str = ""

    def as_dict(self) -> dict[str, Any]:
        return self.model_dump()