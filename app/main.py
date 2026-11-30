"""Malaysia District Living Cost - FastAPI application."""
from __future__ import annotations

import json
import math
import os
import threading
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import i18n, pdf, queries, report

ROOT = Path(__file__).resolve().parent
app = FastAPI(title="Malaysia District Living Cost")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
templates = Jinja2Templates(directory=ROOT / "templates")

_pdf_guard_lock = threading.Lock()
_pdf_last_request: dict[str, float] = {}


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


def _pdf_guard(request: Request) -> None:
    """Light per-IP throttle so a public deployment cannot spawn Chrome in a loop."""
    cooldown = float(os.environ.get("PDF_COOLDOWN_SECONDS", "3"))
    if cooldown <= 0:
        return
    ip = request.client.host if request.client else "unknown"
    now = time.time()
    with _pdf_guard_lock:
        last = _pdf_last_request.get(ip, 0.0)
        if now - last < cooldown:
            raise HTTPException(
                status_code=429,
                detail="Please wait a few seconds before generating another PDF.",
            )
        _pdf_last_request[ip] = now


# ----------------------------- formatting -----------------------------

MONTHS_MS = [
    "Jan", "Feb", "Mac", "Apr", "Mei", "Jun",
    "Jul", "Ogos", "Sep", "Okt", "Nov", "Dis",
]


def _nan(value) -> bool:
    return isinstance(value, float) and math.isnan(value)


def rm(value, decimals: int = 2) -> str:
    if value is None or _nan(value):
        return "-"
    return f"{value:,.{decimals}f}"


def pct(value, decimals: int = 1) -> str:
    if value is None or _nan(value):
        return "-"
    return f"{value * 100:.{decimals}f}%"


def date_ms(value, with_year: bool = True) -> str:
    if not value:
        return "-"
    try:
        year, month, day = str(value)[:10].split("-")
        out = f"{int(day)} {MONTHS_MS[int(month) - 1]}"
        return f"{out} {year}" if with_year else out
    except (ValueError, IndexError):
        return str(value)[:10]


def month_ms(value) -> str:
    if not value:
        return "-"
    try:
        year, month = str(value)[:7].split("-")
        return f"{MONTHS_MS[int(month) - 1]} {year}"
    except (ValueError, IndexError):
        return str(value)[:7]


templates.env.filters["rm"] = rm
templates.env.filters["pct"] = pct
templates.env.filters["date_ms"] = date_ms
templates.env.filters["month_ms"] = month_ms
templates.env.filters["month_l"] = lambda value, lang="en": i18n.month_label(value, lang)
templates.env.filters["date_l"] = lambda value, lang="en": i18n.date_label(value, lang)
templates.env.filters["source_l"] = lambda value, lang="en": i18n.source_label(value, lang)
templates.env.filters["group_l"] = lambda value, lang="en": i18n.group_label(value, lang)


def clean(obj):
    """Replace NaN with None so responses are JSON compliant."""
    if isinstance(obj, dict):
        return {k: clean(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [clean(v) for v in obj]
    if _nan(obj):
        return None
    return obj


def json_response(data):
    return JSONResponse(clean(data))


def render(request: Request, name: str, **extra):
    lang = i18n.get_lang(request)
    other = "ms" if lang == "en" else "en"
    path = request.url.path
    query = request.url.query
    next_url = path + (f"?{query}" if query else "")
    context = {
        "request": request,
        "nav": i18n.NAV[lang],
        "active": path,
        "lang": lang,
        "other_lang": other,
        "other_label": i18n.LABELS[other],
        "lang_short": i18n.SHORT[lang],
        "other_short": i18n.SHORT[other],
        "next_url": next_url,
    }
    context.update(extra)
    return templates.TemplateResponse(request, f"{lang}/{name}", context)


@app.get("/lang/{code}")
def set_language(code: str, request: Request, next: str | None = None):
    chosen = i18n.normalise(code)
    target = i18n.safe_next(next)
    response = RedirectResponse(target, status_code=303)
    response.set_cookie(
        i18n.COOKIE_NAME,
        chosen,
        max_age=i18n.COOKIE_MAX_AGE,
        samesite="lax",
        httponly=False,
    )
    return response


# ------------------------------- pages --------------------------------


@app.get("/")
def home(request: Request):
    s = queries.summary()
    rows = queries.districts()
    cheapest = rows.nsmallest(5, "cost").to_dict("records")
    priciest = rows.nlargest(5, "cost").to_dict("records")
    burden = rows.assign(share=rows.cost / rows.income_median).nlargest(5, "share")
    basket = json.loads(
        (ROOT.parent / "etl" / "basket.json").read_text(encoding="utf-8")
    )
    return render(
        request,
        "index.html",
        s=s,
        cheapest=cheapest,
        priciest=priciest,
        burden=burden.to_dict("records"),
        options=queries.district_options(),
        states=sorted(rows["state"].unique()),
        basket=basket,
        total_districts=len(rows),
    )


@app.get("/peta")
def map_page(request: Request, a: str | None = None, b: str | None = None):
    rows = queries.districts()

    def parse(value: str | None):
        if value and "|" in value:
            state, district = value.split("|", 1)
            return state, district
        return None

    pair_a = parse(a) or ("Selangor", "Petaling")
    pair_b = parse(b) or ("Kelantan", "Kota Bharu")
    comparison = queries.compare(pair_a[0], pair_a[1], pair_b[0], pair_b[1])

    return render(
        request,
        "peta.html",
        rows=rows.to_dict("records"),
        states=sorted(rows["state"].unique()),
        options=queries.district_options(),
        comparison=comparison,
        a_value=f"{pair_a[0]}|{pair_a[1]}",
        b_value=f"{pair_b[0]}|{pair_b[1]}",
    )


@app.get("/kawasan/{state}/{district}")
def district_page(request: Request, state: str, district: str):
    data = queries.district(state, district)
    if data is None:
        lang = i18n.get_lang(request)
        message = (
            f"{district}, {state} was not found."
            if lang == "en"
            else f"Kawasan {district}, {state} tidak ditemui."
        )
        return render(request, "not_found.html", message=message)
    return render(request, "kawasan.html", **data)


@app.get("/kalkulator")
def calculator(
    request: Request,
    area: str | None = None,
    state: str | None = None,
    district: str | None = None,
    size: float = 4,
    fuel: float = 100,
    housing: float = 0,
    budi: int = 0,
):
    options = queries.district_options()
    if area and "|" in area:
        state, district = area.split("|", 1)
    state = state or "Selangor"
    district = district or "Petaling"
    match = [o for o in options if o["state"] == state and o["district"] == district]
    if not match:
        match = [o for o in options if o["district"] == district]
    chosen = match[0] if match else options[0]

    s = queries.summary()
    fuel_market = 0.0
    fuel_budi = 0.0
    if s["fuel"]:
        fuel_market = float(s["fuel"]["ron95"])
        fuel_budi = float(s["fuel"].get("ron95_budi95") or 0)
    fuel_price = fuel_budi if budi and fuel_budi else fuel_market

    size = max(1.0, min(12.0, float(size)))
    scale = (size / 4) ** 0.85
    basket = float(chosen["cost"]) * scale
    fuel_cost = max(0.0, float(fuel)) * fuel_price
    housing = max(0.0, float(housing))
    total = basket + fuel_cost + housing
    income = float(chosen["income_median"])

    result = {
        "basket": basket,
        "fuel_cost": fuel_cost,
        "housing": housing,
        "total": total,
        "income": income,
        "leftover": income - total,
        "share": total / income if income else None,
        "per_person": total / size,
        "scale": scale,
        "size": size,
        "fuel": fuel,
        "fuel_price": fuel_price,
        "fuel_market": fuel_market,
        "fuel_budi": fuel_budi,
        "budi": bool(budi),
    }
    return render(
        request,
        "kalkulator.html",
        options=options,
        chosen=chosen,
        state=chosen["state"],
        district=chosen["district"],
        result=result,
    )


@app.get("/unjuran")
def projection_page(request: Request, area: str | None = None):
    options = queries.district_options()
    state, district = ("Selangor", "Petaling")
    if area and "|" in area:
        state, district = area.split("|", 1)
    match = [o for o in options if o["state"] == state and o["district"] == district]
    chosen = match[0] if match else options[0]
    data = queries.district(chosen["state"], chosen["district"])
    proj = queries.projection(chosen["state"], chosen["district"])
    return render(
        request,
        "unjuran.html",
        options=options,
        chosen=chosen,
        profile=data["profile"] if data else None,
        proj=proj,
        area=f"{chosen['state']}|{chosen['district']}",
    )


def _slug(text: str) -> str:
    return (
        str(text).lower().replace(" ", "-").replace(".", "").replace("/", "-")
    )


def _report_pdf(state: str, district: str, lang: str = "en") -> tuple[Path, str]:
    data = queries.district(state, district)
    if data is None:
        raise HTTPException(status_code=404, detail="District not found / Kawasan tidak ditemui")
    proj = queries.projection(state, district)
    prefix = "living-cost"
    name = f"{prefix}-{_slug(district)}-{data['profile']['month']}-{lang}.pdf"

    def builder() -> str:
        return report.district_report_html(
            data["profile"], data["lines"], data["trend"], proj, lang=lang
        )

    try:
        path = pdf.cached_pdf(name, builder)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=503,
            detail=f"PDF could not be generated: {exc}",
        ) from exc
    return path, name


@app.get("/kawasan/{state}/{district}/pdf")
def district_pdf(request: Request, state: str, district: str):
    _pdf_guard(request)
    path, name = _report_pdf(state, district, i18n.get_lang(request))
    return FileResponse(path, media_type="application/pdf", filename=name)


@app.get("/unjuran/pdf")
def projection_pdf(request: Request, area: str | None = None):
    _pdf_guard(request)
    state, district = ("Selangor", "Petaling")
    if area and "|" in area:
        state, district = area.split("|", 1)
    path, name = _report_pdf(state, district, i18n.get_lang(request))
    return FileResponse(path, media_type="application/pdf", filename=name)


@app.get("/opr")
def opr_page(request: Request):
    history = queries.opr_history()
    debt = queries.debt_composition()
    states = queries.state_loans()
    latest_alr = queries.frame(
        "SELECT date, rate FROM interest_rates WHERE series='average_lending_rate' "
        "AND institution='commercial_banks' ORDER BY date DESC LIMIT 1"
    )
    alr = float(latest_alr.iloc[0]["rate"]) if not latest_alr.empty else 4.5
    inflation = queries.frame(
        "SELECT date, inflation_yoy FROM cpi WHERE division='overall' ORDER BY date"
    )
    return render(
        request,
        "opr.html",
        history=history,
        debt=debt.to_dict("records"),
        debt_total=debt.attrs.get("total", 0),
        debt_date=debt.attrs.get("date", ""),
        states=states.to_dict("records"),
        alr=alr,
        s=queries.summary(),
        inflation=inflation.to_dict("records"),
    )


@app.get("/harga")
def prices_page(request: Request, code: int | None = None):
    rows = queries.items()
    if code is None:
        preferred = rows[rows["item_code"] == 1]
        code = int(preferred["item_code"].iloc[0]) if not preferred.empty else (
            int(rows["item_code"].iloc[0]) if not rows.empty else -1
        )
    return render(
        request,
        "harga.html",
        rows=rows.to_dict("records"),
        code=code,
        data=queries.item_history(code),
    )


@app.get("/tentang")
def about(request: Request):
    return render(request, "tentang.html", s=queries.summary())


# -------------------------------- API ---------------------------------


@app.get("/health")
def health():
    try:
        rows = queries.query("SELECT COUNT(*) AS n FROM district_profile")
        return {"status": "ok", "districts": rows[0]["n"]}
    except Exception as exc:  # noqa: BLE001
        return JSONResponse({"status": "error", "detail": str(exc)}, status_code=503)


@app.get("/api/summary")
def api_summary():
    return json_response(queries.summary())


@app.get("/api/districts")
def api_districts():
    return json_response(queries.districts().to_dict("records"))


@app.get("/api/district/{state}/{district}")
def api_district(state: str, district: str):
    data = queries.district(state, district)
    if data is None:
        return JSONResponse({"error": "not found"}, status_code=404)
    return json_response(data)


@app.get("/api/opr")
def api_opr():
    return json_response(queries.opr_history())


@app.get("/api/trends")
def api_trends():
    return json_response(queries.trends())


@app.get("/api/item/{code}")
def api_item(code: int):
    return json_response(queries.item_history(code))
