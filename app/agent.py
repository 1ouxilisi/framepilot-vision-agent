from __future__ import annotations

from .schemas import ChatAnswer, FrameObservation, FrameRecord
from .store import FrameStore
from .vision import VisionProvider


class FramePilotAgent:
    """Grounded image Q&A + video frame-stream timeline agent."""

    def __init__(self, vision: VisionProvider, store: FrameStore | None = None) -> None:
        self.vision = vision
        self.store = store or FrameStore(":memory:")

    def ask_image(self, image: str, question: str) -> str:
        question = question.strip()
        if not question:
            raise ValueError("question must not be empty")
        return self.vision.ask_image(image, question)

    def ingest_frame(
        self, timestamp_s: float, image: str, source: str = ""
    ) -> FrameRecord:
        observation = self.vision.observe_frame(image, timestamp_s)
        return self.store.add(observation, source=source)

    def timeline(self, window_s: float | None = None) -> list[FrameRecord]:
        return self.store.timeline(window_s=window_s)

    def answer_stream(
        self, question: str, window_s: float | None = None
    ) -> ChatAnswer:
        question = question.strip()
        if not question:
            raise ValueError("question must not be empty")
        observations: list[FrameObservation] = self.store.timeline(window_s=window_s)
        if not observations:
            return ChatAnswer(answer="当前还没有可用的视频帧记录。", grounded=False)
        return self.vision.answer_stream(observations, question)