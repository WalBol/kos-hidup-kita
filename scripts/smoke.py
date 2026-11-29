"""Smoke test: hit every page, API route and PDF export.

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
KL = urllib.parse.quote("W.P. Kuala Lumpur")

PAGES = [
    "/",
    "/peta",
    "/peta?a=Selangor%7CPetaling&b=Kelantan%7CKota%20Bharu",
    "/kalkulator",
    "/kalkulator?area=Sabah%7CKota%20Kinabalu&size=5&fuel=120&housing=1200",
    "/unjuran",
    "/unjuran?area=Sabah%7CKota%20Kinabalu",
    "/opr",
    "/harga",
    "/harga?code=1",
    "/tentang",
    "/kawasan/Selangor/Petaling",
    f"/kawasan/{KL}/{KL}",
    "/kawasan/Sarawak/Pantu",
]

APIS = ["/health", "/api/summary", "/api/districts", "/api/opr", "/api/trends", "/api/item/1"]

PDFS = ["/kawasan/Selangor/Petaling/pdf", "/unjuran/pdf?area=Sabah%7CKota%20Kinabalu"]


def fetch(path: str) -> tuple[int, bytes, str]:
    with urllib.request.urlopen(BASE + path, timeout=120) as r:
        return r.status, r.read(), r.headers.get("content-type", "")


def check(path: str) -> tuple[bool, str]:
    try:
        status, body, ctype = fetch(path)
        if status != 200:
            return False, f"{status} ({len(body)} bytes)"
        if path.startswith("/api/") or path == "/health":
            json.loads(body)
        if "application/pdf" in ctype:
            if not body.startswith(b"%PDF"):
                return False, "bukan PDF yang sah"
            return True, f"200 PDF ({len(body) / 1024:.0f} KB)"
        return True, f"200 ({len(body)} bytes)"
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)


def main() -> int:
    failures = 0
    targets = PAGES + APIS + PDFS
    for path in targets:
        ok, note = check(path)
        print(f"{'PASS' if ok else 'FAIL'}  {path:62s} {note}")
        failures += 0 if ok else 1
    print(f"\n{len(targets) - failures}/{len(targets)} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
