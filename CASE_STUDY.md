# Case study — FramePilot: a vision agent that answers only what it can see (and says "not in the image" otherwise)

**One line:** Ask questions over a product photo, receipt or label — or over a video frame stream
— and get an answer grounded in visible text, with refusal when the information isn't there and
timestamp citations for video frames.

| | |
| --- | --- |
| Repo | https://github.com/1ouxilisi/framepilot-vision-agent |
| Stack | Python 3.12 · Qwen3-VL-8B (OpenAI-compatible VLM) · DeepSeek-V4.1-Flash · FastAPI · Streamlit · OpenCV · SQLite · Dify/Coze assets |
| Surfaces | `POST /api/vision/chat` · `POST /api/stream/ingest-video` · `POST /api/stream/frames` · `POST /api/stream/ask` · `GET /api/stream/timeline` · Streamlit UI |
| Write-up language | Chinese README (`README.md`) + this English 1-pager and `README.en.md` |

## The problem

"Chat with an image" demos are easy; the parts that matter to a client are:

- **Grounding** — the answer must come from what is visible, not from the model's prior.
- **Abstention** — when the photo doesn't show the origin/shelf-life, say so instead of inventing it.
- **Video** — a live stream is a timeline, not a single image: answers need timestamps and a window.

## What I built

- **Image QA with refusal** — a vision prompt forces JSON/grounded fields; the pipeline returns
  "图中未显示" when the model can't find the fact, and the eval scores refusal as a pass.
- **Video frame-stream agent** — OpenCV decodes MP4/MOV/WebM at a fixed interval (or frames are
  pushed via API), each frame is turned into a `FrameObservation` (`scene / visible_text / products
  / price / promotions / risks`), stored in a SQLite timeline keyed by `timestamp_s + source`,
  and questions are answered over the recent window with `grounded` + timestamp citations, or
  refused with "帧流中未提及".
- **Dify / Coze packaging** — a generic Dify 0.3.0 advanced-chat DSL, an Ollama variant (tested on
  self-hosted Dify 1.16.1 + `qwen3-vl:4b`, 2/2), and a Coze node-level blueprint.
- **Eval harness + offline baseline** — `scripts/evaluate.py` (real VLM), `scripts/ablation.py`
  (tesseract OCR + regex baseline, runs offline), `scripts/make_samples.py` to regenerate fixtures.

## Results

**Recorded real-VLM run** (2026-12-16, Qwen3-VL-8B + DeepSeek-V4.1-Flash, ~31 s):

| Item | Result |
| --- | --- |
| Image Q&A (original 5 cases) | **5/5** — price, spec, promo, receipt total, unanswerable origin |
| Video frame stream (3 frames from MP4 + 4 questions) | **4/4** — timestamp citations, unanswerable refused |
| Dify local check | 2/2 |
| pytest | 12 passed |

**Eval set expanded** to **10 image cases + 8 stream questions** (new: label shelf-life, coupon
threshold, invoice total, battery life, a hallucination trap where shelf-life is not shown; and
stream questions on timestamps, coupon mechanics, final price, spokesperson trap). The new cases
need a VLM API key to be scored — that run is pending, and the README says so instead of
claiming a number.

**OCR + regex baseline** (`python scripts/ablation.py`, tesseract 4.1.1 `chi_sim+eng`, offline,
scored with the same `score_case()`):

| Split | OCR + regex baseline | Recorded VLM (grounded) |
| --- | --- | --- |
| Original 5 image cases | 4/5 | **5/5** |
| Added 5 image cases | 4/5 | not run yet (needs API key) |
| All 10 image cases | 8/10 | — |

The baseline fails where OCR drops or garbles the field the question depends on: on `qa_spec.png`
the "容量：400ml" line is lost entirely; on `qa_invoice.png` "合计" is read as "Bit" and regex grabs
the first ¥ amount (599) instead of 619. Recovering those needs visual reading + grounding, not
more regex — and the refusal cases are exactly where a VLM can still hallucinate.

## How I'd run this on your data (fixed scope)

1. **Day 1–2** — collect 20–30 real photos/frames from your workflow (product labels, receipts,
   screenshots, stream captures), write golden answers and unanswerable traps.
2. **Day 3–5** — swap the sample fixtures for your images, run the eval, tune the refusal prompt and
   frame interval; wire the API into your tool (Dify/Coze/n8n or your backend).
3. **Day 6–7** — deploy, hand over the eval + OCR baseline so you can re-check after any prompt or
   model change.

Typical fit: e-commerce catalogue QA, receipt/invoice field checks, and live-stream monitoring
where "cite the frame or say it isn't there" matters.

**Commercials:** fixed price agreed on scope and acceptance before kick-off. Typical full delivery: USD 4k–11k / ¥30,000–80,000 (3–6 weeks); the one-week plan above is quoted as a fixed-scope pilot. Rates: https://1ouxilisi.github.io/services-en.html

## Limits

- Fixtures are clean synthetic cards; real footage has blur, occlusion and motion — sharpness
  filtering / scene-cut logic is not included yet.
- The real-VLM run covers the original 5 + 4 cases only; the expanded set has an OCR baseline only.
- Single-node SQLite timeline; no auth, rate limit or cost budget; Dify verified only on the local
  Ollama stack.

## Contact

Hongxin Zhang — https://1ouxilisi.github.io/ · 1401360873@qq.com