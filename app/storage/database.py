from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import JSON, DateTime, Float, Integer, String, Text, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app.core.config import get_config


class Base(DeclarativeBase):
    pass


class BlacklistVideo(Base):
    __tablename__ = "blacklist_videos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    label: Mapped[str] = mapped_column(String(255), default="")
    original_filename: Mapped[str] = mapped_column(String(512))
    stored_path: Mapped[str] = mapped_column(String(1024))
    exact_sha256: Mapped[str] = mapped_column(String(64), index=True, unique=False)
    perceptual_algo: Mapped[str] = mapped_column(String(32))
    hash_size: Mapped[int] = mapped_column(Integer)
    duration_sec: Mapped[float] = mapped_column(Float, default=0.0)
    fps: Mapped[float] = mapped_column(Float, default=0.0)
    sampled_frame_count: Mapped[int] = mapped_column(Integer, default=0)
    # List[{"index":int,"timestamp_sec":float,"phash_hex":str}]
    frame_hashes: Mapped[dict[str, Any] | list[Any]] = mapped_column(JSON)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class DetectionEvent(Base):
    __tablename__ = "detection_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    probe_filename: Mapped[str] = mapped_column(String(512))
    probe_sha256: Mapped[str] = mapped_column(String(64), index=True)
    best_blacklist_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    best_similarity: Mapped[float] = mapped_column(Float, default=0.0)
    decision: Mapped[str] = mapped_column(String(32), index=True)
    result_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


_engine = None
_SessionLocal = None


def get_engine():
    global _engine, _SessionLocal
    if _engine is None:
        cfg = get_config()
        url = cfg.storage.database_url
        connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
        _engine = create_engine(url, future=True, connect_args=connect_args)
        _SessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False, future=True)
    return _engine


def init_db() -> None:
    engine = get_engine()
    Base.metadata.create_all(bind=engine)


def session_scope() -> Session:
    get_engine()
    assert _SessionLocal is not None
    return _SessionLocal()


def list_blacklist(session: Session) -> list[BlacklistVideo]:
    return list(session.scalars(select(BlacklistVideo).order_by(BlacklistVideo.id.desc())))


def get_blacklist(session: Session, item_id: int) -> BlacklistVideo | None:
    return session.get(BlacklistVideo, item_id)


def find_by_sha256(session: Session, sha: str) -> list[BlacklistVideo]:
    return list(session.scalars(select(BlacklistVideo).where(BlacklistVideo.exact_sha256 == sha)))
