from __future__ import annotations

import base64
import json
import mimetypes
import os
import re
from pathlib import Path
from typing import Protocol

from .schemas import ChatAnswer, Citation, FrameObservation


IMAGE_QA_SYSTEM = """你是一个严谨的图文理解助手。
规则：
1. 只根据用户提供的图片可见内容回答，不猜、不补全常识。
2. 回答用中文，先给结论，再给图上依据（引用看到的文字）。
3. 如果图片里没有足够信息回答，直接回复「图中未显示」，不要编造。"""

FRAME_OBSERVER_SYSTEM = """你是视频帧观察器。只输出一个 JSON 对象，不要 Markdown、不要解释。
字段：
{
  "scene": "一句话描述画面",
  "visible_text": ["原样摘录画面中所有清晰可见的文字"],
  "products": ["画面中出现的商品/对象名称"],
  "price": "价格字符串或 null",
  "promotions": ["优惠、活动、买赠等信息"],
  "risks": ["二维码、联系方式、虚假承诺等需要注意的元素，没有则为空数组"],
  "summary": "一句话中文摘要"
}
如果某一字段没有内容，用空数组或 null。"""

STREAM_ANSWER_SYSTEM = """你是视频帧流问答助手。只能依据给定的帧观察记录回答，不能使用记录之外的知识。
如果记录中没有足够信息，回答「帧流中未提及」，并把 grounded 设为 false。
只输出一个 JSON 对象，不要 Markdown：
{
  "answer": "中文一句话回答",
  "grounded": true,
  "citations": [{"timestamp_s": 0.0, "quote": "来自哪条记录的可核验短语"}]
}
引用时间戳必须来自给定记录；没有依据时 citations 为空数组。"""


class VisionProvider(Protocol):
    def ask_image(self, image: str, question: str) -> str: ...

    def observe_frame(self, image: str, timestamp_s: float) -> FrameObservation: ...

    def answer_stream(self, observations: list[FrameObservation], question: str) -> ChatAnswer: ...


def to_image_url(image: str) -> str:
    """Accept http(s), data: URL, local path, or raw base64 string."""
    value = image.strip()
    if value.startswith(("http://", "https://", "data:image/")):
        return value
    path = Path(value)
    if path.exists() and path.is_file():
        mime = mimetypes.guess_type(path.name)[0] or "image/png"
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        return f"data:{mime};base64,{encoded}"
    return f"data:image/png;base64,{value}"


def extract_json_object(text: str) -> dict:
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        value = json.loads(cleaned)
        if isinstance(value, dict):
            return value
    except json.JSONDecodeError:
        pass
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start != -1 and end > start:
        candidate = cleaned[start : end + 1]
        try:
            value = json.loads(candidate)
            if isinstance(value, dict):
                return value
        except json.JSONDecodeError:
            pass
    return {}


def _as_list(value: object) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(x).strip() for x in value if str(x).strip()]
    if isinstance(value, str):
        return [value.strip()] if value.strip() else []
    return [str(value)]


class OpenAIVisionClient:
    """OpenAI-compatible client used by SiliconFlow / OpenAI / local gateways."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        vision_model: str | None = None,
        text_model: str | None = None,
        timeout: float = 90.0,
    ) -> None:
        from openai import OpenAI

        self.api_key = api_key or os.getenv("OPENAI_API_KEY", "")
        if not self.api_key:
            raise RuntimeError("OPENAI_API_KEY is required (or pass api_key).")
        self.base_url = base_url or os.getenv("OPENAI_BASE_URL", "https://api.siliconflow.cn/v1")
        self.vision_model = vision_model or os.getenv(
            "VISION_MODEL", "Qwen/Qwen3-VL-8B-Instruct"
        )
        self.text_model = text_model or os.getenv(
            "TEXT_MODEL", "deepseek-ai/DeepSeek-V4.1-Flash"
        )
        self.client = OpenAI(api_key=self.api_key, base_url=self.base_url, timeout=timeout)

    @property
    def model_name(self) -> str:
        return self.vision_model

    def _vision_completion(self, image: str, system_prompt: str, user_prompt: str) -> str:
        response = self.client.chat.completions.create(
            model=self.vision_model,
            temperature=0,
            messages=[
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": to_image_url(image)}},
                        {"type": "text", "text": user_prompt},
                    ],
                },
            ],
        )
        return (response.choices[0].message.content or "").strip()

    def ask_image(self, image: str, question: str) -> str:
        prompt = f"用户问题：{question}\n请只依据这张图片回答。"
        return self._vision_completion(image, IMAGE_QA_SYSTEM, prompt)

    def observe_frame(self, image: str, timestamp_s: float) -> FrameObservation:
        prompt = (
            f"这是视频流在 t={timestamp_s:.1f}s 的一帧。"
            "请按系统要求输出这一帧的 JSON 观察记录。"
        )
        raw = self._vision_completion(image, FRAME_OBSERVER_SYSTEM, prompt)
        data = extract_json_object(raw)
        if not data:
            # Never lose a frame: keep the raw output as summary for troubleshooting.
            return FrameObservation(
                timestamp_s=timestamp_s,
                summary=raw[:500] if raw else "视觉模型未能解析该帧",
                scene="未解析",
            )
        price = data.get("price")
        return FrameObservation(
            timestamp_s=timestamp_s,
            scene=str(data.get("scene") or ""),
            visible_text=_as_list(data.get("visible_text")),
            products=_as_list(data.get("products")),
            price=str(price) if price not in (None, "", "null") else None,
            promotions=_as_list(data.get("promotions")),
            risks=_as_list(data.get("risks")),
            summary=str(data.get("summary") or ""),
        )

    def answer_stream(
        self, observations: list[FrameObservation], question: str
    ) -> ChatAnswer:
        if not observations:
            return ChatAnswer(answer="当前还没有可用的视频帧记录。", grounded=False)

        lines = []
        for obs in observations:
            text = " | ".join(
                [
                    f"[t={obs.timestamp_s:.1f}s]",
                    f"摘要={obs.summary}",
                    f"文字={' / '.join(obs.visible_text)}",
                    f"商品={' / '.join(obs.products)}",
                    f"价格={obs.price or '无'}",
                    f"优惠={' / '.join(obs.promotions)}",
                ]
            )
            lines.append(text)
        context = "\n".join(lines)
        response = self.client.chat.completions.create(
            model=self.text_model,
            temperature=0,
            messages=[
                {"role": "system", "content": STREAM_ANSWER_SYSTEM},
                {
                    "role": "user",
                    "content": f"帧观察记录：\n{context}\n\n用户问题：{question}",
                },
            ],
        )
        raw = (response.choices[0].message.content or "").strip()
        data = extract_json_object(raw)
        if not data:
            return ChatAnswer(answer=raw or "模型未返回内容", grounded=False)
        citations: list[Citation] = []
        for item in data.get("citations") or []:
            try:
                citations.append(
                    Citation(
                        timestamp_s=float(item.get("timestamp_s", 0.0)),
                        quote=str(item.get("quote", "")),
                    )
                )
            except (TypeError, ValueError, AttributeError):
                continue
        return ChatAnswer(
            answer=str(data.get("answer") or "").strip(),
            grounded=bool(data.get("grounded", bool(citations))),
            citations=citations,
        )