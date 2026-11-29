"""Kos Hidup Kita - FastAPI application."""
from __future__ import annotations

import json
import math
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import queries

ROOT = Path(__file__).resolve().parent
app = FastAPI(title="Kos Hidup Kita")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
templates = Jinja2Templates(directory=ROOT / "templates")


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


NAV = [
    ("/", "Utama"),
    ("/peta", "Peta"),
    ("/kalkulator", "Kalkulator"),
    ("/opr", "OPR & Hutang"),
    ("/harga", "Harga Barangan"),
    ("/tentang", "Tentang"),
]


def render(request: Request, name: str, **extra):
    context = {"request": request, "nav": NAV, "active": request.url.path}
    context.update(extra)
    return templates.TemplateResponse(request, name, context)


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
def map_page(request: Request):
    rows = queries.districts()
    return render(
        request,
        "peta.html",
        rows=rows.to_dict("records"),
        states=sorted(rows["state"].unique()),
    )


@app.get("/kawasan/{state}/{district}")
def district_page(request: Request, state: str, district: str):
    data = queries.district(state, district)
    if data is None:
        return render(
            request,
            "not_found.html",
            message=f"Kawasan {district}, {state} tidak ditemui.",
        )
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
