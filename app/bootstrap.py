"""Ensure the SQLite database exists at runtime (Streamlit Cloud has no build step)."""
from __future__ import annotations

import gzip
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "kos_hidup.db"
GZ = ROOT / "data" / "kos_hidup.db.gz"


def ensure_db() -> Path:
    if DB.exists() and DB.stat().st_size > 1_000_000:
        return DB
    if not GZ.exists():
        raise RuntimeError(
            "data/kos_hidup.db is missing and data/kos_hidup.db.gz was not found. "
            "Run 'python -m etl.build' locally and commit the compressed database."
        )
    DB.parent.mkdir(parents=True, exist_ok=True)
    tmp = DB.with_suffix(".tmp")
    with gzip.open(GZ, "rb") as src, tmp.open("wb") as dst:
        shutil.copyfileobj(src, dst)
    tmp.replace(DB)
    return DB
