from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

from app.core.thresholds import Decision, decide
from app.hashing.exact import sha256_file
from app.hashing.video_hasher import VideoHasher
from app.similarity.matcher import compare_signatures


def _write_solid_video(path: Path, color: tuple[int, int, int], n_frames: int = 30, fps: int = 10) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    w, h = 160, 120
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(path), fourcc, fps, (w, h))
    assert writer.isOpened(), "VideoWriter failed — codec issue"
    for i in range(n_frames):
        frame = np.zeros((h, w, 3), dtype=np.uint8)
        frame[:] = color
        x = (i * 3) % (w - 20)
        cv2.rectangle(frame, (x, 40), (x + 20, 60), (255, 255, 255), -1)
        writer.write(frame)
    writer.release()


@pytest.fixture()
def sample_videos(tmp_path: Path):
    a = tmp_path / "a.mp4"
    b_similar = tmp_path / "b_similar.mp4"
    c_different = tmp_path / "c_different.mp4"
    _write_solid_video(a, (20, 40, 200))
    _write_solid_video(b_similar, (22, 42, 198))
    _write_solid_video(c_different, (200, 20, 20), n_frames=30)
    return a, b_similar, c_different


def test_sha256_stable(sample_videos):
    a, _, _ = sample_videos
    assert sha256_file(a) == sha256_file(a)
    assert len(sha256_file(a)) == 64


def test_exact_copy_similarity(sample_videos, tmp_path: Path):
    a, _, _ = sample_videos
    copy = tmp_path / "copy.mp4"
    copy.write_bytes(a.read_bytes())
    hasher = VideoHasher()
    sa = hasher.hash_file(a)
    sc = hasher.hash_file(copy)
    sim = compare_signatures(sa, sc)
    assert sim.exact_match is True
    assert sim.similarity == 1.0


def test_similar_vs_different(sample_videos):
    a, b, c = sample_videos
    hasher = VideoHasher()
    sa, sb, sc = hasher.hash_file(a), hasher.hash_file(b), hasher.hash_file(c)
    sim_ab = compare_signatures(sa, sb)
    sim_ac = compare_signatures(sa, sc)
    assert sim_ab.similarity > sim_ac.similarity


def test_thresholds():
    assert decide(0.95).decision == Decision.MATCH
    assert decide(0.70).decision == Decision.REVIEW
    assert decide(0.10).decision == Decision.IGNORE


def test_blacklist_and_detect_flow(sample_videos, tmp_path: Path, monkeypatch):
    db = tmp_path / "t.db"
    up = tmp_path / "up"
    bl = tmp_path / "bl"
    up.mkdir()
    bl.mkdir()

    import app.core.config as config_mod
    import app.storage.database as dbmod

    config_mod.get_config.cache_clear()
    base = config_mod.AppConfig()
    base.storage.database_url = f"sqlite:///{db.as_posix()}"
    base.storage.upload_dir = str(up)
    base.storage.blacklist_media_dir = str(bl)
    monkeypatch.setattr(config_mod, "get_config", lambda: base)
    monkeypatch.setattr(dbmod, "get_config", lambda: base)

    dbmod._engine = None
    dbmod._SessionLocal = None
    dbmod.init_db()

    from app.services.blacklist_service import BlacklistService
    from app.services.detect_service import DetectService

    a, _, c = sample_videos
    bls = BlacklistService()
    # Force service to use test cfg paths
    bls.cfg = base
    item = bls.add_from_path(a, label="bad-a")
    assert item["exact_sha256"]

    det = DetectService()
    det.cfg = base
    r1 = det.detect_path(a)
    assert r1["decision"] == "MATCH"
    assert r1["best_match"]["similarity_percent"] == 100.0

    r2 = det.detect_path(c)
    assert r2["best_match"]["similarity"] < r1["best_match"]["similarity"]
