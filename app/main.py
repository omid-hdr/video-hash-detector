from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.core.config import ensure_data_dirs, get_config
from app.storage.database import init_db

ensure_data_dirs()
init_db()
cfg = get_config()

app = FastAPI(title=cfg.app.name, version="0.1.0")
app.include_router(router)

static_dir = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


def run() -> None:
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=cfg.app.host,
        port=cfg.app.port,
        reload=cfg.app.debug,
    )


if __name__ == "__main__":
    run()
