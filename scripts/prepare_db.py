"""Restore the SQLite database from the compressed copy shipped with the repo."""
from __future__ import annotations

import gzip
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "kos_hidup.db"
GZ = ROOT / "data" / "kos_hidup.db.gz"


def main() -> int:
    if DB.exists():
        print(f"database already exists: {DB}")
        return 0
    if not GZ.exists():
        print(f"missing {GZ}; run 'python -m etl.build' instead", file=sys.stderr)
        return 1
    DB.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(GZ, "rb") as src, DB.open("wb") as dst:
        shutil.copyfileobj(src, dst)
    print(f"restored {DB} ({DB.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
