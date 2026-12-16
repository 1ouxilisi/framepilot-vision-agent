# FramePilot · 图文对话 + 视频帧流智能体

> 只依据图片/视频帧里**看得见的内容**回答；缺失信息明确拒答；视频帧按时间戳存入时间线，回答带引用。

![sample](assets/samples/qa_price.png)

## 结果（真实视觉模型，非 mock）

| 项目 | 结果 | 说明 |
| --- | --- | --- |
| 图文问答 | **5/5** | 价格、规格、满减、小票合计、不可回答问题（产地） |
| 视频帧流 | **3 帧抽取 + 4/4 问答** | 0s / 10s / 20s 三帧，回答带时间戳引用；未提及的问题拒答 |
| pytest | **8 passed** | 离线单测：图片问答、时间线、窗口过滤、upsert、API |
| 模型 | Qwen3-VL-8B + DeepSeek-V4.1-Flash | 真实 API 调用约 25 秒，明细见 [`results/eval_results.md`](results/eval_results.md) |

评测样例是脚本生成的合成中文信息卡，用于验证视觉读取、JSON 解析、时间线存储和 grounding，不代表真实直播画面识别上限。

## 它能做什么

- **图文对话**：上传商品图 / 小票 / 标签，提问后只根据可见文字回答；信息不足时回复「图中未显示」。
- **视频帧流智能体**：
  1. 每帧调用视觉模型抽取 `scene / visible_text / products / price / promotions / risks`；
  2. 写入 SQLite 时间线（按 `timestamp_s + source` 去重）；
  3. 基于最近窗口的帧记录回答问题，返回 `grounded` 与时间戳引用；记录没有的信息明确回复「帧流中未提及」。
- **Dify / 扣子素材**：`integrations/dify/vision-chat.dsl.yml` 可直接导入 Dify；`integrations/coze/workflow-blueprint.md` 是扣子节点级搭建清单。

## 架构

```text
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
- 「视频帧流」标签：点击「加载示例帧流」，查看时间线并提问（如「视频里价格和优惠是什么？」）。

### FastAPI

```bash
uvicorn app.api:app --reload --port 8000
```

```bash
# 图文问答
curl -X POST http://127.0.0.1:8000/api/vision/chat \
  -H "Content-Type: application/json" \
  -d '{"image":"assets/samples/qa_price.png","question":"多少钱？"}'

# 摄入一帧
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
pytest -q
python scripts/evaluate.py   # 需要真实视觉/文本模型 API key
python scripts/make_samples.py  # 重新生成 8 张样例图
```

## 项目结构

```text
app/
  agent.py        # FramePilotAgent：图文问答 + 帧流摄入 + 时间线问答
  api.py          # FastAPI：/api/vision/chat, /api/stream/*
  ui.py           # Streamlit 两标签界面
  store.py        # SQLite 帧时间线，upsert + 时间窗口过滤
  vision.py       # OpenAI 兼容视觉客户端 + JSON 解析 + 拒答/引用 prompt
  schemas.py      # Pydantic 模型
scripts/
  evaluate.py     # 真实 VLM 评测（5 图文 + 4 帧流问答）
  make_samples.py # 生成合成测试卡片
integrations/
  dify/vision-chat.dsl.yml
  coze/workflow-blueprint.md
tests/test_agent.py
results/eval_results.md
```

## 已知边界

- 评测图是合成清晰的文字卡片；真实直播画面有模糊、遮挡、运动，需要另做抽帧清晰度筛选。
- 时间线目前用 SQLite（单机）；多实例部署需换 PostgreSQL/Redis，并处理并发帧写入与去重。
- 帧流问答依赖观察记录质量；若 VLM 把价格/文字读错，后续回答也会沿用它，因此评测必须逐帧检查。
- 未接鉴权、限流与成本预算；接入生产前应在网关层加。