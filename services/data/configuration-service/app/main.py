"""Configuration data service exposing versioned agent settings."""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException

CONFIG_ROOT = Path(os.getenv("CONFIG_ROOT", "config"))
DEFAULT_FILE = os.getenv("DEFAULT_CONFIG", "agents.json")

app = FastAPI(title="IA-Factory Configuration Service", version="v1")


def _read_config(file_name: str) -> str:
    path = CONFIG_ROOT / file_name
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Configuration file '{file_name}' not found")
    return path.read_text()


@app.get("/healthz")
async def healthcheck() -> dict[str, str]:
    """Simple readiness probe."""

    return {"status": "ok", "config_root": str(CONFIG_ROOT)}


@app.get("/v1/files")
async def list_files() -> dict[str, list[str]]:
    """List configuration files available for download."""

    files = [p.name for p in CONFIG_ROOT.glob("*.json")]
    return {"files": files}


@app.get("/v1/files/{file_name}")
async def get_file(file_name: str) -> dict[str, str]:
    """Return the contents of a configuration file."""

    return {"name": file_name, "content": _read_config(file_name)}


@app.get("/v1/default")
async def get_default() -> dict[str, str]:
    """Return the default configuration file contents."""

    return {"name": DEFAULT_FILE, "content": _read_config(DEFAULT_FILE)}
