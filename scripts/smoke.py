"""Smoke test: every page, API route and PDF export in both languages.

Usage:
    python scripts/smoke.py                # against http://127.0.0.1:8000
    python scripts/smoke.py http://host    # custom base URL
"""
from __future__ import annotations

import json
import sys
import time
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


def fetch(path: str, lang: str | None = None) -> tuple[int, bytes, str]:
    request = urllib.request.Request(BASE + path)
    if lang:
        request.add_header("Cookie", f"khk_lang={lang}")
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.status, response.read(), response.headers.get("content-type", "")


def check(path: str, lang: str | None = None) -> tuple[bool, str]:
    try:
        status, body, ctype = fetch(path, lang)
        if status != 200:
            return False, f"{status} ({len(body)} bytes)"
        if path.startswith("/api/") or path == "/health":
            json.loads(body)
        if "application/pdf" in ctype:
            if not body.startswith(b"%PDF"):
                return False, "not a valid PDF"
            return True, f"200 PDF ({len(body) / 1024:.0f} KB)"
        return True, f"200 ({len(body)} bytes)"
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)


def main() -> int:
    failures = 0
    targets = [(p, None) for p in PAGES + APIS + PDFS]
    targets += [(p, "ms") for p in ["/", "/peta", "/kawasan/Selangor/Petaling", "/unjuran", "/tentang"]]
    targets += [("/kawasan/Selangor/Petaling/pdf", "ms")]

    last_pdf = 0.0
    for path, lang in targets:
        if path.endswith("/pdf") or "/pdf?" in path:
            wait = 4 - (time.time() - last_pdf)
            if wait > 0:
                time.sleep(wait)
            last_pdf = time.time()
        ok, note = check(path, lang)
        label = f"{path}{'  [ms]' if lang else ''}"
        print(f"{'PASS' if ok else 'FAIL'}  {label:66s} {note}")
        failures += 0 if ok else 1

    # Language switch should redirect and set the cookie.
    try:
        import requests

        response = requests.get(
            BASE + "/lang/ms?next=/", allow_redirects=False, timeout=30
        )
        cookie = response.headers.get("set-cookie", "")
        ok = response.status_code in (302, 303, 307) and "khk_lang=ms" in cookie
        print(f"{'PASS' if ok else 'FAIL'}  {'/lang/ms?next=/':66s} status={response.status_code} cookie={bool(cookie)}")
        failures += 0 if ok else 1
    except Exception as exc:  # noqa: BLE001
        print(f"FAIL  {'/lang/ms?next=/':66s} {exc}")
        failures += 1

    print(f"\n{len(targets) + 1 - failures}/{len(targets) + 1} passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
