"""Smoke test: hit every page and API route, fail loudly on non-200.

Usage:
    python scripts/smoke.py                # against http://127.0.0.1:8000
    python scripts/smoke.py http://host    # custom base URL
"""
from __future__ import annotations

import json
import sys
import urllib.parse
import urllib.request

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://127.0.0.1:8000"

PAGES = [
    "/",
    "/peta",
    "/kalkulator",
    "/opr",
    "/harga",
    "/harga?code=1",
    "/tentang",
    "/kawasan/Selangor/Petaling",
    "/kawasan/" + urllib.parse.quote("W.P. Kuala Lumpur") + "/" + urllib.parse.quote("W.P. Kuala Lumpur"),
    "/kawasan/Sarawak/Pantu",
]

APIS = ["/health", "/api/summary", "/api/districts", "/api/opr", "/api/trends", "/api/item/1"]


def check(path: str) -> tuple[bool, str]:
    url = BASE + path
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            body = r.read()
            if r.status != 200:
                return False, f"{r.status} ({len(body)} bytes)"
            if path.startswith("/api/") or path == "/health":
                json.loads(body)
            return True, f"200 ({len(body)} bytes)"
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)


def main() -> int:
    failures = 0
    for path in PAGES + APIS:
        ok, note = check(path)
        print(f"{'PASS' if ok else 'FAIL'}  {path:60s} {note}")
        failures += 0 if ok else 1
    print(f"\n{len(PAGES) + len(APIS) - failures}/{len(PAGES) + len(APIS)} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
