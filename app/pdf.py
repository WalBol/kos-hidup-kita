"""Generate a printable HTML report and convert it to PDF with headless Chrome."""
from __future__ import annotations

import os
import subprocess
import threading
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXPORTS = ROOT / "data" / "exports"

_LOCK = threading.Lock()

CHROME_CANDIDATES = [
    os.environ.get("CHROME_PATH", ""),
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
    "/usr/lib/chromium/chromium",
    "/usr/bin/google-chrome",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]


def find_chrome() -> str | None:
    for candidate in CHROME_CANDIDATES:
        if candidate and Path(candidate).exists():
            return candidate
    return None


def html_to_pdf(html: str, target: Path, *, timeout: int = 90) -> Path:
    chrome = find_chrome()
    if not chrome:
        raise RuntimeError(
            "Chrome/Edge tidak ditemui. Tetapkan CHROME_PATH atau gunakan cetakan pelayar."
        )
    target = target.resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(f".{uuid.uuid4().hex[:8]}.html")
    tmp.write_text(html, encoding="utf-8")
    try:
        # One Chrome process at a time keeps memory bounded on small hosts.
        with _LOCK:
            subprocess.run(
                [
                    chrome,
                    "--headless=new",
                    "--disable-gpu",
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--no-pdf-header-footer",
                    "--run-all-compositor-stages-before-draw",
                    "--virtual-time-budget=3000",
                    f"--print-to-pdf={target}",
                    tmp.as_uri(),
                ],
                check=True,
                timeout=timeout,
                capture_output=True,
            )
    finally:
        tmp.unlink(missing_ok=True)
    return target


def cached_pdf(name: str, builder, *, max_age_hours: int = 24) -> Path:
    """Return a cached PDF, rebuilding when stale."""
    target = EXPORTS / name
    if target.exists():
        age = time.time() - target.stat().st_mtime
        if age < max_age_hours * 3600:
            return target
    html = builder()
    return html_to_pdf(html, target)
