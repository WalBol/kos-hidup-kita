"""Read-only queries used by the web app."""
from __future__ import annotations

import pandas as pd

from . import forecast
from .db import frame, query

BASKET_ITEMS = 20


def categories(df: pd.DataFrame) -> list[tuple[str, str]]:
    out = []
    for state in sorted(df["state"].unique()):
        out.append((state, state))
    return out


def summary() -> dict:
    opr = query("SELECT * FROM opr ORDER BY date DESC LIMIT 2")
    cpi = query(
        "SELECT * FROM cpi WHERE division='overall' ORDER BY date DESC LIMIT 1"
    )
    lfs = query("SELECT * FROM labour_force ORDER BY date DESC LIMIT 1")
    fuel = query("SELECT * FROM fuel ORDER BY date DESC LIMIT 1")
    loans = query(
        "SELECT date, SUM(outstanding) AS total FROM household_loans "
        "WHERE purpose='total' GROUP BY date ORDER BY date DESC LIMIT 1"
    )
    prof = frame("SELECT * FROM district_profile")
    month = prof["month"].max() if not prof.empty else None
    basket = float(prof["cost"].median()) if not prof.empty else 0.0
    pop = prof["population"].fillna(0)
    income = (
        float((prof["income_median"] * pop).sum() / pop.sum())
        if pop.sum()
        else 0.0
    )
    return {
        "opr": dict(opr[0]) if opr else None,
        "opr_prev": dict(opr[1]) if len(opr) > 1 else None,
        "cpi": dict(cpi[0]) if cpi else None,
        "lfs": dict(lfs[0]) if lfs else None,
        "fuel": dict(fuel[0]) if fuel else None,
        "debt": dict(loans[0]) if loans else None,
        "basket_month": month,
        "basket": basket,
        "income": income,
        "districts": len(prof),
    }


def districts() -> pd.DataFrame:
    return frame("SELECT * FROM district_profile ORDER BY cost DESC")


def district(state: str, name: str) -> dict | None:
    rows = query(
        "SELECT * FROM district_profile WHERE state=? AND district=?", (state, name)
    )
    if not rows:
        return None
    prof = dict(rows[0])
    lines = frame(
        "SELECT * FROM basket_line WHERE state=? AND district=? AND month=? "
        "ORDER BY cost DESC",
        (state, name, prof["month"]),
    )
    national = frame(
        "SELECT item_key, price AS national_price FROM basket_line "
        "WHERE state='W.P. Kuala Lumpur' AND district='W.P. Kuala Lumpur' AND month=?",
        (prof["month"],),
    )
    lines = lines.merge(national, on="item_key", how="left")
    lines["diff"] = (lines["price"] / lines["national_price"] - 1) * 100
    trend = frame(
        "SELECT month, cost FROM basket_cost WHERE state=? AND district=? ORDER BY month",
        (state, name),
    )
    return {
        "profile": prof,
        "lines": lines.to_dict("records"),
        "trend": trend.to_dict("records"),
    }


def opr_history() -> dict:
    rows = query("SELECT * FROM opr ORDER BY date")
    series = [dict(r) for r in rows]
    moves = []
    for prev, cur in zip(series, series[1:]):
        if cur["rate"] != prev["rate"]:
            moves.append(
                {
                    "date": cur["date"],
                    "from": prev["rate"],
                    "to": cur["rate"],
                    "delta": round(cur["rate"] - prev["rate"], 2),
                }
            )
    return {"series": series, "moves": moves}


def debt_composition() -> pd.DataFrame:
    latest = query(
        "SELECT date FROM household_loans WHERE purpose='total' "
        "ORDER BY date DESC LIMIT 1"
    )
    if not latest:
        return pd.DataFrame()
    date = latest[0]["date"]
    df = frame(
        "SELECT purpose, outstanding FROM household_loans WHERE date=? "
        "AND purpose != 'total' ORDER BY outstanding DESC",
        (date,),
    )
    total = float(
        query(
            "SELECT outstanding FROM household_loans WHERE date=? AND purpose='total'",
            (date,),
        )[0]["outstanding"]
    )
    df["share"] = df["outstanding"] / total
    df.attrs["date"] = date
    df.attrs["total"] = total
    df["label"] = df["purpose"].map(
        {
            "residential_property": "Hartanah kediaman",
            "fixed_assets_vehicles_cars": "Kenderaan",
            "personal_uses": "Kegunaan peribadi",
            "non_residential_property": "Hartanah bukan kediaman",
            "securities": "Sekuriti",
            "credit_card": "Kad kredit",
            "other_purposes": "Lain-lain",
        }
    ).fillna(df["purpose"])
    df["label_en"] = df["purpose"].map(
        {
            "residential_property": "Residential property",
            "fixed_assets_vehicles_cars": "Vehicles",
            "personal_uses": "Personal use",
            "non_residential_property": "Non-residential property",
            "securities": "Securities",
            "credit_card": "Credit cards",
            "other_purposes": "Other",
        }
    ).fillna(df["purpose"])
    return df


def state_loans() -> pd.DataFrame:
    df = frame(
        "SELECT l.state, l.outstanding, p.population "
        "FROM loans_state l JOIN (SELECT state, MAX(date) AS d FROM loans_state GROUP BY state) x "
        "ON l.state=x.state AND l.date=x.d "
        "JOIN (SELECT state, SUM(population) AS population FROM population_district "
        "WHERE date=(SELECT MAX(date) FROM population_district) GROUP BY state) p "
        "ON p.state=l.state ORDER BY l.outstanding DESC"
    )
    df["per_capita"] = df["outstanding"] / (df["population"] * 1000)
    return df


def items() -> pd.DataFrame:
    return frame(
        "SELECT i.item_code, i.item, i.unit, i.item_group, COUNT(p.month) AS months "
        "FROM items i JOIN price_national p ON p.item_code=i.item_code "
        "GROUP BY i.item_code ORDER BY i.item_group, i.item"
    )


def item_history(code: int) -> dict:
    national = frame(
        "SELECT month, median, n FROM price_national WHERE item_code=? ORDER BY month",
        (code,),
    )
    latest = query(
        "SELECT MAX(month) AS m FROM price_state WHERE item_code=?", (code,)
    )
    month = latest[0]["m"] if latest and latest[0]["m"] else None
    states = frame(
        "SELECT state, median, n FROM price_state WHERE item_code=? AND month=? "
        "ORDER BY median",
        (code, month),
    )
    if states.empty:
        states = pd.DataFrame(columns=["state", "median", "n"])
    info = query("SELECT * FROM items WHERE item_code=?", (code,))
    return {
        "info": dict(info[0]) if info else None,
        "national": national.to_dict("records"),
        "states": states.to_dict("records"),
        "month": month,
    }


def trends() -> dict:
    b = frame("SELECT month, cost FROM basket_cost ORDER BY month")
    basket = b.groupby("month", as_index=False)["cost"].median()
    cpi = frame(
        'SELECT date, "index" FROM cpi WHERE division=\'overall\' ORDER BY date'
    )
    opr = frame("SELECT date, rate FROM opr ORDER BY date")
    return {
        "basket": basket.to_dict("records"),
        "cpi": cpi.to_dict("records"),
        "opr": opr.to_dict("records"),
    }


def district_options() -> list[dict]:
    df = frame(
        "SELECT state, district, cost, income_median FROM district_profile "
        "ORDER BY state, district"
    )
    return df.to_dict("records")


def basket_series(state: str, name: str, limit: int = 36) -> pd.DataFrame:
    df = frame(
        "SELECT month, cost FROM basket_cost WHERE state=? AND district=? "
        "ORDER BY month DESC LIMIT ?",
        (state, name, limit),
    )
    return df.sort_values("month").reset_index(drop=True)


def projection(state: str, name: str) -> dict | None:
    rows = basket_series(state, name)
    if rows.empty:
        return None

    cpi = frame(
        'SELECT "index" FROM cpi WHERE division=? ORDER BY date DESC LIMIT 120',
        ("01",),
    )
    anchor = (
        forecast.index_growth(list(reversed(cpi["index"].tolist())))
        if not cpi.empty
        else None
    )
    result = forecast.project(
        list(rows.itertuples(index=False, name=None)), anchor=anchor
    )
    if result is None:
        return None
    return {
        "months": result.months,
        "actual": result.actual,
        "forecast_months": result.forecast_months,
        "base": result.base,
        "low": result.low,
        "high": result.high,
        "backtest_months": result.backtest_months,
        "backtest_actual": result.backtest_actual,
        "backtest_pred": result.backtest_pred,
        "mape": result.mape,
        "monthly_growth": result.monthly_growth,
        "cagr": result.cagr,
        "sigma": result.sigma,
        "points": result.points,
        "table": result.table,
        "anchor": result.anchor,
        "local_growth": result.local_growth,
    }


def compare(
    a_state: str, a_district: str, b_state: str, b_district: str
) -> dict | None:
    a = district(a_state, a_district)
    b = district(b_state, b_district)
    if a is None or b is None:
        return None
    sa = basket_series(a_state, a_district)
    sb = basket_series(b_state, b_district)
    months = sorted(set(sa["month"]).union(sb["month"]))
    map_a = dict(zip(sa["month"], sa["cost"]))
    map_b = dict(zip(sb["month"], sb["cost"]))
    series = {
        "months": months,
        "a": [map_a.get(m) for m in months],
        "b": [map_b.get(m) for m in months],
    }
    pa, pb = a["profile"], b["profile"]
    delta = {
        "cost": pb["cost"] - pa["cost"],
        "cost_pct": (pb["cost"] / pa["cost"] - 1) if pa["cost"] else None,
        "income": (pb["income_median"] or 0) - (pa["income_median"] or 0),
        "share": (pb["share_income"] or 0) - (pa["share_income"] or 0),
        "poverty": (pb["poverty_absolute"] or 0) - (pa["poverty_absolute"] or 0),
        "coverage": (pb["coverage"] or 0) - (pa["coverage"] or 0),
    }
    return {"a": a["profile"], "b": pb, "series": series, "delta": delta,
            "lines_a": a["lines"], "lines_b": b["lines"]}
