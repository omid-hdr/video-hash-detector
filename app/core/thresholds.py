from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from app.core.config import SimilarityCfg, get_config


class Decision(str, Enum):
    MATCH = "MATCH"
    REVIEW = "REVIEW"
    IGNORE = "IGNORE"


@dataclass(frozen=True)
class ThresholdDecision:
    decision: Decision
    similarity: float
    match_threshold: float
    review_threshold: float
    reason: str


def decide(similarity: float, cfg: SimilarityCfg | None = None) -> ThresholdDecision:
    """Map a 0..1 similarity score to MATCH / REVIEW / IGNORE."""
    cfg = cfg or get_config().similarity
    s = max(0.0, min(1.0, float(similarity)))
    if s >= cfg.match_threshold:
        return ThresholdDecision(
            decision=Decision.MATCH,
            similarity=s,
            match_threshold=cfg.match_threshold,
            review_threshold=cfg.review_threshold,
            reason=f"similarity {s:.3f} >= match_threshold {cfg.match_threshold}",
        )
    if s >= cfg.review_threshold:
        return ThresholdDecision(
            decision=Decision.REVIEW,
            similarity=s,
            match_threshold=cfg.match_threshold,
            review_threshold=cfg.review_threshold,
            reason=f"similarity {s:.3f} in review band [{cfg.review_threshold}, {cfg.match_threshold})",
        )
    return ThresholdDecision(
        decision=Decision.IGNORE,
        similarity=s,
        match_threshold=cfg.match_threshold,
        review_threshold=cfg.review_threshold,
        reason=f"similarity {s:.3f} < review_threshold {cfg.review_threshold}",
    )
