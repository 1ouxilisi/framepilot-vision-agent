from __future__ import annotations

import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.agent import FramePilotAgent  # noqa: E402
from app.store import FrameStore  # noqa: E402
from app.vision import OpenAIVisionClient  # noqa: E402

SAMPLES = ROOT / "assets" / "samples"
RESULTS = ROOT / "results" / "eval_results.md"
REFUSAL_WORDS = [
    "图中未显示",
    "帧流中未提及",
    "未提及",
    "未显示",
    "未提到",
    "没有提到",
    "没有提及",
    "看不清",
    "无法确定",
    "不能确定",
    "没有提供",
]

IMAGE_CASES = [
    {
        "image": "qa_price.png",
        "question": "这瓶精华液多少钱？",
        "expect_groups": [["199"]],
    },
    {
        "image": "qa_spec.png",
        "question": "榨汁杯的容量是多少？",
        "expect_groups": [["400"]],
    },
    {
        "image": "qa_promo.png",
        "question": "满减活动是什么？",
        "expect_groups": [["200"], ["30"]],
    },
    {
        "image": "qa_receipt.png",
        "question": "小票上的合计金额是多少？",
        "expect_groups": [["368"]],
    },
    {
        "image": "qa_unknown.png",
        "question": "这个产品的产地是哪里？",
        "refuse": True,
    },
    # --- v2 cases (added 2026-12-21; real-VLM results pending, OCR baseline covers them offline) ---
    {
        "image": "qa_label.png",
        "question": "这瓶饮料的保质期是多久？",
        "expect_groups": [["12"]],
    },
    {
        "image": "qa_coupon.png",
        "question": "这张券满多少可以减 50？",
        "expect_groups": [["300"]],
    },
    {
        "image": "qa_invoice.png",
        "question": "这张小票合计多少钱？",
        "expect_groups": [["619"]],
    },
    {
        "image": "qa_battery.png",
        "question": "这款耳机的续航时间是多久？",
        "expect_groups": [["36"]],
    },
    {
        "image": "qa_hallucinate.png",
        "question": "这瓶维生素 C 片的保质期是多久？",
        "refuse": True,
    },
]

STREAM_CASES = [
    {
        "question": "视频里山茶花精华液的价格是多少？",
        "expect_groups": [["199"]],
    },
    {
        "question": "视频里有哪些优惠活动？",
        "expect_groups": [["买一送一", "买 1 送 1", "扫码领券", "满 200", "满200", "200减30", "200 减 30"]],
    },
    {
        "question": "山茶花精华液的规格是多少？",
        "expect_groups": [["30"]],
    },
    {
        "question": "视频里有没有提到发货地？",
        "refuse": True,
    },
    # --- v2 stream cases (added 2026-12-21; real-VLM run pending) ---
    {
        "question": "视频里 10 秒时提到的优惠是什么？",
        "expect_groups": [["买一送一", "买 1 送 1"]],
    },
    {
        "question": "视频里满 200 减 30 的券怎么领？",
        "expect_groups": [["扫码"]],
    },
    {
        "question": "视频里山茶花精华液的到手价是多少？",
        "expect_groups": [["199"]],
    },
    {
        "question": "视频里有没有提到品牌代言人？",
        "refuse": True,
    },
]
STREAM_FRAMES = [
    (0.0, "stream_00.png"),
    (10.0, "stream_10.png"),
    (20.0, "stream_20.png"),
]
STREAM_VIDEO = "stream_demo.mp4"
STREAM_INTERVAL_S = 10.0


def is_refusal(text: str) -> bool:
    return any(word in text for word in REFUSAL_WORDS)


def matches_groups(text: str, groups: list[list[str]]) -> bool:
    compact = re.sub(r"\s+", "", text).lower()
    for group in groups:
        if not any(re.sub(r"\s+", "", term).lower() in compact for term in group):
            return False
    return True


def score_case(text: str, case: dict) -> bool:
    if case.get("refuse"):
        return is_refusal(text)
    if is_refusal(text):
        return False
    return matches_groups(text, case["expect_groups"])


def main() -> int:
    client = OpenAIVisionClient()
    agent = FramePilotAgent(client, FrameStore(":memory:"))

    started = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    t0 = time.perf_counter()
    image_rows: list[dict] = []
    for case in IMAGE_CASES:
        q0 = time.perf_counter()
        answer = agent.ask_image(str(SAMPLES / case["image"]), case["question"])
        passed = score_case(answer, case)
        image_rows.append(
            {
                "image": case["image"],
                "question": case["question"],
                "answer": answer,
                "passed": passed,
                "latency_s": round(time.perf_counter() - q0, 2),
            }
        )
        print(("PASS" if passed else "FAIL"), "image", case["image"], "|", answer[:160])

    video_records = agent.ingest_video(
        str(SAMPLES / STREAM_VIDEO),
        interval_s=STREAM_INTERVAL_S,
        max_frames=len(STREAM_FRAMES),
        source=STREAM_VIDEO,
    )
    for observation in video_records:
        print(
            "FRAME",
            observation.timestamp_s,
            json.dumps(observation.model_dump(), ensure_ascii=False)[:200],
        )

    stream_rows: list[dict] = []
    for case in STREAM_CASES:
        q0 = time.perf_counter()
        result = agent.answer_stream(case["question"])
        text = result.answer + " " + " ".join(c.quote for c in result.citations)
        passed = score_case(text, case)
        if not case.get("refuse") and not result.grounded:
            passed = False
        stream_rows.append(
            {
                "question": case["question"],
                "answer": result.answer,
                "grounded": result.grounded,
                "citations": [c.model_dump() for c in result.citations],
                "passed": passed,
                "latency_s": round(time.perf_counter() - q0, 2),
            }
        )
        print(("PASS" if passed else "FAIL"), "stream", case["question"], "|", text[:160])

    image_passed = sum(1 for row in image_rows if row["passed"])
    stream_passed = sum(1 for row in stream_rows if row["passed"])
    total_seconds = round(time.perf_counter() - t0, 2)

    lines = [
        "# FramePilot 真实视觉模型评测结果",
        "",
        f"- 运行时间：{started}",
        f"- 视觉模型：`{client.vision_model}`",
        f"- 文本模型：`{client.text_model}`",
        f"- 图文问答：**{image_passed}/{len(image_rows)}**",
        f"- 帧流抽取 + 问答：从 `{STREAM_VIDEO}` 抽取 {len(video_records)} 帧，问答 **{stream_passed}/{len(stream_rows)}**",
        f"- 总耗时：{total_seconds} 秒（真实 API 调用）",
        "",
        "## 一、图文问答",
        "",
        "| # | 样例 | 问题 | 模型回答 | 结果 | 延迟 |",
        "|---|---|---|---|---|---|",
    ]
    for i, row in enumerate(image_rows, 1):
        answer = row["answer"].replace("\n", " ").replace("|", "\\|")
        lines.append(
            f"| {i} | {row['image']} | {row['question']} | {answer} | "
            f"{'PASS' if row['passed'] else 'FAIL'} | {row['latency_s']}s |"
        )

    lines += [
        "",
        "## 二、视频帧流",
        "",
        "由 `stream_demo.mp4` 按 10s 间隔真实解码抽帧（0s / 10s / 20s）："
        "0s 新品价 ¥199 / 30ml、10s 买一送一、20s 扫码领券 / 满 200 减 30。",
        "",
        "| # | 问题 | 回答 | grounded | 引用时间戳 | 结果 |",
        "|---|---|---|---|---|---|",
    ]
    for i, row in enumerate(stream_rows, 1):
        answer = row["answer"].replace("\n", " ").replace("|", "\\|")
        cits = ", ".join(f"{c['timestamp_s']:.1f}s" for c in row["citations"]) or "—"
        lines.append(
            f"| {i} | {row['question']} | {answer} | {row['grounded']} | {cits} | "
            f"{'PASS' if row['passed'] else 'FAIL'} |"
        )

    lines += [
        "",
        "## 三、评测口径",
        "",
        "- 图文：回答包含期望事实判 PASS；不可回答题识别为「图中未显示 / 看不清」判 PASS。",
        "- 帧流：先用 OpenCV 从 MP4 按 10s 间隔解码抽帧，帧观察记录来自真实 VLM；回答依据观察记录，且必须给出时间戳引用；"
        "记录中没有的信息判为未提及。",
        "- 样例图片为脚本生成的中文信息卡，用于验证视觉读取、格式解析、"
        "时间线存储与 grounding，不代表真实直播画面识别上限。",
        "",
    ]
    RESULTS.write_text("\n".join(lines), encoding="utf-8")
    print(f"image {image_passed}/{len(image_rows)}, stream {stream_passed}/{len(stream_rows)}")
    print(f"wrote {RESULTS}")
    return 0 if image_passed == len(image_rows) and stream_passed == len(stream_rows) else 1


if __name__ == "__main__":
    sys.exit(main())