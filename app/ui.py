from __future__ import annotations

import os
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.agent import FramePilotAgent  # noqa: E402
from app.store import FrameStore  # noqa: E402
from app.vision import OpenAIVisionClient  # noqa: E402

SAMPLES = ROOT / "assets" / "samples"


def get_agent() -> FramePilotAgent | None:
    if "fp_agent" not in st.session_state:
        try:
            st.session_state.fp_agent = FramePilotAgent(
                OpenAIVisionClient(), FrameStore(":memory:")
            )
        except Exception as exc:  # noqa: BLE001
            st.session_state.fp_error = str(exc)
            return None
    return st.session_state.fp_agent


def main() -> None:
    st.set_page_config(page_title="FramePilot · 图文与视频帧流智能体", page_icon="🖼️", layout="wide")
    st.title("FramePilot · 图文对话 + 视频帧流智能体")
    st.caption(
        "真实视觉模型（Qwen3-VL）+ 帧观察时间线 + grounded 问答；"
        "样例为合成中文信息卡，可替换成真实商品图 / 直播帧。"
    )

    with st.sidebar:
        st.markdown("### 配置")
        st.write("视觉模型：", os.getenv("VISION_MODEL", "Qwen/Qwen3-VL-8B-Instruct"))
        st.write("文本模型：", os.getenv("TEXT_MODEL", "deepseek-ai/DeepSeek-V4.1-Flash"))
        st.write("API 密钥：", "已配置" if os.getenv("OPENAI_API_KEY") else "未配置")
        st.markdown("---")
        st.markdown("**功能**")
        st.markdown("- 图文问答：只依据图片可见内容回答，缺失信息拒答\n- 视频帧流：逐帧抽取观察 → SQLite 时间线 → 带时间戳引用问答")

    agent = get_agent()
    if agent is None:
        st.error(
            "未检测到 OPENAI_API_KEY。请复制 .env.example 为 .env 并填入 key，"
            "或设置环境变量后重启 Streamlit。"
        )
        return

    tab_chat, tab_stream = st.tabs(["图文对话", "视频帧流"])

    with tab_chat:
        st.subheader("上传一张图，直接提问")
        left, right = st.columns([1, 1])
        with left:
            sample = st.selectbox(
                "或选一个内置样例",
                ["不用样例，上传图片"] + sorted(p.name for p in SAMPLES.glob("qa_*.png")),
            )
            uploaded = st.file_uploader("上传图片", type=["png", "jpg", "jpeg", "webp"])
            image_bytes = None
            if uploaded is not None:
                image_bytes = uploaded.getvalue()
                st.image(image_bytes, caption=uploaded.name)
            elif sample != "不用样例，上传图片":
                path = SAMPLES / sample
                image_bytes = path.read_bytes()
                st.image(str(path), caption=sample)
        with right:
            question = st.text_area(
                "问题",
                value="这张图里的关键信息是什么？",
                height=100,
            )
            if st.button("发送图文问题", type="primary", use_container_width=True):
                if image_bytes is None:
                    st.warning("请先上传图片或选择一个样例。")
                elif not question.strip():
                    st.warning("请输入问题。")
                else:
                    import tempfile

                    suffix = Path(uploaded.name).suffix if uploaded is not None else ".png"
                    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as f:
                        f.write(image_bytes)
                        tmp_path = f.name
                    try:
                        with st.spinner("视觉模型读取图片中…"):
                            answer = agent.ask_image(tmp_path, question)
                        st.success("回答")
                        st.markdown(answer)
                    except Exception as exc:  # noqa: BLE001
                        st.error(f"调用失败：{exc}")
                    finally:
                        Path(tmp_path).unlink(missing_ok=True)

    with tab_stream:
        st.subheader("按时间戳摄入视频帧 → 形成时间线 → 基于时间线提问")
        col1, col2 = st.columns([1, 2])
        with col1:
            if st.button("加载示例帧流（0s / 10s / 20s）", use_container_width=True):
                agent.store.clear()
                st.session_state.stream_log = []
                for ts, name in [
                    (0.0, "stream_00.png"),
                    (10.0, "stream_10.png"),
                    (20.0, "stream_20.png"),
                ]:
                    with st.spinner(f"解析 {ts:.0f}s 帧…"):
                        rec = agent.ingest_frame(ts, str(SAMPLES / name), source="sample")
                        st.session_state.stream_log.append(rec.model_dump())
                st.success("已写入 3 帧")
            st.caption("也可以用 API 向 /api/stream/frames 持续推送实时帧。")

        with col2:
            records = agent.timeline()
            if records:
                st.dataframe(
                    [
                        {
                            "时间(s)": r.timestamp_s,
                            "场景": r.scene,
                            "可见文字": " / ".join(r.visible_text),
                            "价格": r.price,
                            "优惠": " / ".join(r.promotions),
                        }
                        for r in records
                    ],
                    use_container_width=True,
                    hide_index=True,
                )
            else:
                st.info("还没有帧记录，点击左侧按钮加载示例。")

            stream_question = st.text_input(
                "向帧流提问", value="视频里价格和优惠是什么？"
            )
            if st.button("提问帧流", type="primary", use_container_width=True):
                if not records:
                    st.warning("请先加载示例帧流。")
                elif not stream_question.strip():
                    st.warning("请输入问题。")
                else:
                    with st.spinner("基于时间线回答…"):
                        result = agent.answer_stream(stream_question)
                    st.success("回答")
                    st.markdown(result.answer)
                    if result.citations:
                        st.write(
                            "依据时间戳："
                            + "、".join(
                                f"{c.timestamp_s:.0f}s（{c.quote}）"
                                for c in result.citations
                            )
                        )
                    st.caption(f"grounded = {result.grounded}")


if __name__ == "__main__":
    main()