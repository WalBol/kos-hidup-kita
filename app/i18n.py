"""Minimal i18n helpers (English default, Bahasa Melayu toggle)."""
from __future__ import annotations

from urllib.parse import urlparse

LANGS = ("en", "ms")
DEFAULT_LANG = "en"
COOKIE_NAME = "khk_lang"
COOKIE_MAX_AGE = 60 * 60 * 24 * 365

LABELS = {
    "en": "English",
    "ms": "Bahasa Melayu",
}
SHORT = {"en": "EN", "ms": "BM"}

NAV = {
    "en": [
        ("/", "Home"),
        ("/peta", "Map"),
        ("/kalkulator", "Calculator"),
        ("/unjuran", "Projection"),
        ("/opr", "OPR & Debt"),
        ("/harga", "Prices"),
        ("/tentang", "About"),
    ],
    "ms": [
        ("/", "Utama"),
        ("/peta", "Peta"),
        ("/kalkulator", "Kalkulator"),
        ("/unjuran", "Unjuran"),
        ("/opr", "OPR & Hutang"),
        ("/harga", "Harga Barangan"),
        ("/tentang", "Tentang"),
    ],
}

MONTHS = {
    "en": [
        "Jan", "Feb", "Mar", "Apr", "May", "Jun",
        "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
    ],
    "ms": [
        "Jan", "Feb", "Mac", "Apr", "Mei", "Jun",
        "Jul", "Ogos", "Sep", "Okt", "Nov", "Dis",
    ],
}

SOURCE = {
    "daerah": {"en": "district", "ms": "daerah"},
    "negeri": {"en": "state", "ms": "negeri"},
    "kebangsaan": {"en": "national", "ms": "kebangsaan"},
}

GROUPS = {
    "BARANGAN SEGAR": {"en": "Fresh goods", "ms": "Barangan segar"},
    "BARANGAN BERBUNGKUS": {"en": "Packaged goods", "ms": "Barangan berbungkus"},
    "BARANGAN KERING": {"en": "Dry goods", "ms": "Barangan kering"},
    "MINUMAN": {"en": "Drinks", "ms": "Minuman"},
    "SUSU DAN BARANGAN BAYI": {"en": "Milk & baby", "ms": "Susu dan barangan bayi"},
    "BARANGAN KEDAI SERBANEKA": {"en": "Groceries", "ms": "Barangan kedai serbaneka"},
    "MAKANAN SIAP MASAK": {"en": "Prepared food", "ms": "Makanan siap masak"},
    "PRODUK KEBERSIHAN": {"en": "Cleaning products", "ms": "Produk kebersihan"},
}


def normalise(code: str | None) -> str:
    return code if code in LANGS else DEFAULT_LANG


def get_lang(request) -> str:
    return normalise(request.cookies.get(COOKIE_NAME))


def safe_next(value: str | None, default: str = "/") -> str:
    """Only allow local paths as redirect targets."""
    if not value:
        return default
    parsed = urlparse(value)
    if parsed.scheme or parsed.netloc or not value.startswith("/") or value.startswith("//"):
        return default
    return value


def month_name(lang: str, month: int) -> str:
    return MONTHS[normalise(lang)][month - 1]


def month_label(value, lang: str = "en") -> str:
    if not value:
        return "-"
    text = str(value)[:7]
    try:
        year, month = text.split("-")
        return f"{month_name(lang, int(month))} {year}"
    except (ValueError, IndexError):
        return text


def date_label(value, lang: str = "en") -> str:
    if not value:
        return "-"
    text = str(value)[:10]
    try:
        year, month, day = text.split("-")
        return f"{int(day)} {month_name(lang, int(month))} {year}"
    except (ValueError, IndexError):
        return text


def source_label(value, lang: str = "en") -> str:
    return SOURCE.get(str(value), {}).get(normalise(lang), str(value))


def group_label(value, lang: str = "en") -> str:
    key = str(value).strip().upper()
    return GROUPS.get(key, {}).get(normalise(lang), str(value))


def t(lang: str, en: str, ms: str) -> str:
    return ms if normalise(lang) == "ms" else en
