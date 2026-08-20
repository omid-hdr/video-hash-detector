from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, BinaryIO

from app.core.config import ensure_data_dirs, get_config
from app.hashing.video_hasher import VideoHasher, VideoSignature
from app.ingestion.base import UploadIngestor
from app.storage.database import BlacklistVideo, init_db, list_blacklist, session_scope


class BlacklistService:
    def __init__(self) -> None:
        ensure_data_dirs()
        init_db()
        self.hasher = VideoHasher()
        self.ingestor = UploadIngestor()
        self.cfg = get_config()

    def add_video(
        self,
        filename: str,
        stream: BinaryIO,
        label: str = "",
        notes: str | None = None,
    ) -> dict[str, Any]:
        dest = Path(self.cfg.storage.blacklist_media_dir)
        ingested = self.ingestor.save(filename, stream, dest)
        sig = self.hasher.hash_file(ingested.local_path)
        return self._persist(sig, label=label or ingested.filename, notes=notes)

    def add_from_path(self, path: str | Path, label: str = "", notes: str | None = None) -> dict[str, Any]:
        path = Path(path)
        dest_dir = Path(self.cfg.storage.blacklist_media_dir)
        dest_dir.mkdir(parents=True, exist_ok=True)
        target = dest_dir / path.name
        if path.resolve() != target.resolve():
            shutil.copy2(path, target)
        sig = self.hasher.hash_file(target)
        return self._persist(sig, label=label or path.name, notes=notes)

    def list_items(self) -> list[dict[str, Any]]:
        with session_scope() as s:
            rows = list_blacklist(s)
            return [self._serialize(r) for r in rows]

    def _persist(self, sig: VideoSignature, label: str, notes: str | None) -> dict[str, Any]:
        with session_scope() as s:
            row = BlacklistVideo(
                label=label,
                original_filename=sig.filename,
                stored_path=sig.path,
                exact_sha256=sig.exact_sha256,
                perceptual_algo=sig.perceptual_algo,
                hash_size=sig.hash_size,
                duration_sec=sig.duration_sec,
                fps=sig.fps,
                sampled_frame_count=sig.sampled_frame_count,
                frame_hashes=[f.__dict__ for f in sig.frame_hashes],
                notes=notes,
            )
            s.add(row)
            s.commit()
            s.refresh(row)
            return self._serialize(row)

    @staticmethod
    def _serialize(row: BlacklistVideo, sig: VideoSignature | None = None) -> dict[str, Any]:
        return {
            "id": row.id,
            "label": row.label,
            "original_filename": row.original_filename,
            "stored_path": row.stored_path,
            "exact_sha256": row.exact_sha256,
            "perceptual_algo": row.perceptual_algo,
            "hash_size": row.hash_size,
            "duration_sec": row.duration_sec,
            "fps": row.fps,
            "sampled_frame_count": row.sampled_frame_count,
            "frame_hashes": row.frame_hashes,
            "notes": row.notes,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
