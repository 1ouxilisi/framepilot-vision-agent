from __future__ import annotations

from pathlib import Path

import yaml
from fastapi.testclient import TestClient

from app.agent import FramePilotAgent
from app.api import create_app
from app.schemas import ChatAnswer, Citation, FrameObservation
from app.store import FrameStore
from app.video import extract_video_frames


class FakeVision:
    def __init__(self) -> None:
        self.stream_observations: list[FrameObservation] = []

    def ask_image(self, image: str, question: str) -> str:
        return f"图中显示：{question} 的答案是 199"

    def observe_frame(self, image: str, timestamp_s: float) -> FrameObservation:
        return FrameObservation(
            timestamp_s=timestamp_s,
            scene=f"frame at {timestamp_s}",
            visible_text=[f"文字 {timestamp_s}", "¥199"],
            products=["山茶花精华液"],
            price="¥199",
            promotions=["买一送一"] if timestamp_s >= 10 else [],
            summary=f"tt={timestamp_s}",
        )

    def answer_stream(
        self, observations: list[FrameObservation], question: str
    ) -> ChatAnswer:
        self.stream_observations = list(observations)
        return ChatAnswer(
            answer="视频中价格是 ¥199",
            grounded=True,
            citations=[Citation(timestamp_s=observations[0].timestamp_s, quote="¥199")],
        )


def make_agent(path: str = ":memory:") -> FramePilotAgent:
    return FramePilotAgent(FakeVision(), FrameStore(path))


def test_ask_image_rejects_empty_question() -> None:
    agent = make_agent()
    try:
        agent.ask_image("assets/samples/qa_price.png", "   ")
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_ask_image_returns_answer() -> None:
    agent = make_agent()
    answer = agent.ask_image("assets/samples/qa_price.png", "价格多少")
    assert "199" in answer


def test_ingest_and_upsert_frame() -> None:
    agent = make_agent()
    first = agent.ingest_frame(0, "assets/samples/stream_00.png", source="cam-a")
    second = agent.ingest_frame(0, "assets/samples/stream_00.png", source="cam-a")
    records = agent.timeline()
    assert first.timestamp_s == second.timestamp_s == 0
    assert len(records) == 1
    assert records[0].source == "cam-a"


def test_timeline_sorted_and_windowed() -> None:
    agent = make_agent()
    for ts in (20, 0, 10):
        agent.ingest_frame(ts, "assets/samples/stream_00.png")
    assert [r.timestamp_s for r in agent.timeline()] == [0, 10, 20]
    assert [r.timestamp_s for r in agent.timeline(window_s=15)] == [10, 20]


def test_stream_answer_refuses_without_frames() -> None:
    agent = make_agent()
    result = agent.answer_stream("多少钱")
    assert result.grounded is False
    assert "没有" in result.answer


def test_stream_answer_passes_observations() -> None:
    agent = make_agent()
    agent.ingest_frame(0, "assets/samples/stream_00.png")
    agent.ingest_frame(10, "assets/samples/stream_10.png")
    result = agent.answer_stream("价格多少")
    assert "199" in result.answer
    assert result.grounded is True
    assert result.citations[0].timestamp_s == 0


def test_api_health_and_stream_flow() -> None:
    client = TestClient(create_app(make_agent()))
    assert client.get("/health").json()["status"] == "ok"

    resp = client.post(
        "/api/stream/frames",
        json={"timestamp_s": 0, "image": "assets/samples/stream_00.png"},
    )
    assert resp.status_code == 200
    assert resp.json()["price"] == "¥199"

    timeline = client.get("/api/stream/timeline")
    assert timeline.status_code == 200
    assert len(timeline.json()) == 1

    answer = client.post("/api/stream/ask", json={"question": "多少钱"})
    assert answer.status_code == 200
    assert answer.json()["grounded"] is True


def test_extract_video_frames_from_mp4() -> None:
    frames = extract_video_frames(
        "assets/samples/stream_demo.mp4", interval_s=10, max_frames=3
    )
    assert [f.timestamp_s for f in frames] == [0.0, 10.0, 20.0]
    assert all(f.data_url.startswith("data:image/jpeg;base64,") for f in frames)


def test_ingest_video_builds_timeline() -> None:
    agent = make_agent()
    records = agent.ingest_video(
        "assets/samples/stream_demo.mp4", interval_s=10, max_frames=3
    )
    assert [r.timestamp_s for r in records] == [0.0, 10.0, 20.0]
    assert all(r.source == "stream_demo.mp4" for r in records)
    assert len(agent.timeline()) == 3


def test_api_ingest_video() -> None:
    client = TestClient(create_app(make_agent()))
    resp = client.post(
        "/api/stream/ingest-video",
        json={
            "video": "assets/samples/stream_demo.mp4",
            "interval_s": 10,
            "max_frames": 3,
        },
    )
    assert resp.status_code == 200
    assert [item["timestamp_s"] for item in resp.json()] == [0.0, 10.0, 20.0]
    assert len(client.get("/api/stream/timeline").json()) == 3


def test_dify_dsl_uses_chatflow_system_variables() -> None:
    data = yaml.safe_load(
        Path("integrations/dify/vision-chat.dsl.yml").read_text(encoding="utf-8")
    )
    assert data["kind"] == "app"
    assert data["version"] == "0.3.0"
    assert data["app"]["mode"] == "advanced-chat"
    graph = data["workflow"]["graph"]
    nodes = {node["id"]: node["data"] for node in graph["nodes"]}
    assert nodes["start"]["variables"] == []
    llm = nodes["llm"]
    assert llm["vision"]["enabled"] is True
    assert llm["vision"]["configs"]["variable_selector"] == ["sys", "files"]
    assert "{{#sys.query#}}" in llm["prompt_template"][1]["text"]
    edges = {(edge["source"], edge["target"]) for edge in graph["edges"]}
    assert edges == {("start", "llm"), ("llm", "answer")}


def test_api_validation_requires_image() -> None:
    client = TestClient(create_app(make_agent()))
    resp = client.post("/api/stream/frames", json={"timestamp_s": 1.0})
    assert resp.status_code == 400