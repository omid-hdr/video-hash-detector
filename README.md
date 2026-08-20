# Video Hash Detector
#
# Local perceptual + exact hashing service for known-bad video detection.
# Designed as a deployable MVP with a clear path to Kafka ingestion and Postgres.

## What it does

1. **Blacklist ingest** — upload known-bad videos; compute:
   - **SHA-256** (exact / bit-identical copies)
   - **Perceptual frame hashes** (pHash by default on sampled frames)
2. **Probe detect** — upload a test video; compare against the blacklist
3. **Threshold decisions**
   - `MATCH` — similarity ≥ `match_threshold` (default **0.85**)
   - `REVIEW` — in band [`review_threshold`, `match_threshold`) (default **0.55–0.85**)
   - `IGNORE` — below review threshold

## Architecture (scale-ready)

```
HTTP Upload ──┐
              ├──► VideoIngestor (port) ──► VideoHasher ──► Signature store (SQL)
Kafka Stub ───┘                              │
                                             ▼
                                      Similarity Matcher ──► Thresholds ──► Decision
```

- **Hexagonal ingestion**: `UploadIngestor` today; `KafkaIngestorStub` documents the future consumer contract.
- **Storage**: SQLAlchemy + SQLite locally; set `VHD_DATABASE_URL` / `config.yaml` to Postgres for scale.
- **Hashing pipeline**: frame sampling via OpenCV → ImageHash pHash/dHash/wHash + exact SHA-256.
- **API**: FastAPI; **UI**: single RTL HTML page for blacklist + probe testing.
- **CLI**: `scripts/cli.py` for headless smoke tests.

## Quick start (Windows / local)

```bash
cd F:\detective\video-hash-detector
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# run API + UI
uvicorn app.main:app --host 0.0.0.0 --port 8080 --reload
```

Open: http://127.0.0.1:8080/

### CLI

```bash
python -m scripts.cli blacklist-add path\to\bad.mp4 --label bad-1
python -m scripts.cli blacklist-list
python -m scripts.cli detect path\to\probe.mp4
```

### Tests

```bash
pytest -q
```

## Config

Edit `config.yaml`:

| Key | Meaning |
|-----|---------|
| `hashing.frame_sample_interval_sec` | Sample density |
| `hashing.perceptual_algo` | `phash` / `dhash` / `whash` |
| `similarity.match_threshold` | Auto MATCH |
| `similarity.review_threshold` | Human REVIEW band |
| `similarity.frame_match_distance` | Per-frame Hamming cutoff (normalized) |
| `ingestion.mode` | `upload` (active) / `kafka` (stub) |

Env overrides (prefix `VHD_`):

- `VHD_DATABASE_URL=postgresql+psycopg://...`
- `VHD_HOST`, `VHD_PORT`

## API

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/` | HTML UI |
| GET | `/api/health` | Health + thresholds + kafka stub info |
| GET | `/api/blacklist` | List blacklist |
| POST | `/api/blacklist/upload` | multipart: `file`, optional `label`, `notes` |
| POST | `/api/detect` | multipart: `file` → hashes + ranked similarity |

## Suggested local test plan

1. Put 2–3 **known-bad** clips in blacklist (same scene / re-encode if you have it).
2. Upload an **identical copy** → expect `MATCH` ~100% (exact SHA or near-perfect frames).
3. Upload a **similar** re-encoded / resized clip → expect high similarity; tune thresholds if needed.
4. Upload an **unrelated** clip → expect `IGNORE`.
5. Upload a **borderline** clip → expect `REVIEW`.

## Future Kafka wiring

Implement a consumer that materializes each message to disk (or object storage) and calls the same `DetectService.detect_path` / `BlacklistService.add_from_path`. Do not put hashing logic inside the Kafka client — keep the `VideoIngestor` boundary.

## Notes / limits (honest)

- Perceptual hashing is resilient to mild re-encode/resize; heavy crop, overlays, or scene remixes need lower thresholds or stronger descriptors (e.g. Meta vPDQ/TMK) later.
- Sampling every N seconds is a cost/accuracy trade-off; raise `max_frames` for long-form.
- This MVP stores media on local disk under `data/`; for production use object storage + only keep hashes in DB.

## License

Internal / project use — adapt as needed.
