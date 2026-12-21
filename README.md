# FramePilot · 图文对话 + 视频帧流智能体

[![tests](https://github.com/1ouxilisi/framepilot-vision-agent/actions/workflows/tests.yml/badge.svg)](https://github.com/1ouxilisi/framepilot-vision-agent/actions/workflows/tests.yml)

> 只依据图片/视频帧里**看得见的内容**回答；缺失信息明确拒答；视频帧按时间戳存入时间线，回答带引用。

![sample](assets/samples/qa_price.png)

> English README: [`README.en.md`](README.en.md) · 英文案例页（1 页）: [`CASE_STUDY.md`](CASE_STUDY.md) · OCR 基线对比: [`results/ablation.md`](results/ablation.md)

> **四项目 LLM 系列**：[Spruce RAG](https://github.com/1ouxilisi/spruce-rag-qa) · [TaskPilot](https://github.com/1ouxilisi/taskpilot-langgraph-agent) · [LeadFlow](https://github.com/1ouxilisi/leadflow-ai-automation) · FramePilot（本仓库） — 四项目案例合订 PDF：[case-studies-en.pdf](https://1ouxilisi.github.io/case-studies-en.pdf)

## 结果（真实视觉模型，非 mock）

| 项目 | 结果 | 说明 |
| --- | --- | --- |
| 图文问答 | **5/5** | 价格、规格、满减、小票合计、不可回答问题（产地） |
| 视频帧流 | **MP4 抽 3 帧 + 4/4 问答** | OpenCV 从 `stream_demo.mp4` 按 10s 真实解码抽 0s/10s/20s；回答带时间戳引用；未提及的问题拒答 |
| pytest | **12 passed** | 离线单测：图片问答、时间线、窗口过滤、upsert、MP4 抽帧、视频摄入、Dify DSL 结构、API |
| 模型 | Qwen3-VL-8B + DeepSeek-V4.1-Flash | 真实 API 调用约 31 秒，明细见 [`results/eval_results.md`](results/eval_results.md) |
| Dify 本地验证 | **2/2** | 自部署 Dify 1.16.1 + Ollama `qwen3-vl:4b`：规格/价格答对，缺失信息回复「图中未显示」；见 [`integrations/dify/README.md`](integrations/dify/README.md) |
| OCR + regex 基线 | **8/10 图**（原 5 题 4/5） | tesseract 4.1.1 `chi_sim+eng` + 正则，离线；见 [`results/ablation.md`](results/ablation.md) |

评测集已扩到 **10 道图文题 + 8 道帧流题**（`scripts/evaluate.py`，样例在 `assets/samples/`）。上面的真实 VLM 结果记录的是原 5 道图文题 + 4 道帧流题（2026-12-16）；新增 5 道图文题（保质期、优惠券门槛、小票合计、续航、幻觉陷阱）目前只有 OCR 基线结果，需配 API key 重跑 `python scripts/evaluate.py` 补上 VLM 数字。

评测样例是脚本生成的合成中文信息卡与 25 秒示例 MP4，用于验证视频解码抽帧、视觉读取、JSON 解析、时间线存储和 grounding，不代表真实直播画面识别上限。

## 它能做什么

- **图文对话**：上传商品图 / 小票 / 标签，提问后只根据可见文字回答；信息不足时回复「图中未显示」。
- **视频帧流智能体**：
  1. 支持上传 MP4/MOV/WebM，用 OpenCV 按固定时间间隔真实解码抽帧（或通过 API 持续推送实时帧）；
  2. 每帧调用视觉模型抽取 `scene / visible_text / products / price / promotions / risks`；
  3. 写入 SQLite 时间线（按 `timestamp_s + source` 去重）；
  4. 基于最近窗口的帧记录回答问题，返回 `grounded` 与时间戳引用；记录没有的信息明确回复「帧流中未提及」。
- **Dify / 扣子素材**：`integrations/dify/vision-chat.dsl.yml` 是通用 Dify 0.3.0 `advanced-chat` DSL（`sys.query` / `sys.files`，含结构测试）；`vision-chat.ollama-qwen3vl.dsl.yml` 是适配本地 Ollama 的版本，已在自部署 Dify 1.16.1 + Ollama `qwen3-vl:4b` 实测（规格/价格答对、信息不足拒答）；`integrations/coze/workflow-blueprint.md` 是扣子节点级搭建清单。

## 架构

```text
MP4 视频 ─► OpenCV 按间隔抽帧 (JPEG data URL)
                              │
图片/帧 URL ─► VisionClient (OpenAI-compatible VLM, Qwen3-VL)
                    │
                    ├─ 图文问答 ──► grounded 回答 / 拒答
                    │
                    └─ observe_frame ─► FrameObservation ─► SQLite 时间线
                                                              │
提问 ─────────────────────────────────────────────► answer_stream (文本 LLM)
                                                              └─► answer + citations
```

## 快速开始

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # 填入 OPENAI_API_KEY；可改 VISION_MODEL / TEXT_MODEL
```

### Streamlit 界面

```bash
streamlit run app/ui.py
```

- 「图文对话」标签：选内置样例或上传图片，直接提问。
- 「视频帧流」标签：点击「加载示例视频」从 MP4 真实抽帧，或上传自己的视频，设置抽帧间隔后查看时间线并提问（如「视频里价格和优惠是什么？」）。

### FastAPI

```bash
uvicorn app.api:app --reload --port 8000
```

```bash
# 图文问答
curl -X POST http://127.0.0.1:8000/api/vision/chat \
  -H "Content-Type: application/json" \
  -d '{"image":"assets/samples/qa_price.png","question":"多少钱？"}'

# 从 MP4 按 10s 间隔抽帧并摄入
curl -X POST http://127.0.0.1:8000/api/stream/ingest-video \
  -H "Content-Type: application/json" \
  -d '{"video":"assets/samples/stream_demo.mp4","interval_s":10,"max_frames":3}'

# 摄入单帧（实时流/截屏）
curl -X POST http://127.0.0.1:8000/api/stream/frames \
  -H "Content-Type: application/json" \
  -d '{"timestamp_s":0,"image":"assets/samples/stream_00.png","source":"demo"}'

# 向帧流提问
curl -X POST http://127.0.0.1:8000/api/stream/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"视频里有优惠吗？","window_s":60}'

# 查看时间线
curl "http://127.0.0.1:8000/api/stream/timeline?window_s=60"
```

`image` 支持 http(s) URL、`data:image/...`、本地路径或裸 base64，方便接入直播抽帧/相机截图。

## 复跑评测与测试

```bash
python -m pytest -q
python scripts/evaluate.py   # 需要真实视觉/文本模型 API key
python scripts/ablation.py   # OCR + regex 基线，离线（需 tesseract + chi_sim）
python scripts/make_samples.py  # 重新生成 13 张样例图 + 25s 示例 MP4
```

## 项目结构

```text
app/
  agent.py        # FramePilotAgent：图文问答 + 帧流摄入 + 视频抽帧 + 时间线问答
  api.py          # FastAPI：/api/vision/chat, /api/stream/*, /api/stream/ingest-video
  ui.py           # Streamlit 两标签界面（图片问答 / 视频上传与帧流）
  store.py        # SQLite 帧时间线，upsert + 时间窗口过滤
  video.py        # OpenCV 解码 MP4，按时间间隔抽帧为 JPEG data URL
  vision.py       # OpenAI 兼容视觉客户端 + JSON 解析 + 拒答/引用 prompt
  schemas.py      # Pydantic 模型
scripts/
  evaluate.py     # 真实 VLM 评测（10 图文 + MP4 抽帧 + 8 帧流问答）
  ablation.py     # tesseract OCR + regex 基线，与 evaluate 共用 score_case()
  make_samples.py # 生成合成测试卡片 + 示例 MP4
integrations/
  dify/vision-chat.dsl.yml
  dify/vision-chat.ollama-qwen3vl.dsl.yml
  coze/workflow-blueprint.md
tests/test_agent.py
results/eval_results.md       # 真实 VLM 记录（原 5 + 4）
results/ablation.md           # OCR 基线（10 道图文题）
README.en.md / CASE_STUDY.md  # 英文 README 与 1 页案例
```

## 已知边界

- 真实 VLM 结果只覆盖原 5 道图文题 + 4 道帧流题；扩到 10 + 8 后新增题的 VLM 数字待补（需 API key）。
- 评测图是合成清晰的文字卡片，示例视频也是由这 3 张卡片拼成 25 秒 MP4；真实直播画面有模糊、遮挡、运动，需要另做清晰度筛选/场景切帧。
- 视频摄入目前按固定时间间隔抽帧（OpenCV）；RTSP/WebSocket 等实时流可直接调用 `/api/stream/frames` 推送，不是 ffmpeg 全量转码管线。
- Dify DSL 仅在自部署 Dify 1.16.1 + Ollama `qwen3-vl:4b` 环境实测，未在 Dify Cloud 或企业租户环境验证；扣子仅为节点级搭建清单，未在真实账号内搭建。
- 时间线目前用 SQLite（单机）；多实例部署需换 PostgreSQL/Redis，并处理并发帧写入与去重。
- 帧流问答依赖观察记录质量；若 VLM 把价格/文字读错，后续回答也会沿用它，因此评测必须逐帧检查。
- 未接鉴权、限流与成本预算；接入生产前应在网关层加。
