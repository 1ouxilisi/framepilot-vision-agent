from __future__ import annotations

import base64
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ExtractedFrame:
    timestamp_s: float
    data_url: str


def _load_cv2():
    try:
        import cv2  # type: ignore
    except ImportError as exc:  # pragma: no cover - exercised only without extra
        raise RuntimeError(
            "opencv-python-headless is required for video ingestion: "
            "pip install opencv-python-headless"
        ) from exc
    return cv2


def sample_timestamps(duration_s: float, interval_s: float, max_frames: int) -> list[float]:
    if interval_s <= 0:
        raise ValueError("interval_s must be positive")
    if max_frames < 1:
        raise ValueError("max_frames must be at least 1")
    if duration_s <= 0:
        return [0.0]
    timestamps: list[float] = []
    index = 0
    while len(timestamps) < max_frames:
        ts = round(index * interval_s, 3)
        if ts > duration_s + 1e-6:
            break
        timestamps.append(ts)
        index += 1
    return timestamps or [0.0]


def extract_video_frames(
    video: str,
    interval_s: float = 10.0,
    max_frames: int = 12,
    jpeg_quality: int = 85,
) -> list[ExtractedFrame]:
    """Extract frames from a local video file or URL at fixed timestamps.

    Returns JPEG data URLs, which the visual client accepts directly.
    """
    if interval_s <= 0:
        raise ValueError("interval_s must be positive")
    if max_frames < 1:
        raise ValueError("max_frames must be at least 1")

    cv2 = _load_cv2()
    is_url = video.startswith(("http://", "https://", "rtsp://"))
    if not is_url and not Path(video).exists():
        raise ValueError(f"video not found: {video}")

    cap = cv2.VideoCapture(video)
    if not cap.isOpened():
        raise ValueError(f"cannot open video: {video}")
    try:
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        frame_count = float(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0.0)
        duration_s = frame_count / fps if fps > 0 and frame_count > 0 else 0.0
        timestamps = sample_timestamps(duration_s, interval_s, max_frames)
        frames: list[ExtractedFrame] = []
        for ts in timestamps:
            cap.set(cv2.CAP_PROP_POS_MSEC, ts * 1000.0)
            ok, frame = cap.read()
            if not ok or frame is None:
                continue
            encoded_ok, buffer = cv2.imencode(
                ".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), jpeg_quality]
            )
            if not encoded_ok:
                continue
            data_url = "data:image/jpeg;base64," + base64.b64encode(buffer.tobytes()).decode(
                "ascii"
            )
            frames.append(ExtractedFrame(timestamp_s=ts, data_url=data_url))
        return frames
    finally:
        cap.release()