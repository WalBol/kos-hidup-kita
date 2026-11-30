"""Browser-free PDF fallback (fpdf2) for hosts without Chromium.

The Chrome-rendered report in report.py remains the primary output. This module
produces a simpler two-page A4 report with the same numbers and simple charts.
"""
from __future__ import annotations

from datetime import datetime

from fpdf import FPDF

from . import i18n

TEXT = {
    "en": {
        "title": "Living Cost Report",
        "brand": "Malaysia District Living Cost",
        "subtitle": "Basic basket report",
        "cost": "Basic basket cost",
        "income": "Median income",
        "burden": "Basket burden",
        "poverty": "Absolute poverty",
        "breakdown": "Basket breakdown",
        "item": "Item",
        "qty": "Qty",
        "price": "Price",
        "total": "Total",
        "trend": "Basket trend",
        "projection": "Five-year projection",
        "year": "Year",
        "base": "Base",
        "low": "Low 80%",
        "high": "High 80%",
        "change": "Change",
        "note": "Model: log-linear trend blended with CPI food inflation. Estimates only.",
        "footer": "Sources: BNM, DOSM, PriceCatcher (KPDN). Not an official government site.",
    },
    "ms": {
        "title": "Laporan Kos Hidup Malaysia",
        "brand": "Malaysia District Living Cost",
        "subtitle": "Laporan kos bakul asas",
        "cost": "Kos bakul asas",
        "income": "Pendapatan median",
        "burden": "Beban bakul",
        "poverty": "Kemiskinan mutlak",
        "breakdown": "Pecahan bakul",
        "item": "Barangan",
        "qty": "Kuantiti",
        "price": "Harga",
        "total": "Jumlah",
        "trend": "Trend bakul",
        "projection": "Unjuran lima tahun",
        "year": "Tahun",
        "base": "Asas",
        "low": "Rendah 80%",
        "high": "Tinggi 80%",
        "change": "Perubahan",
        "note": "Model: trend log-linear digabung dengan inflasi makanan CPI. Anggaran sahaja.",
        "footer": "Sumber: BNM, DOSM, PriceCatcher (KPDN). Bukan laman rasmi kerajaan.",
    },
}


def _safe(text) -> str:
    return str(text).encode("latin-1", "replace").decode("latin-1")


def _rm(value, decimals: int = 2) -> str:
    if value is None:
        return "-"
    try:
        return f"{float(value):,.{decimals}f}"
    except (TypeError, ValueError):
        return "-"


def _sparkline(pdf: FPDF, values: list[float], x: float, y: float, w: float, h: float,
               color=(37, 99, 235), band: tuple[list[float], list[float]] | None = None) -> None:
    values = [float(v) for v in values if v is not None]
    if len(values) < 2:
        return
    lows, highs = band if band else ([], [])
    all_values = values + [v for v in lows if v is not None] + [v for v in highs if v is not None]
    lo, hi = min(all_values), max(all_values)
    if hi == lo:
        hi = lo + 1

    def point(index: int, value: float) -> tuple[float, float]:
        return (
            x + index / (len(values) - 1) * w,
            y + h - (float(value) - lo) / (hi - lo) * h,
        )

    if lows and highs and len(lows) == len(values):
        pdf.set_draw_color(219, 234, 254)
        pdf.set_line_width(0.2)
        for i in range(len(values) - 1):
            pdf.line(*point(i, lows[i]), *point(i + 1, lows[i + 1]))
            pdf.line(*point(i, highs[i]), *point(i + 1, highs[i + 1]))

    pdf.set_draw_color(*color)
    pdf.set_line_width(0.6)
    for i in range(len(values) - 1):
        pdf.line(*point(i, values[i]), *point(i + 1, values[i + 1]))


def district_pdf_bytes(profile: dict, lines: list[dict], trend: list[dict], proj: dict | None,
                       lang: str = "en") -> bytes:
    lang = i18n.normalise(lang)
    t = TEXT[lang]
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.set_title(_safe(f"{t['title']} - {profile['district']}"))
    pdf.set_author("Malaysia District Living Cost")
    pdf.add_page()

    width = pdf.w - pdf.l_margin - pdf.r_margin

    # Header band
    pdf.set_fill_color(37, 99, 235)
    pdf.rect(0, 0, pdf.w, 26, style="F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 15)
    pdf.set_xy(12, 7)
    pdf.cell(0, 8, _safe(t['brand']), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    pdf.set_x(12)
    pdf.cell(0, 6, _safe(f"{t['subtitle']} | {datetime.now():%d/%m/%Y}"))

    pdf.set_text_color(24, 24, 27)
    pdf.set_xy(pdf.l_margin, 34)
    pdf.set_font("Helvetica", "B", 20)
    pdf.cell(0, 10, _safe(f"{profile['district']}, {profile['state']}"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(107, 107, 116)
    pdf.cell(0, 5, _safe(i18n.month_label(profile["month"], lang)), new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(24, 24, 27)

    # Summary boxes
    pdf.ln(6)
    box_w = width / 4 - 2
    y = pdf.get_y()
    items = [
        (t["cost"], f"RM {_rm(profile['cost'])}"),
        (t["income"], f"RM {_rm(profile['income_median'], 0)}"),
        (t["burden"], f"{(profile.get('share_income') or 0) * 100:.1f}%"),
        (t["poverty"], f"{(profile.get('poverty_absolute') or 0):.1f}%"),
    ]
    for index, (label, value) in enumerate(items):
        x = pdf.l_margin + index * (box_w + 2.7)
        pdf.set_draw_color(228, 228, 231)
        pdf.rect(x, y, box_w, 18)
        pdf.set_xy(x + 3, y + 3)
        pdf.set_font("Helvetica", "", 6.5)
        pdf.set_text_color(107, 107, 116)
        pdf.cell(box_w - 6, 4, _safe(label.upper()))
        pdf.set_xy(x + 3, y + 8)
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(24, 24, 27)
        pdf.cell(box_w - 6, 6, _safe(value))
    pdf.set_y(y + 25)

    # Basket table
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 8, _safe(t["breakdown"]), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "B", 7)
    pdf.set_fill_color(250, 250, 250)
    headers = [(t["item"], 100), (t["qty"], 35), (t["price"], 27), (t["total"], 28)]
    for label, w in headers:
        pdf.cell(w, 7, _safe(label), border="B", fill=True)
    pdf.ln()
    pdf.set_font("Helvetica", "", 7)
    for line in lines:
        label = (line.get("label_en") or line["label"]) if lang == "en" else line["label"]
        pdf.cell(100, 5.4, _safe(label[:58]))
        pdf.cell(35, 5.4, _safe(f"{line['qty']} x {line['unit']}"[:24]))
        pdf.cell(27, 5.4, _safe(f"RM {_rm(line['price'])}"), align="R")
        pdf.cell(28, 5.4, _safe(f"RM {_rm(line['cost'])}"), align="R")
        pdf.ln()
    pdf.set_font("Helvetica", "B", 8)
    pdf.cell(135, 6, _safe(t["total"]))
    pdf.cell(27, 6, f"RM {_rm(profile['cost'])}", align="R")
    pdf.cell(28, 6, "")
    pdf.ln(10)

    # Trend chart
    if trend:
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 8, _safe(t["trend"]), new_x="LMARGIN", new_y="NEXT")
        _sparkline(pdf, [row["cost"] for row in trend], pdf.l_margin, pdf.get_y() + 2, width, 32)
        pdf.ln(38)

    # Projection
    if proj:
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 14)
        pdf.cell(0, 9, _safe(t["projection"]), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 8)
        pdf.set_text_color(107, 107, 116)
        pdf.cell(0, 5, _safe(f"{proj['months'][-1]} -> {proj['forecast_months'][-1]}"))
        pdf.set_text_color(24, 24, 27)
        pdf.ln(6)

        values = [proj["actual"][-1]] + proj["base"]
        lows = [proj["actual"][-1]] + proj["low"]
        highs = [proj["actual"][-1]] + proj["high"]
        _sparkline(
            pdf,
            values,
            pdf.l_margin,
            pdf.get_y() + 2,
            width,
            36,
            color=(202, 138, 4),
            band=(lows, highs),
        )
        pdf.ln(44)

        pdf.set_font("Helvetica", "B", 7)
        pdf.set_fill_color(250, 250, 250)
        for label, w in [
            (t["year"], 30), (t["base"], 40), (t["low"], 40), (t["high"], 40), (t["change"], 30)
        ]:
            pdf.cell(w, 7, _safe(label), border="B", fill=True, align="R" if label != t["year"] else "L")
        pdf.ln()
        pdf.set_font("Helvetica", "", 8)
        for row in proj["table"]:
            pdf.cell(30, 6, str(row["year"]))
            pdf.cell(40, 6, f"RM {_rm(row['base'])}", align="R")
            pdf.cell(40, 6, f"RM {_rm(row['low'])}", align="R")
            pdf.cell(40, 6, f"RM {_rm(row['high'])}", align="R")
            pdf.cell(30, 6, f"{row['change'] * 100:+.1f}%", align="R")
            pdf.ln()

        pdf.set_font("Helvetica", "", 8)
        pdf.set_text_color(107, 107, 116)
        pdf.ln(3)
        pdf.multi_cell(0, 4, _safe(t["note"]))

    pdf.set_y(-16)
    pdf.set_font("Helvetica", "", 7)
    pdf.set_text_color(107, 107, 116)
    pdf.cell(0, 4, _safe(t["footer"]), align="C")

    return bytes(pdf.output())
