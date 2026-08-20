from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = ROOT / "config.yaml"


class AppCfg(BaseModel):
    name: str = "Video Hash Detector"
    host: str = "0.0.0.0"
    port: int = 8080
    debug: bool = True


class StorageCfg(BaseModel):
    database_url: str = "sqlite:///./data/video_hash.db"
    upload_dir: str = "./data/uploads"
    blacklist_media_dir: str = "./data/blacklist_media"


class HashingCfg(BaseModel):
    exact_algorithm: str = "sha256"
    frame_sample_interval_sec: float = 1.0
    min_frames: int = 8
    max_frames: int = 64
    perceptual_algo: str = "phash"
    hash_size: int = 16


class SimilarityCfg(BaseModel):
    frame_match_distance: float = 0.15
    match_threshold: float = 0.85
    review_threshold: float = 0.55
    top_k: int = 5


class KafkaCfg(BaseModel):
    bootstrap_servers: str = "localhost:9092"
    topic: str = "video.ingest"
    group_id: str = "video-hash-detector"


class IngestionCfg(BaseModel):
    mode: str = "upload"
    kafka: KafkaCfg = Field(default_factory=KafkaCfg)


class AppConfig(BaseModel):
    app: AppCfg = Field(default_factory=AppCfg)
    storage: StorageCfg = Field(default_factory=StorageCfg)
    hashing: HashingCfg = Field(default_factory=HashingCfg)
    similarity: SimilarityCfg = Field(default_factory=SimilarityCfg)
    ingestion: IngestionCfg = Field(default_factory=IngestionCfg)


class Settings(BaseSettings):
    """Env overrides for deploy (e.g. DATABASE_URL, HOST)."""

    model_config = SettingsConfigDict(env_prefix="VHD_", extra="ignore")

    config_path: str = str(DEFAULT_CONFIG)
    database_url: str | None = None
    host: str | None = None
    port: int | None = None


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


@lru_cache
def get_config() -> AppConfig:
    settings = Settings()
    raw = _load_yaml(Path(settings.config_path))
    cfg = AppConfig.model_validate(raw)
    if settings.database_url:
        cfg.storage.database_url = settings.database_url
    if settings.host:
        cfg.app.host = settings.host
    if settings.port:
        cfg.app.port = settings.port
    return cfg


def ensure_data_dirs(cfg: AppConfig | None = None) -> None:
    cfg = cfg or get_config()
    for rel in (cfg.storage.upload_dir, cfg.storage.blacklist_media_dir, "data"):
        Path(rel).mkdir(parents=True, exist_ok=True)
