# FramePilot · Image Q&A + Video Frame-Stream Agent

[![tests](https://github.com/1ouxilisi/framepilot-vision-agent/actions/workflows/tests.yml/badge.svg)](https://github.com/1ouxilisi/framepilot-vision-agent/actions/workflows/tests.yml)

> **Four-project LLM series:** [Spruce RAG](https://github.com/1ouxilisi/spruce-rag-qa) · [TaskPilot](https://github.com/1ouxilisi/taskpilot-langgraph-agent) · [LeadFlow](https://github.com/1ouxilisi/leadflow-ai-automation) · FramePilot (this repo) — all four case studies in one PDF: [case-studies-en.pdf](https://1ouxilisi.github.io/case-studies-en.pdf)

> Answers **only from what is visible** in the image / video frame; refuses when the information is
> missing; video frames go into a timestamped timeline and answers come back with citations.

![sample](assets/samples/qa_price.png)

## Results (real vision models, not mocked)

| Item | Result | Notes |
| --- | --- | --- |
| Image Q&A | **5/5** | price, spec, promotion, receipt total, unanswerable (origin) — recorded 2026-12-16 |
| Video frame stream | **MP4 → 3 frames + 4/4 QA** | OpenCV decodes `stream_demo.mp4` at 10 s steps (0 s / 10 s / 20 s); answers carry timestamp citations; unanswerable question refused |
| pytest | **12 passed** | offline: image QA, timeline, window filter, upsert, MP4 frame extraction, video ingest, Dify DSL structure, API |
| Models | Qwen3-VL-8B + DeepSeek-V4.1-Flash | real API calls, ~31 s total; details in [`results/eval_results.md`](results/eval_results.md) |
| Dify local check | **2/2** | self-hosted Dify 1.16.1 + Ollama `qwen3-vl:4b`: spec/price correct, missing info → "图中未显示"; see [`integrations/dify/README.md`](integrations/dify/README.md) |
| OCR + regex baseline | **8/10** images (4/5 original) | tesseract 4.1.1 `chi_sim+eng` + regex, offline; see [`results/ablation.md`](results/ablation.md) |

**Eval-set status:** the set has been expanded to **10 image cases + 8 stream questions**
(`scripts/evaluate.py`, fixtures in `assets/samples/`). The real-VLM run recorded above covers the
original 5 image cases and 4 stream questions; the 5 new cases (label, coupon, invoice, battery,
hallucination trap) have an OCR baseline only — re-run `python scripts/evaluate.py` with an API
key to fill them in.

The evaluation fixtures are script-generated synthetic Chinese info cards and a 25 s sample MP4.
They verify video decoding, visual reading, JSON parsing, timeline storage and grounding — not
the accuracy ceiling on real live-stream footage.

## What it does

- **Image chat** — upload a product photo / receipt / label, ask a question, get an answer grounded
  only in the visible text; when information is missing it replies "图中未显示" (not shown in image).
- **Video frame-stream agent**:
  1. Upload MP4/MOV/WebM: OpenCV decodes frames at a fixed interval (or push live frames via API);
  2. Each frame goes to the vision model for `scene / visible_text / products / price / promotions / risks`;
  3. Observations are written to a SQLite timeline (deduplicated by `timestamp_s + source`);
  4. Questions are answered over the recent window of frame records, with `grounded` flag and
     timestamp citations; anything not in the records is refused with "帧流中未提及".
- **Dify / Coze assets** — `integrations/dify/vision-chat.dsl.yml` is a generic Dify 0.3.0
  `advanced-chat` DSL (`sys.query` / `sys.files`, structure-tested); `vision-chat.ollama-qwen3vl.dsl.yml`
  adapts it to local Ollama and was tested on self-hosted Dify 1.16.1 + Ollama `qwen3-vl:4b`;
  `integrations/coze/workflow-blueprint.md` is a node-level build checklist.

## Architecture

```text
MP4 video ─► OpenCV frames at interval (JPEG data URL)
                              │
image / frame URL ─► VisionClient (OpenAI-compatible VLM, Qwen3-VL)
                    │
                    ├─ image QA ──► grounded answer / refusal
                    │
                    └─ observe_frame ─► FrameObservation ─► SQLite timeline
                                                              │
question ────────────────────────────────────────────► answer_stream (text LLM)
                                                              └─► answer + citations
```

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # fill OPENAI_API_KEY; optionally VISION_MODEL / TEXT_MODEL
```

### Streamlit UI

```bash
streamlit run app/ui.py
```

- "Image chat" tab: pick a built-in sample or upload an image and ask directly.
- "Video frame stream" tab: click "Load sample video" to decode frames from the MP4, or upload your
  own video, set the interval, inspect the timeline and ask (e.g. "What are the price and promotions?").

### FastAPI

```bash
uvicorn app.api:app --reload --port 8000
```

```bash
# Image QA
curl -X POST http://127.0.0.1:8000/api/vision/chat \
  -H "Content-Type: application/json" \
  -d '{"image":"assets/samples/qa_price.png","question":"多少钱？"}'

# Ingest frames from an MP4 at 10 s intervals
curl -X POST http://127.0.0.1:8000/api/stream/ingest-video \
  -H "Content-Type: application/json" \
  -d '{"video":"assets/samples/stream_demo.mp4","interval_s":10,"max_frames":3}'

# Ingest a single frame (live stream / screenshot)
curl -X POST http://127.0.0.1:8000/api/stream/frames \
  -H "Content-Type: application/json" \
  -d '{"timestamp_s":0,"image":"assets/samples/stream_00.png","source":"demo"}'

# Ask the frame stream
curl -X POST http://127.0.0.1:8000/api/stream/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"视频里有优惠吗？","window_s":60}'

# Timeline
curl "http://127.0.0.1:8000/api/stream/timeline?window_s=60"
```

`image` accepts an http(s) URL, `data:image/...`, a local path or raw base64 — easy to plug in a
live-stream frame grabber or a camera screenshot.

## Re-running evaluation and tests

```bash
python -m pytest -q
python scripts/evaluate.py   # needs a real vision/text model API key
python scripts/ablation.py   # OCR + regex baseline, offline (needs tesseract + chi_sim)
python scripts/make_samples.py  # regenerate 13 sample images (+ 25 s MP4)
```

## Project layout

```text
app/
  agent.py        # FramePilotAgent: image QA + frame ingest + video decode + timeline QA
  api.py          # FastAPI: /api/vision/chat, /api/stream/*, /api/stream/ingest-video
  ui.py           # Streamlit two-tab UI (image QA / video upload & frame stream)
  store.py        # SQLite frame timeline, upsert + time-window filter
  video.py        # OpenCV MP4 decode, frames at interval as JPEG data URLs
  vision.py       # OpenAI-compatible vision client + JSON parsing + refusal/citation prompt
  schemas.py      # Pydantic models
scripts/
  evaluate.py     # real-VLM eval (10 image cases + MP4 frames + 8 stream questions)
  ablation.py     # tesseract OCR + regex baseline, scored with the same score_case()
  make_samples.py # generates the synthetic cards + sample MP4
integrations/
  dify/vision-chat.dsl.yml
  dify/vision-chat.ollama-qwen3vl.dsl.yml
  coze/workflow-blueprint.md
tests/test_agent.py
results/eval_results.md   # recorded real-VLM run (original 5 + 4)
results/ablation.md       # OCR baseline on all 10 image cases
CASE_STUDY.md             # 1-page English case study
```

## Known limits

- Eval images are clean synthetic text cards and the sample video is three of those cards stitched
  into 25 s; real live footage has blur, occlusion and motion — needs sharpness filtering / scene
  cuts before production.
- Video ingest samples at fixed intervals with OpenCV; RTSP/WebSocket streams can push frames via
  `/api/stream/frames`; it is not an ffmpeg full-transcode pipeline.
- The Dify DSL was only verified on self-hosted Dify 1.16.1 + Ollama `qwen3-vl:4b`, not on Dify
  Cloud / enterprise tenants; the Coze file is a build checklist, not a tested workflow.
- Timeline is single-node SQLite; multi-instance deployment needs PostgreSQL/Redis plus concurrent
  write/dedup handling.
- Stream QA inherits observation quality: if the VLM misreads a price, later answers repeat it —
  per-frame review remains necessary.
- No auth, rate limiting or cost budget yet; add them at the gateway before production.