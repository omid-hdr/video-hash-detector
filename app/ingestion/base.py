from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO


@dataclass
class IngestedVideo:
    """Normalized ingest payload — same shape for upload today and Kafka later."""

    source: str  # upload | kafka | filesystem
    filename: str
    local_path: Path
    content_type: str | None = None
    headers: dict | None = None


class VideoIngestor(ABC):
    """Pluggable ingestion port (hexagonal). Swap Upload <-> Kafka without changing detection core."""

    @abstractmethod
    def save(self, filename: str, stream: BinaryIO, dest_dir: Path) -> IngestedVideo:
        raise NotImplementedError


class UploadIngestor(VideoIngestor):
    def save(self, filename: str, stream: BinaryIO, dest_dir: Path) -> IngestedVideo:
        dest_dir.mkdir(parents=True, exist_ok=True)
        safe = Path(filename).name
        target = dest_dir / safe
        # Avoid overwrite collisions
        if target.exists():
            stem, suffix = target.stem, target.suffix
            i = 1
            while True:
                candidate = dest_dir / f"{stem}_{i}{suffix}"
                if not candidate.exists():
                    target = candidate
                    break
                i += 1
        with target.open("wb") as out:
            while True:
                chunk = stream.read(1024 * 1024)
                if not chunk:
                    break
                out.write(chunk)
        return IngestedVideo(source="upload", filename=safe, local_path=target)


class KafkaIngestorStub(VideoIngestor):
    """Future adapter: consume video path/URL/bytes from Kafka and materialize to disk.

    Wire with confluent-kafka / aiokafka when ready. Detection services should only
    depend on VideoIngestor + IngestedVideo, not on HTTP.
    """

    def save(self, filename: str, stream: BinaryIO, dest_dir: Path) -> IngestedVideo:
        raise NotImplementedError(
            "Kafka ingestion is stubbed. Configure ingestion.mode=kafka and implement "
            "consumer loop that downloads/materializes messages into IngestedVideo."
        )

    def describe(self) -> dict:
        from app.core.config import get_config

        k = get_config().ingestion.kafka
        return {
            "status": "stub",
            "bootstrap_servers": k.bootstrap_servers,
            "topic": k.topic,
            "group_id": k.group_id,
            "message": "Ready for future wiring; HTTP upload remains the active path.",
        }
