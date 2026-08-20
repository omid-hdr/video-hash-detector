from __future__ import annotations

from pathlib import Path
from typing import Any, BinaryIO

from app.core.config import ensure_data_dirs, get_config
from app.core.thresholds import Decision, decide
from app.hashing.video_hasher import VideoHasher, VideoSignature
from app.ingestion.base import UploadIngestor
from app.similarity.matcher import SimilarityResult, compare_signatures
from app.storage.database import (
    BlacklistVideo,
    DetectionEvent,
    find_by_sha256,
    init_db,
    list_blacklist,
    session_scope,
)


class DetectService:
    def __init__(self) -> None:
        ensure_data_dirs()
        init_db()
        self.hasher = VideoHasher()
        self.ingestor = UploadIngestor()
        self.cfg = get_config()

    def detect_stream(self, filename: str, stream: BinaryIO) -> dict[str, Any]:
        dest = Path(self.cfg.storage.upload_dir)
        ingested = self.ingestor.save(filename, stream, dest)
        return self.detect_path(ingested.local_path, probe_filename=ingested.filename)

    def detect_path(self, path: str | Path, probe_filename: str | None = None) -> dict[str, Any]:
        path = Path(path)
        probe = self.hasher.hash_file(path)
        matches = self._match_against_blacklist(probe)
        best = matches[0] if matches else None
        best_sim = best["similarity"] if best else 0.0
        threshold = decide(best_sim)

        payload = {
            "probe": {
                "filename": probe_filename or probe.filename,
                "path": probe.path,
                "exact_sha256": probe.exact_sha256,
                "duration_sec": probe.duration_sec,
                "fps": probe.fps,
                "sampled_frame_count": probe.sampled_frame_count,
                "frame_hashes": [f.__dict__ for f in probe.frame_hashes],
                "perceptual_algo": probe.perceptual_algo,
                "hash_size": probe.hash_size,
            },
            "decision": threshold.decision.value,
            "decision_reason": threshold.reason,
            "thresholds": {
                "match": threshold.match_threshold,
                "review": threshold.review_threshold,
            },
            "best_match": best,
            "matches": matches,
            "blacklist_size": 0,
        }

        with session_scope() as s:
            bl_count = len(list_blacklist(s))
            payload["blacklist_size"] = bl_count
            ev = DetectionEvent(
                probe_filename=payload["probe"]["filename"],
                probe_sha256=probe.exact_sha256,
                best_blacklist_id=best["blacklist_id"] if best else None,
                best_similarity=best_sim,
                decision=threshold.decision.value,
                result_json=payload,
            )
            s.add(ev)
            s.commit()
            payload["detection_event_id"] = ev.id

        return payload

    def _match_against_blacklist(self, probe: VideoSignature) -> list[dict[str, Any]]:
        cfg = self.cfg.similarity
        results: list[dict[str, Any]] = []

        with session_scope() as s:
            # Fast path: exact sha
            exact_hits = find_by_sha256(s, probe.exact_sha256)
            rows = list_blacklist(s)

            for row in rows:
                cand = self._row_to_signature(row)
                sim: SimilarityResult = compare_signatures(probe, cand)
                results.append(
                    {
                        "blacklist_id": row.id,
                        "label": row.label,
                        "original_filename": row.original_filename,
                        "exact_sha256": row.exact_sha256,
                        "exact_match": sim.exact_match or any(r.id == row.id for r in exact_hits),
                        "similarity": round(sim.similarity, 6),
                        "similarity_percent": round(sim.similarity * 100.0, 2),
                        "matched_frames": sim.matched_frames,
                        "compared_frames": sim.compared_frames,
                        "mean_frame_distance": round(sim.mean_frame_distance, 6),
                        "detail": sim.detail,
                        "decision": decide(sim.similarity).decision.value,
                    }
                )

        results.sort(key=lambda x: x["similarity"], reverse=True)
        return results[: cfg.top_k]

    @staticmethod
    def _row_to_signature(row: BlacklistVideo) -> VideoSignature:
        from app.hashing.video_hasher import FrameHash

        frames = [FrameHash(**f) for f in (row.frame_hashes or [])]
        return VideoSignature(
            path=row.stored_path,
            filename=row.original_filename,
            exact_sha256=row.exact_sha256,
            perceptual_algo=row.perceptual_algo,
            hash_size=row.hash_size,
            duration_sec=row.duration_sec,
            fps=row.fps,
            sampled_frame_count=row.sampled_frame_count,
            frame_hashes=frames,
        )
