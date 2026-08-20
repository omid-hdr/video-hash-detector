from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse

from app.core.config import get_config
from app.ingestion.base import KafkaIngestorStub
from app.services.blacklist_service import BlacklistService
from app.services.detect_service import DetectService

router = APIRouter()
blacklist_service = BlacklistService()
detect_service = DetectService()


@router.get("/api/health")
def health() -> dict:
    cfg = get_config()
    return {
        "status": "ok",
        "app": cfg.app.name,
        "ingestion_mode": cfg.ingestion.mode,
        "thresholds": {
            "match": cfg.similarity.match_threshold,
            "review": cfg.similarity.review_threshold,
            "frame_match_distance": cfg.similarity.frame_match_distance,
        },
        "kafka_stub": KafkaIngestorStub().describe(),
    }


@router.get("/api/config")
def config_view() -> dict:
    cfg = get_config()
    return cfg.model_dump()


@router.get("/api/blacklist")
def get_blacklist() -> dict:
    items = blacklist_service.list_items()
    # trim heavy frame dumps in list view
    light = []
    for it in items:
        light.append(
            {
                "id": it["id"],
                "label": it["label"],
                "original_filename": it["original_filename"],
                "exact_sha256": it["exact_sha256"],
                "duration_sec": it["duration_sec"],
                "sampled_frame_count": it["sampled_frame_count"],
                "created_at": it["created_at"],
            }
        )
    return {"count": len(light), "items": light}


@router.post("/api/blacklist/upload")
async def upload_blacklist(
    file: UploadFile = File(...),
    label: str = Form(""),
    notes: str = Form(""),
) -> dict:
    if not file.filename:
        raise HTTPException(400, "filename required")
    data = await file.read()
    from io import BytesIO

    result = blacklist_service.add_video(
        filename=file.filename,
        stream=BytesIO(data),
        label=label or file.filename,
        notes=notes or None,
    )
    return {"ok": True, "item": {
        "id": result["id"],
        "label": result["label"],
        "original_filename": result["original_filename"],
        "exact_sha256": result["exact_sha256"],
        "sampled_frame_count": result["sampled_frame_count"],
        "duration_sec": result["duration_sec"],
    }}


@router.post("/api/detect")
async def detect(file: UploadFile = File(...)) -> dict:
    if not file.filename:
        raise HTTPException(400, "filename required")
    data = await file.read()
    from io import BytesIO

    result = detect_service.detect_stream(file.filename, BytesIO(data))
    return {"ok": True, "result": result}


@router.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    html_path = Path(__file__).resolve().parents[1] / "static" / "index.html"
    return HTMLResponse(html_path.read_text(encoding="utf-8"))
