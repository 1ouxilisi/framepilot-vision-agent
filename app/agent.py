from __future__ import annotations

from pathlib import Path

from .schemas import ChatAnswer, FrameObservation, FrameRecord
from .store import FrameStore
from .video import extract_video_frames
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

    def ingest_video(
        self,
        video: str,
        interval_s: float = 10.0,
        max_frames: int = 12,
        source: str = "",
    ) -> list[FrameRecord]:
        frames = extract_video_frames(
            video, interval_s=interval_s, max_frames=max_frames
        )
        if not frames:
            raise ValueError(f"no frames extracted from video: {video}")
        label = source or Path(video).name
        records: list[FrameRecord] = []
        for frame in frames:
            records.append(
                self.ingest_frame(frame.timestamp_s, frame.data_url, source=label)
            )
        return records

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