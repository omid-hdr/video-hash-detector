from __future__ import annotations

from dataclasses import dataclass

from app.core.config import SimilarityCfg, get_config
from app.hashing.perceptual import hex_to_hash, normalized_hamming
from app.hashing.video_hasher import VideoSignature


@dataclass
class SimilarityResult:
    exact_match: bool
    similarity: float
    matched_frames: int
    compared_frames: int
    mean_frame_distance: float
    detail: str


def compare_signatures(
    probe: VideoSignature,
    candidate: VideoSignature,
    cfg: SimilarityCfg | None = None,
) -> SimilarityResult:
    """Compare two video signatures.

    Strategy:
    1) Exact SHA-256 equality => similarity 1.0
    2) Otherwise: for each probe frame, find best Hamming match among candidate frames
       within a local temporal window; average match ratio + distance into a score.
    """
    cfg = cfg or get_config().similarity

    if probe.exact_sha256 and probe.exact_sha256 == candidate.exact_sha256:
        return SimilarityResult(
            exact_match=True,
            similarity=1.0,
            matched_frames=len(probe.frame_hashes),
            compared_frames=len(probe.frame_hashes),
            mean_frame_distance=0.0,
            detail="exact sha256 match",
        )

    if not probe.frame_hashes or not candidate.frame_hashes:
        return SimilarityResult(
            exact_match=False,
            similarity=0.0,
            matched_frames=0,
            compared_frames=0,
            mean_frame_distance=1.0,
            detail="missing frame hashes",
        )

    cand_hashes = [hex_to_hash(f.phash_hex) for f in candidate.frame_hashes]
    cand_ts = [f.timestamp_sec for f in candidate.frame_hashes]

    # Allow temporal drift: search nearby frames first, then global fallback
    window_sec = 3.0
    matched = 0
    distances: list[float] = []

    for pf in probe.frame_hashes:
        ph = hex_to_hash(pf.phash_hex)
        # Candidate indices near timestamp
        local_idx = [
            i
            for i, ts in enumerate(cand_ts)
            if abs(ts - pf.timestamp_sec) <= window_sec
        ]
        search_idx = local_idx if local_idx else list(range(len(cand_hashes)))
        best = min(normalized_hamming(ph, cand_hashes[i]) for i in search_idx)
        distances.append(best)
        if best <= cfg.frame_match_distance:
            matched += 1

    compared = len(distances)
    match_ratio = matched / compared if compared else 0.0
    mean_dist = sum(distances) / compared if compared else 1.0
    # Similarity blends frame-match ratio with inverse mean distance
    similarity = 0.7 * match_ratio + 0.3 * (1.0 - mean_dist)
    similarity = max(0.0, min(1.0, similarity))

    return SimilarityResult(
        exact_match=False,
        similarity=similarity,
        matched_frames=matched,
        compared_frames=compared,
        mean_frame_distance=mean_dist,
        detail=f"frame match_ratio={match_ratio:.3f}, mean_distance={mean_dist:.3f}",
    )
