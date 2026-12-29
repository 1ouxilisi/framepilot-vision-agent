# FramePilot · 图文对话 + 视频帧流智能体

[![tests](https://github.com/1ouxilisi/framepilot-vision-agent/actions/workflows/tests.yml/badge.svg)](https://github.com/1ouxilisi/framepilot-vision-agent/actions/workflows/tests.yml)

> 只依据图片 / 视频帧里**看得见的内容**回答；缺失信息明确拒答；视频帧按时间戳存入时间线，回答带引用。

![sample](assets/samples/qa_price.png)

[English README](README.en.md) · [1-page case study](CASE_STUDY.md) · [OCR baseline](results/ablation.md)

> **四项目 LLM 系列**：[Spruce RAG](https://github.com/1ouxilisi/spruce-rag-qa) · [TaskPilot](https://github.com/1ouxilisi/taskpilot-langgraph-agent) · [LeadFlow](https://github.com/1ouxilisi/leadflow-ai-automation) · FramePilot（本仓库） — [案例合订 PDF](https://1ouxilisi.github.io/case-studies-en.pdf)

---

## 先看数字（真实视觉模型，非 mock）

| 项目 | 结果 | 说明 |
|---|---|---|
| 图文问答 | **5/5** | 价格、规格、满减、小票合计、不可回答问题（产地） |
| 视频帧流 | **MP4 抽 3 帧 + 4/4 问答** | OpenCV 按 10 s 真实解码 0/10/20 s；带时间戳引用与拒答 |
| pytest | **12 passed** | 离线单测：图片问答、时间线、窗口过滤、upsert、MP4 抽帧、Dify DSL 结构、API |
| Dify 本地验证 | **2/2** | Dify 1.16.1 + Ollama `qwen3-vl:4b`；见 [`integrations/dify/README.md`](integrations/dify/README.md) |
| OCR + regex 基线 | **8/10 图**（原 5 题 4/5） | tesseract 4.1.1 `chi_sim+eng`；见 [`results/ablation.md`](results/ablation.md) |

**边界先说清：** 评测集已扩到 **10 道图文 + 8 道帧流**，但上面的真实 VLM 数字只覆盖原 5 道图文 + 4 道帧流（2026-12-16）。新增 5 道图文题目前只有 OCR 基线，需配 API key 重跑 `python scripts/evaluate.py` 补 VLM 数字。样例是脚本生成的清晰信息卡 + 25 秒 MP4，不代表真实直播画面识别上限。

---

## 它能做什么

- **图文对话**：上传商品图 / 小票 / 标签，只根据可见文字回答；信息不足回复「图中未显示」。
- **视频帧流**：上传 MP4/MOV/WebM 或通过 API 推送实时帧 → OpenCV 按间隔抽帧 → 视觉模型抽取 `scene / visible_text / products / price / promotions / risks` → SQLite 时间线（`timestamp_s + source` 去重）→ 基于窗口回答，返回 `grounded` 与时间戳引用；没有的记录回复「帧流中未提及」。
- **Dify / 扣子素材**：`integrations/dify/vision-chat.dsl.yml`（通用 Dify 0.3.0 `advanced-chat` DSL）与 `vision-chat.ollama-qwen3vl.dsl.yml`（已在自部署 Dify 1.16.1 + Ollama 实测）；`integrations/coze/workflow-blueprint.md` 是扣子节点级搭建清单。

---

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # 填 OPENAI_API_KEY；可改 VISION_MODEL / TEXT_MODEL

streamlit run app/ui.py     # 图文对话 / 视频帧流两个标签
uvicorn app.api:app --reload --port 8000

python -m pytest -q
python scripts/evaluate.py   # 需真实视觉/文本模型 API key
python scripts/ablation.py   # 离线 OCR 基线（需 tesseract + chi_sim）
python scripts/make_samples.py  # 重建 13 张样例图 + 25s 视频
```

API：`POST /api/vision/chat`、`POST /api/stream/ingest-video`、`POST /api/stream/frames`、`POST /api/stream/ask`、`GET /api/stream/timeline`。`image` 支持 http(s) URL、`data:image/...`、本地路径或裸 base64。

```bash
# 图文问答
curl -X POST http://127.0.0.1:8000/api/vision/chat -H "Content-Type: application/json" \
  -d '{"image":"assets/samples/qa_price.png","question":"多少钱？"}'
# 从 MP4 按 10s 抽帧并摄入
curl -X POST http://127.0.0.1:8000/api/stream/ingest-video -H "Content-Type: application/json" \
  -d '{"video":"assets/samples/stream_demo.mp4","interval_s":10,"max_frames":3}'
```

---

## 已知边界

- 真实 VLM 数字只覆盖原 5 道图文 + 4 道帧流；新增题待用 API key 补跑。
- 评测图是合成清晰文字卡；真实直播画面有模糊、遮挡、运动，需要另做清晰度筛选 / 场景切帧。
- 视频摄入按固定间隔抽帧；RTSP/WebSocket 可直接调 `/api/stream/frames` 推送，不是 ffmpeg 全量转码管线。
- Dify DSL 仅在自部署 Dify 1.16.1 + Ollama 环境实测；扣子仅为蓝图，未在真实账号搭建。
- 时间线用 SQLite（单机）；多实例需 Postgres/Redis 并处理并发写入。未接鉴权、限流与成本预算。
- 帧流问答依赖观察记录质量；VLM 读错价格/文字时后续回答会沿用，评测必须逐帧检查。

MIT © 2026 Hongxin Zhang。
