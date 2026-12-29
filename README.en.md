# FramePilot · Image Q&A + Video Frame-Stream Agent

[![tests](https://github.com/1ouxilisi/framepilot-vision-agent/actions/workflows/tests.yml/badge.svg)](https://github.com/1ouxilisi/framepilot-vision-agent/actions/workflows/tests.yml)

> Answers **only from what is visible** in an image / video frame; refuses when information is missing; stores frames in a timestamped timeline and returns answers with citations.

![sample](assets/samples/qa_price.png)

[中文](README.md) · [1-page case study](CASE_STUDY.md) · [OCR baseline](results/ablation.md)

> **Four-project LLM series**: [Spruce RAG](https://github.com/1ouxilisi/spruce-rag-qa) · [TaskPilot](https://github.com/1ouxilisi/taskpilot-langgraph-agent) · [LeadFlow](https://github.com/1ouxilisi/leadflow-ai-automation) · FramePilot (this repo) — [case-studies PDF](https://1ouxilisi.github.io/case-studies-en.pdf)

---

## Numbers first (real vision models, not mocked)

| Item | Result | Notes |
|---|---|---|
| Image Q&A | **5/5** | price, spec, promotion, receipt total, unanswerable (origin) |
| Video frame stream | **MP4 → 3 frames + 4/4 QA** | OpenCV decodes 10 s steps (0/10/20 s); timestamped citations and refusal |
| pytest | **12 passed** | offline: image QA, timeline, window filter, upsert, MP4 extraction, Dify DSL structure, API |
| Dify local check | **2/2** | self-hosted Dify 1.16.1 + Ollama `qwen3-vl:4b`; see [`integrations/dify/README.md`](integrations/dify/README.md) |
| OCR + regex baseline | **8/10 images** (4/5 original) | tesseract 4.1.1 `chi_sim+eng`; see [`results/ablation.md`](results/ablation.md) |

**Boundary first**: the eval set has expanded to **10 image cases + 8 stream questions**, but the real-VLM figures above cover only the original 5 image + 4 stream cases (2026-12-16). The 5 new image cases have only an OCR baseline; re-run `python scripts/evaluate.py` with an API key to fill in VLM numbers. Samples are script-generated clear information cards + a 25 s MP4 and do not represent the accuracy ceiling on real live-stream footage.

---

## What it does

- **Image chat**: upload a product photo / receipt / label and answer only from visible text; reply “图中未显示” (not shown in image) when information is missing.
- **Video frame stream**: upload MP4/MOV/WebM or push live frames via API → OpenCV samples frames at an interval → vision model extracts `scene / visible_text / products / price / promotions / risks` → SQLite timeline (deduplicated by `timestamp_s + source`) → answer over a window with `grounded` flag and timestamp citations; reply “帧流中未提及” (not mentioned in stream) when no record exists.
- **Dify / Coze assets**: `integrations/dify/vision-chat.dsl.yml` (generic Dify 0.3.0 `advanced-chat` DSL) and `vision-chat.ollama-qwen3vl.dsl.yml` (tested on self-hosted Dify 1.16.1 + Ollama); `integrations/coze/workflow-blueprint.md` is a node-level Coze build checklist.

---

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # set OPENAI_API_KEY; optional VISION_MODEL / TEXT_MODEL

streamlit run app/ui.py     # Image chat / Video frame stream tabs
uvicorn app.api:app --reload --port 8000

python -m pytest -q
python scripts/evaluate.py   # needs real vision/text model API key
python scripts/ablation.py   # offline OCR baseline (needs tesseract + chi_sim)
python scripts/make_samples.py  # rebuild 13 sample images + 25 s video
```

API: `POST /api/vision/chat`, `POST /api/stream/ingest-video`, `POST /api/stream/frames`, `POST /api/stream/ask`, `GET /api/stream/timeline`. `image` accepts an http(s) URL, `data:image/...`, local path or raw base64.

```bash
# image Q&A
curl -X POST http://127.0.0.1:8000/api/vision/chat -H "Content-Type: application/json" \
  -d '{"image":"assets/samples/qa_price.png","question":"How much is it?"}'
# ingest an MP4 at 10 s intervals
curl -X POST http://127.0.0.1:8000/api/stream/ingest-video -H "Content-Type: application/json" \
  -d '{"video":"assets/samples/stream_demo.mp4","interval_s":10,"max_frames":3}'
```

---

## Known boundaries

- Real VLM numbers cover only the original 5 image + 4 stream cases; new cases await an API-key rerun.
- Eval images are synthetic clear text cards; real live frames have blur, occlusion and motion and need sharpness filtering / scene cuts.
- Video ingest samples at fixed intervals; RTSP/WebSocket can push to `/api/stream/frames`, but this is not a full ffmpeg transcoding pipeline.
- Dify DSL was only tested on self-hosted Dify 1.16.1 + Ollama; Coze is a blueprint, not built in a real account.
- Timeline uses SQLite (single machine); multi-instance needs Postgres/Redis and concurrent-write handling. No auth, rate limits or cost budget.
- Frame Q&A depends on observation quality; if the VLM misreads a price/text, later answers inherit it — check frames individually in evals.

MIT © 2026 Hongxin Zhang.
