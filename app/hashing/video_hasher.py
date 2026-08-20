from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from app.core.config import HashingCfg, get_config
from app.hashing.exact import sha256_file
from app.hashing.perceptual import hash_to_hex, perceptual_hash_image


@dataclass
class FrameHash:
    index: int
    timestamp_sec: float
    phash_hex: str


@dataclass
class VideoSignature:
    """Stable multi-hash signature for a video file.

    - exact_sha256: bit-identical file match
    - frame_hashes: perceptual hashes of sampled frames (near-duplicate / re-encode resilient)
    - duration_sec / fps / frame_count: metadata helpers
    """

    path: str
    filename: str
    exact_sha256: str
    perceptual_algo: str
    hash_size: int
    duration_sec: float
    fps: float
    sampled_frame_count: int
    frame_hashes: list[FrameHash] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        return d

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "VideoSignature":
        frames = [FrameHash(**f) for f in data.get("frame_hashes", [])]
        return cls(
            path=data["path"],
            filename=data["filename"],
            exact_sha256=data["exact_sha256"],
            perceptual_algo=data["perceptual_algo"],
            hash_size=data["hash_size"],
            duration_sec=float(data["duration_sec"]),
            fps=float(data["fps"]),
            sampled_frame_count=int(data["sampled_frame_count"]),
            frame_hashes=frames,
        )


class VideoHasher:
    def __init__(self, cfg: HashingCfg | None = None) -> None:
        self.cfg = cfg or get_config().hashing

    def hash_file(self, path: str | Path) -> VideoSignature:
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(str(path))

        exact = sha256_file(path)
        frames, duration, fps = self._sample_frame_hashes(path)

        return VideoSignature(
            path=str(path.resolve()),
            filename=path.name,
            exact_sha256=exact,
            perceptual_algo=self.cfg.perceptual_algo,
            hash_size=self.cfg.hash_size,
            duration_sec=duration,
            fps=fps,
            sampled_frame_count=len(frames),
            frame_hashes=frames,
        )

    def _sample_frame_hashes(self, path: Path) -> tuple[list[FrameHash], float, float]:
        cap = cv2.VideoCapture(str(path))
        if not cap.isOpened():
            raise ValueError(f"Cannot open video: {path}")

        try:
            fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
            frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            if fps <= 1e-3:
                fps = 25.0
            duration = frame_count / fps if frame_count > 0 else 0.0

            interval = max(0.1, float(self.cfg.frame_sample_interval_sec))
            # Choose sample timestamps
            if duration <= 0:
                # Fallback: read up to max_frames sequentially every Nth frame
                timestamps = []
            else:
                timestamps = list(np.arange(0.0, duration, interval))
                if len(timestamps) < self.cfg.min_frames and duration > 0:
                    timestamps = list(
                        np.linspace(0.0, max(duration - 1e-3, 0.0), num=self.cfg.min_frames)
                    )
                if len(timestamps) > self.cfg.max_frames:
                    idx = np.linspace(0, len(timestamps) - 1, num=self.cfg.max_frames).astype(int)
                    timestamps = [timestamps[i] for i in idx]

            results: list[FrameHash] = []
            if timestamps:
                for i, ts in enumerate(timestamps):
                    cap.set(cv2.CAP_PROP_POS_MSEC, float(ts) * 1000.0)
                    ok, frame = cap.read()
                    if not ok or frame is None:
                        continue
                    h = perceptual_hash_image(
                        frame,
                        algo=self.cfg.perceptual_algo,  # type: ignore[arg-type]
                        hash_size=self.cfg.hash_size,
                    )
                    results.append(
                        FrameHash(index=i, timestamp_sec=float(ts), phash_hex=hash_to_hex(h))
                    )
            else:
                # Sequential sampling when duration metadata missing
                step = max(1, int(fps * interval))
                idx = 0
                read_i = 0
                while len(results) < self.cfg.max_frames:
                    ok, frame = cap.read()
                    if not ok or frame is None:
                        break
                    if read_i % step == 0:
                        h = perceptual_hash_image(
                            frame,
                            algo=self.cfg.perceptual_algo,  # type: ignore[arg-type]
                            hash_size=self.cfg.hash_size,
                        )
                        ts = read_i / fps
                        results.append(
                            FrameHash(index=idx, timestamp_sec=ts, phash_hex=hash_to_hex(h))
                        )
                        idx += 1
                    read_i += 1

            if not results:
                raise ValueError(f"No frames could be sampled from video: {path}")

            if duration <= 0 and results:
                duration = results[-1].timestamp_sec

            return results, float(duration), float(fps)
        finally:
            cap.release()
