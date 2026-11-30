"""Printable HTML report for a district (converted to PDF by pdf.py)."""
from __future__ import annotations

import html
import math
from datetime import datetime

from . import i18n

TEXT = {
    "en": {
        "title": "Living Cost Report",
        "brand": "Malaysia District Living Cost",
        "subtitle": "Basic basket report · open data",
        "generated": "Generated",
        "data": "Data",
        "basket_line": "20-item basic basket · 4-person household · monthly",
        "cost": "Basic basket cost",
        "coverage": "Coverage",
        "income": "Median income",
        "household": "Household",
        "burden": "Basket burden",
        "of_income": "of income",
        "poverty": "Absolute poverty",
        "district": "District",
        "breakdown": "Basket breakdown",
        "item": "Item",
        "qty": "Quantity",
        "price": "Price",
        "line_cost": "Cost",
        "vs": "vs KL",
        "source": "Source",
        "total": "Total",
        "trend": "month trend",
        "projection": "Five-year projection",
        "year": "Year",
        "base": "Base",
        "low": "Low (80%)",
        "high": "High (80%)",
        "change": "Change",
        "model": (
            "Model: log-linear trend over the last {points} months, blended with CPI food "
            "inflation (2/3). Monthly growth {growth:.2f}% ({cagr:.1f}% a year). "
            "Backtest error (12-month MAPE): {mape:.1f}%."
        ),
        "limited": "Limited local price coverage.",
        "limited_body": (
            "Only {pct:.0f}% of the basket has district-level prices; the rest uses state "
            "or national medians."
        ),
        "footer_left": "Sources: BNM · DOSM · PriceCatcher (KPDN). CC BY 4.0 data.",
        "footer_right": "Not an official government site",
        "not_provided": "not available",
    },
    "ms": {
        "title": "Laporan Kos Hidup Malaysia",
        "brand": "Malaysia District Living Cost",
        "subtitle": "Laporan kos bakul asas · data terbuka",
        "generated": "Dijana",
        "data": "Data",
        "basket_line": "Bakul asas 20 barangan · isi rumah 4 orang · sebulan",
        "cost": "Kos bakul asas",
        "coverage": "Liputan",
        "income": "Pendapatan median",
        "household": "Isi rumah",
        "burden": "Beban bakul",
        "of_income": "daripada pendapatan",
        "poverty": "Kemiskinan mutlak",
        "district": "Daerah",
        "breakdown": "Pecahan bakul",
        "item": "Barangan",
        "qty": "Kuantiti",
        "price": "Harga",
        "line_cost": "Kos",
        "vs": "vs KL",
        "source": "Sumber",
        "total": "Jumlah",
        "trend": "bulan",
        "projection": "Unjuran 5 tahun",
        "year": "Tahun",
        "base": "Asas",
        "low": "Rendah (80%)",
        "high": "Tinggi (80%)",
        "change": "Perubahan",
        "model": (
            "Model: trend log-linear {points} bulan terakhir, digabung dengan inflasi makanan "
            "CPI (2/3). Pertumbuhan bulanan {growth:.2f}% ({cagr:.1f}% setahun). "
            "Ralat ujian belakang (MAPE 12 bulan): {mape:.1f}%."
        ),
        "limited": "Liputan harga tempatan terhad.",
        "limited_body": (
            "Hanya {pct:.0f}% bakul mempunyai harga peringkat daerah; selebihnya menggunakan "
            "median negeri atau kebangsaan."
        ),
        "footer_left": "Sumber: BNM · DOSM · PriceCatcher (KPDN). Data CC BY 4.0.",
        "footer_right": "Bukan laman rasmi kerajaan",
        "not_provided": "tiada",
    },
}


def _month_label(ym: str, lang: str = "en") -> str:
    try:
        year, month = ym[:7].split("-")
        return f"{i18n.month_name(lang, int(month))} {year[2:]}"
    except (ValueError, IndexError):
        return ym


def _rm(value, decimals: int = 2) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "-"
    return f"{value:,.{decimals}f}"


def _num(value, decimals: int = 1) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "-"
    return f"{value:.{decimals}f}"


def _polyline(values, x_at, y_at):
    points = []
    for index, value in enumerate(values):
        if value is None:
            continue
        points.append(f"{x_at(index):.1f},{y_at(value):.1f}")
    return " ".join(points)


def svg_chart(
    actual: list[float | None],
    forecast: list[float | None],
    band_low: list[float | None] | None = None,
    band_high: list[float | None] | None = None,
    labels: list[str] | None = None,
    width: int = 760,
    height: int = 250,
    split_index: int | None = None,
    lang: str = "en",
) -> str:
    left, right, top, bottom = 54, 14, 16, 30
    plot_w = width - left - right
    plot_h = height - top - bottom
    count = max(len(actual), len(forecast))

    values = [v for v in actual if v is not None]
    values += [v for v in forecast if v is not None]
    values += [v for v in (band_low or []) if v is not None]
    values += [v for v in (band_high or []) if v is not None]
    if not values:
        return ""
    low, high = min(values), max(values)
    pad = (high - low) * 0.08 or 1
    low -= pad
    high += pad

    def x_at(index: int) -> float:
        return left + (index / max(1, count - 1)) * plot_w

    def y_at(value: float) -> float:
        return top + (1 - (value - low) / (high - low)) * plot_h

    parts = [f'<svg viewBox="0 0 {width} {height}" xmlns="http://www.w3.org/2000/svg" class="chart-svg">']

    for step in range(5):
        value = low + (high - low) * step / 4
        y = y_at(value)
        parts.append(
            f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" stroke="#E4E4E7" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{left - 6}" y="{y + 3.5:.1f}" text-anchor="end" font-size="9" fill="#6B6B74">RM {_rm(value, 0)}</text>'
        )

    if band_low and band_high:
        forward = [
            (i, lo, hi)
            for i, (lo, hi) in enumerate(zip(band_low, band_high))
            if lo is not None and hi is not None
        ]
        if forward:
            points = [f"{x_at(i):.1f},{y_at(hi):.1f}" for i, _, hi in forward]
            points += [f"{x_at(i):.1f},{y_at(lo):.1f}" for i, lo, _ in reversed(forward)]
            parts.append(f'<polygon points="{" ".join(points)}" fill="#DBEAFE" opacity="0.75"/>')

    if split_index is not None and 0 <= split_index < count:
        x = x_at(split_index)
        parts.append(
            f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{height - bottom}" '
            'stroke="#A1A1AA" stroke-width="1" stroke-dasharray="3 3"/>'
        )
        parts.append(
            f'<text x="{x + 4:.1f}" y="{top + 10}" font-size="8" fill="#6B6B74">'
            f'{"projection" if lang == "en" else "unjuran"}</text>'
        )

    actual_line = _polyline(actual, x_at, y_at)
    if actual_line:
        parts.append(
            f'<polyline points="{actual_line}" fill="none" stroke="#2563EB" stroke-width="2.2" '
            'stroke-linejoin="round" stroke-linecap="round"/>'
        )
    forecast_line = _polyline(forecast, x_at, y_at)
    if forecast_line:
        parts.append(
            f'<polyline points="{forecast_line}" fill="none" stroke="#CA8A04" stroke-width="2" '
            'stroke-dasharray="5 4" stroke-linejoin="round"/>'
        )

    if labels:
        jan = [i for i, label in enumerate(labels) if str(label)[5:7] == "01"]
        indexes = jan if len(jan) >= 2 else list(range(0, count, max(1, count // 8)))
        for index in indexes:
            if index >= count:
                continue
            parts.append(
                f'<text x="{x_at(index):.1f}" y="{height - 8}" text-anchor="middle" font-size="8.5" fill="#6B6B74">'
                f"{_month_label(labels[index], lang)}</text>"
            )

    parts.append("</svg>")
    return "".join(parts)


STYLE = """
@page { size: A4; margin: 13mm 12mm 14mm; }
* { box-sizing: border-box; }
body { font-family: Inter, "Segoe UI", Arial, sans-serif; color: #18181B; font-size: 10.5px; line-height: 1.5; margin: 0; }
h1, h2, h3 { font-family: Poppins, "Segoe UI", Arial, sans-serif; margin: 0; color: #18181B; }
h1 { font-size: 22px; line-height: 1.2; }
h2 { font-size: 14px; margin: 22px 0 8px; }
h3 { font-size: 11.5px; margin-bottom: 4px; }
.brand { display: flex; justify-content: space-between; align-items: center; border-bottom: 2px solid #2563EB; padding-bottom: 8px; }
.brand-left { display: flex; gap: 8px; align-items: center; }
.logo { width: 28px; height: 28px; border-radius: 7px; background: #2563EB; color: #fff; font-weight: 700; font-size: 12px; display: flex; align-items: center; justify-content: center; letter-spacing: .04em; }
.brand small { display: block; color: #6B6B74; font-size: 9px; }
.meta { text-align: right; color: #6B6B74; font-size: 9px; }
.grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin-top: 12px; }
.stat { border: 1px solid #E4E4E7; border-radius: 8px; padding: 8px 10px; }
.stat .k { font-size: 7.6px; text-transform: uppercase; letter-spacing: .08em; color: #6B6B74; font-weight: 600; }
.stat .v { font-family: Poppins, Arial, sans-serif; font-size: 15px; font-weight: 600; margin-top: 2px; }
.stat .s { color: #6B6B74; font-size: 8px; }
.table { width: 100%; border-collapse: collapse; font-size: 9px; }
.table th { background: #FAFAFA; text-align: left; font-size: 7.6px; text-transform: uppercase; letter-spacing: .06em; color: #6B6B74; padding: 5px 6px; border-bottom: 1px solid #E4E4E7; }
.table td { padding: 4px 6px; border-bottom: 1px solid #F4F4F5; }
.num { text-align: right; font-variant-numeric: tabular-nums; }
.chart-svg { width: 100%; height: auto; }
.note { background: #EFF6FF; border-left: 3px solid #2563EB; padding: 7px 10px; font-size: 9px; color: #3F3F46; margin-top: 10px; }
.warn { background: #FEFCE8; border-left-color: #CA8A04; }
.footer { margin-top: 18px; border-top: 1px solid #E4E4E7; padding-top: 6px; color: #6B6B74; font-size: 8px; display: flex; justify-content: space-between; }
"""


def district_report_html(
    profile: dict,
    lines: list[dict],
    trend: list[dict],
    proj: dict | None,
    lang: str = "en",
) -> str:
    lang = i18n.normalise(lang)
    t = TEXT[lang]
    month = str(profile["month"])
    generated = datetime.now().strftime("%d/%m/%Y %H:%M")
    district = html.escape(str(profile["district"]))
    state = html.escape(str(profile["state"]))

    rows = []
    for line in lines:
        diff = line.get("diff")
        if isinstance(diff, (int, float)) and not (
            isinstance(diff, float) and math.isnan(diff)
        ):
            diff_text = f"{diff:+.1f}%"
        else:
            diff_text = "-"
        label = (line.get("label_en") or line["label"]) if lang == "en" else line["label"]
        source = i18n.source_label(line.get("source"), lang)
        rows.append(
            f"<tr><td>{html.escape(label)}</td>"
            f"<td class='num'>{line['qty']} × {html.escape(line['unit'])}</td>"
            f"<td class='num'>RM {_rm(line['price'])}</td>"
            f"<td class='num'>RM {_rm(line['cost'])}</td>"
            f"<td class='num'>{diff_text}</td>"
            f"<td>{html.escape(source)}</td></tr>"
        )

    trend_svg = ""
    if trend:
        series = [row["cost"] for row in trend]
        trend_svg = svg_chart(
            [float(v) for v in series],
            [None] * len(series),
            labels=[row["month"] for row in trend],
            height=190,
            lang=lang,
        )

    projection_svg = ""
    projection_table = ""
    projection_note = ""
    if proj:
        months = proj["months"] + proj["forecast_months"]
        actual = proj["actual"] + [None] * len(proj["forecast_months"])
        forecast = [None] * (len(proj["actual"]) - 1) + [proj["actual"][-1]] + proj["base"]
        low = [None] * (len(proj["actual"]) - 1) + [proj["actual"][-1]] + proj["low"]
        high = [None] * (len(proj["actual"]) - 1) + [proj["actual"][-1]] + proj["high"]
        projection_svg = svg_chart(
            actual,
            forecast,
            low,
            high,
            labels=months,
            height=230,
            split_index=len(proj["actual"]) - 1,
            lang=lang,
        )
        rows_p = []
        for row in proj["table"]:
            rows_p.append(
                f"<tr><td>{row['year']}</td><td class='num'>RM {_rm(row['base'])}</td>"
                f"<td class='num'>RM {_rm(row['low'])}</td><td class='num'>RM {_rm(row['high'])}</td>"
                f"<td class='num'>{row['change'] * 100:+.1f}%</td></tr>"
            )
        projection_table = (
            f"<table class='table'><thead><tr><th>{t['year']}</th><th class='num'>{t['base']}</th>"
            f"<th class='num'>{t['low']}</th><th class='num'>{t['high']}</th>"
            f"<th class='num'>{t['change']}</th></tr></thead><tbody>"
            + "".join(rows_p)
            + "</tbody></table>"
        )
        projection_note = t["model"].format(
            points=proj["points"],
            growth=proj["monthly_growth"] * 100,
            cagr=proj["cagr"] * 100,
            mape=proj["mape"] * 100,
        )

    coverage_note = ""
    if profile["coverage"] < 0.5:
        coverage_note = (
            f"<div class='note warn'><strong>{t['limited']}</strong> "
            + t["limited_body"].format(pct=profile["coverage"] * 100)
            + "</div>"
        )

    share = profile.get("share_income")
    share_text = f"{_num((share or 0) * 100, 1)}%" if share is not None else "-"

    return f"""<!doctype html>
<html lang="{lang}"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Poppins:wght@600&display=swap" rel="stylesheet">
<title>{t['title']} — {district}, {state}</title>
<style>{STYLE}</style></head>
<body>
  <div class="brand">
    <div class="brand-left">
      <div class="logo">M</div>
      <div><strong>{t['brand']}</strong><small>{t['subtitle']}</small></div>
    </div>
    <div class="meta">{t['generated']} {generated}<br>{t['data']} {i18n.month_label(month, lang)}</div>
  </div>

  <h1 style="margin-top:14px">{district}, {state}</h1>
  <div style="color:#6B6B74;font-size:10px">{t['basket_line']}</div>

  <div class="grid">
    <div class="stat"><div class="k">{t['cost']}</div><div class="v">RM {_rm(profile['cost'])}</div><div class="s">{t['coverage']} {profile['coverage'] * 100:.0f}%</div></div>
    <div class="stat"><div class="k">{t['income']}</div><div class="v">RM {_rm(profile['income_median'], 0)}</div><div class="s">{t['household']}</div></div>
    <div class="stat"><div class="k">{t['burden']}</div><div class="v">{share_text}</div><div class="s">{t['of_income']}</div></div>
    <div class="stat"><div class="k">{t['poverty']}</div><div class="v">{_num(profile['poverty_absolute'], 1)}%</div><div class="s">{t['district']}</div></div>
  </div>

  {coverage_note}

  <h2>{t['breakdown']}</h2>
  <table class="table">
    <thead><tr><th>{t['item']}</th><th class="num">{t['qty']}</th><th class="num">{t['price']}</th><th class="num">{t['line_cost']}</th><th class="num">{t['vs']}</th><th>{t['source']}</th></tr></thead>
    <tbody>{''.join(rows)}<tr><td colspan="3"><strong>{t['total']}</strong></td><td class="num"><strong>RM {_rm(profile['cost'])}</strong></td><td colspan="2"></td></tr></tbody>
  </table>

  <h2>{len(trend)} {t['trend']}</h2>
  {trend_svg}

  <div style="break-before: page"></div>
  <h2 style="margin-top:0">{t['projection']}</h2>
  {projection_svg}
  {projection_table}
  <div class="note">{projection_note}</div>

  <div class="footer">
    <span>{t['footer_left']}</span>
    <span>{t['footer_right']}</span>
  </div>
</body></html>"""
