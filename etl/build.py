"""Build the Kos Hidup Kita SQLite database from BNM + OpenDOSM + PriceCatcher."""
from __future__ import annotations

import json
import os
import sqlite3
import sys
from pathlib import Path

import pandas as pd

from . import sources
from .districts import GEO_ALIASES, clean_district, clean_state

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "kos_hidup.db"
BASKET_PATH = Path(__file__).resolve().parent / "basket.json"

DIVISIONS = {
    "01": "Makanan & minuman bukan alkohol",
    "02": "Minuman alkohol & tembakau",
    "03": "Pakaian & kasut",
    "04": "Perumahan, air, elektrik, gas & bahan api",
    "05": "Perabot & penyelenggaraan isi rumah",
    "06": "Kesihatan",
    "07": "Pengangkutan",
    "08": "Komunikasi",
    "09": "Rekreasi & kebudayaan",
    "10": "Pendidikan",
    "11": "Restoran & hotel",
    "12": "Barang & perkhidmatan lain",
    "13": "Lain-lain",
}


def log(msg: str) -> None:
    print(f"[build] {msg}", flush=True)


def write(df: pd.DataFrame, conn: sqlite3.Connection, table: str) -> None:
    df.to_sql(table, conn, if_exists="replace", index=False)
    log(f"{table}: {len(df):,} rows")


def build_opr(conn: sqlite3.Connection) -> None:
    df = sources.bnm_csv("opr_decisions")
    df.columns = ["date", "rate", "ceiling", "floor"]
    write(df, conn, "opr")


def build_srr(conn: sqlite3.Connection) -> None:
    df = sources.bnm_csv("srr_decisions")
    write(df, conn, "srr")


def build_household_loans(conn: sqlite3.Connection) -> None:
    df = sources.bnm_csv("household_loans_purpose_monthly")
    df = df[df.institution_level == 0]
    df = df[df.purpose_level.isin([0, 1])]
    df = df[["date", "purpose", "outstanding"]].copy()
    df["outstanding"] = pd.to_numeric(df["outstanding"], errors="coerce")
    write(df.dropna(), conn, "household_loans")


def build_loans_state(conn: sqlite3.Connection) -> None:
    df = sources.bnm_csv("loans_location_monthly")
    df = df[df.institution_level == 0]
    df = df[df.location_level == 2]
    df = df[["date", "location", "outstanding"]].rename(columns={"location": "state"})
    df["state"] = df["state"].map(clean_state)
    df["outstanding"] = pd.to_numeric(df["outstanding"], errors="coerce")
    write(df.dropna(), conn, "loans_state")


def build_interest_rates(conn: sqlite3.Connection) -> None:
    df = sources.bnm_csv("interest_rates_monthly")
    df = df.rename(columns={"rate": "series", "value": "rate"})
    df["rate"] = pd.to_numeric(df["rate"], errors="coerce")
    write(df.dropna(subset=["rate"]), conn, "interest_rates")


def build_cpi(conn: sqlite3.Connection) -> None:
    idx = sources.dosm_api("cpi_headline")
    inf = sources.dosm_api("cpi_headline_inflation")
    df = idx.merge(inf, on=["date", "division"], how="left")
    df["division_label"] = df["division"].map(DIVISIONS).fillna("Semua (keseluruhan)")
    df.loc[df.division == "overall", "division_label"] = "Semua (keseluruhan)"
    write(df, conn, "cpi")


def build_cpi_state(conn: sqlite3.Connection) -> None:
    df = sources.dosm_api("cpi_state")
    df["state"] = df["state"].map(clean_state)
    df["division_label"] = df["division"].map(DIVISIONS).fillna("Semua (keseluruhan)")
    df.loc[df.division == "overall", "division_label"] = "Semua (keseluruhan)"
    write(df, conn, "cpi_state")


def build_income(conn: sqlite3.Connection) -> None:
    df = sources.dosm_api("hh_income_district")
    df["state"] = df["state"].map(clean_state)
    write(df, conn, "income_district")


def build_poverty(conn: sqlite3.Connection) -> None:
    df = sources.dosm_api("hh_poverty_district")
    df["state"] = df["state"].map(clean_state)
    write(df, conn, "poverty_district")


def build_population(conn: sqlite3.Connection) -> pd.DataFrame:
    df = sources.dosm_file("population_district")
    df = df[(df.sex == "both") & (df.age == "overall") & (df.ethnicity == "overall")]
    df = df[["date", "state", "district", "population"]]
    df["state"] = df["state"].map(clean_state)
    write(df, conn, "population_district")
    return df


def build_labour(conn: sqlite3.Connection) -> None:
    df = sources.dosm_api("lfs_month")
    write(df, conn, "labour_force")


def build_fuel(conn: sqlite3.Connection) -> pd.DataFrame:
    df = sources.dosm_file("fuelprice")
    if "series_type" in df.columns:
        df = df[df.series_type == "level"]
    df = df.sort_values("date")
    write(df, conn, "fuel")
    return df


def build_items(conn: sqlite3.Connection) -> None:
    items = sources.dosm_file("lookup_item")
    items = items[items.item_code > 0].copy()
    write(items, conn, "items")

    prem = sources.dosm_file("lookup_premise")
    prem = prem[prem.premise_code > 0].copy()
    prem["state"] = prem["state"].map(clean_state)
    pairs = prem[["state", "district"]].dropna().drop_duplicates()
    mapping = {
        (s, str(d).strip()): clean_district(s, d)
        for s, d in pairs.itertuples(index=False)
    }
    keys = list(zip(prem["state"], prem["district"].astype(str).str.strip()))
    cleaned = [mapping.get(k, (k[0], k[1])) for k in keys]
    prem["state"] = [c[0] for c in cleaned]
    prem["district"] = [c[1] for c in cleaned]
    write(prem, conn, "premises")


def build_prices(conn: sqlite3.Connection, months: list[str]) -> None:
    prem = sources.dosm_file("lookup_premise")
    prem = prem[prem.premise_code > 0][["premise_code", "state", "district"]].copy()
    prem["state"] = prem["state"].map(clean_state)
    pairs = prem[["state", "district"]].dropna().drop_duplicates()
    mapping = {
        (s, str(d).strip()): clean_district(s, d)
        for s, d in pairs.itertuples(index=False)
    }

    district_parts, state_parts, national_parts = [], [], []
    for month in months:
        try:
            pc = sources.pricecatcher(month)
        except Exception as exc:  # noqa: BLE001
            log(f"pricecatcher {month} unavailable ({exc}); skipping")
            continue
        pc = pc[(pc.item_code > 0) & (pc.premise_code > 0)]
        pc = pc[(pc.price > 0) & (pc.price < 2000)]
        d = pc.merge(prem, on="premise_code", how="inner")
        d["month"] = month
        keys = list(zip(d["state"], d["district"].astype(str).str.strip()))
        cleaned = [mapping.get(k, (k[0], k[1])) for k in keys]
        d["state"] = [c[0] for c in cleaned]
        d["district"] = [c[1] for c in cleaned]

        gd = (
            d.groupby(["month", "item_code", "state", "district"])["price"]
            .agg(median="median", n="size")
            .reset_index()
        )
        gs = (
            d.groupby(["month", "item_code", "state"])["price"]
            .agg(median="median", n="size")
            .reset_index()
        )
        gn = (
            d.groupby(["month", "item_code"])["price"]
            .agg(median="median", n="size")
            .reset_index()
        )
        district_parts.append(gd)
        state_parts.append(gs)
        national_parts.append(gn)
        log(f"prices {month}: {len(d):,} records -> {len(gd):,} district rows")

    if not district_parts:
        raise SystemExit("No PriceCatcher data available")

    write(pd.concat(district_parts, ignore_index=True), conn, "price_district")
    write(pd.concat(state_parts, ignore_index=True), conn, "price_state")
    write(pd.concat(national_parts, ignore_index=True), conn, "price_national")


def build_basket(conn: sqlite3.Connection, months: list[str]) -> None:
    basket = json.loads(BASKET_PATH.read_text(encoding="utf-8"))
    districts = pd.read_sql_query(
        "SELECT DISTINCT state, district FROM population_district", conn
    )
    districts = districts.sort_values(["state", "district"])
    district_list = list(districts.itertuples(index=False, name=None))

    pd_all = pd.read_sql_query(
        "SELECT month, item_code, state, district, median, n FROM price_district", conn
    )
    ps_all = pd.read_sql_query(
        "SELECT month, item_code, state, median, n FROM price_state", conn
    )
    pn_all = pd.read_sql_query(
        "SELECT month, item_code, median FROM price_national", conn
    )

    cost_rows, line_rows = [], []
    for month in months:
        pd_m = pd_all[pd_all.month == month]
        ps_m = ps_all[ps_all.month == month]
        pn_m = pn_all[pn_all.month == month]
        if pd_m.empty:
            continue

        # Pre-compute price lookups once per basket line (fast dict access below).
        per_item: dict[str, tuple | None] = {}
        for item in basket["items"]:
            sub = pd_m[pd_m.item_code.isin(item["codes"])]
            if sub.empty:
                per_item[item["key"]] = None
                continue
            dprice = sub.groupby(["state", "district"])["median"].median()
            dn = sub.groupby(["state", "district"])["n"].sum()
            sprice = sub.groupby("state")["median"].median()
            sn = sub.groupby("state")["n"].sum()
            nat = float(sub["median"].median())
            per_item[item["key"]] = (
                dict(zip(dprice.index, dprice.values)),
                dict(zip(dn.index, dn.values)),
                dict(zip(sprice.index, sprice.values)),
                dict(zip(sn.index, sn.values)),
                nat,
            )

        for state, district in district_list:
            total = 0.0
            qty_total = 0.0
            qty_district = 0.0
            for item in basket["items"]:
                lookup = per_item.get(item["key"])
                qty = float(item["qty"])
                if lookup is None:
                    continue
                dprice, dn, sprice, sn, nat = lookup
                key = (state, district)
                price = None
                source = None
                if key in dprice and dn.get(key, 0) >= 3:
                    price = float(dprice[key])
                    source = "daerah"
                elif state in sprice and sn.get(state, 0) >= 5:
                    price = float(sprice[state])
                    source = "negeri"
                else:
                    price = nat
                    source = "kebangsaan"
                cost = price * qty
                total += cost
                qty_total += qty
                if source == "daerah":
                    qty_district += qty
                line_rows.append(
                    {
                        "month": month,
                        "state": state,
                        "district": district,
                        "item_key": item["key"],
                        "label": item["label"],
                        "label_en": item.get("label_en", item["label"]),
                        "unit": item["unit"],
                        "group": item["group"],
                        "qty": qty,
                        "price": round(price, 2),
                        "source": source,
                        "cost": round(cost, 2),
                    }
                )
            if qty_total:
                cost_rows.append(
                    {
                        "month": month,
                        "state": state,
                        "district": district,
                        "cost": round(total, 2),
                        "coverage": round(qty_district / qty_total, 4),
                    }
                )

    write(pd.DataFrame(cost_rows), conn, "basket_cost")
    write(pd.DataFrame(line_rows), conn, "basket_line")
    log(f"basket: {len(cost_rows):,} district-months")


def build_profiles(conn: sqlite3.Connection) -> None:
    cost = pd.read_sql_query("SELECT * FROM basket_cost", conn)
    latest_month = cost["month"].max()
    c = cost[cost.month == latest_month].copy()

    inc_all = pd.read_sql_query("SELECT * FROM income_district", conn)
    inc = (
        inc_all.sort_values("date")
        .drop_duplicates(["state", "district"], keep="last")[
            ["state", "district", "income_median", "income_mean"]
        ]
    )
    inc_year = inc_all.date.max()

    state_income = (
        inc.groupby("state", as_index=False)["income_median"].median()
        .rename(columns={"income_median": "state_income_median"})
    )

    pov = pd.read_sql_query("SELECT * FROM poverty_district", conn)
    pov = (
        pov.sort_values("date")
        .drop_duplicates(["state", "district"], keep="last")[
            ["state", "district", "poverty_absolute", "poverty_relative"]
        ]
    )

    pop = pd.read_sql_query("SELECT * FROM population_district", conn)
    pop = (
        pop.sort_values("date")
        .drop_duplicates(["state", "district"], keep="last")[
            ["state", "district", "population"]
        ]
    )

    loans = pd.read_sql_query("SELECT * FROM loans_state", conn)
    loans = loans[loans.date == loans.date.max()].groupby("state", as_index=False)["outstanding"].sum()

    prof = c.merge(inc, on=["state", "district"], how="left")
    prof = prof.merge(state_income, on="state", how="left")
    prof["income_source"] = prof["income_median"].notna().map({True: "daerah", False: "negeri"})
    prof["income_median"] = prof["income_median"].fillna(prof["state_income_median"])
    prof = prof.merge(pov, on=["state", "district"], how="left")
    prof = prof.merge(pop, on=["state", "district"], how="left")
    prof = prof.merge(loans, on="state", how="left")
    prof["loans_per_capita"] = prof["outstanding"] / (prof["population"] * 1000)
    prof["share_income"] = prof["cost"] / prof["income_median"]

    write(prof, conn, "district_profile")

    meta = pd.DataFrame(
        [
            ("basket_month", latest_month),
            ("income_year", inc_year),
            ("built_at", pd.Timestamp.now().isoformat(timespec="seconds")),
        ],
        columns=["key", "value"],
    )
    write(meta, conn, "meta")


def export_geojson(conn: sqlite3.Connection) -> None:
    geo = sources.geojson_adm2()
    names = pd.read_sql_query(
        "SELECT DISTINCT state, district FROM population_district", conn
    )
    by_name = {r.district: r.state for r in names.itertuples(index=False)}
    out = {"type": "FeatureCollection", "features": []}
    missing = []
    for feat in geo["features"]:
        name = feat["properties"].get("shapeName", "")
        canonical = GEO_ALIASES.get(name, name)
        state = by_name.get(canonical)
        if state is None:
            missing.append(name)
            continue
        out["features"].append(
            {
                "type": "Feature",
                "properties": {"state": state, "district": canonical},
                "geometry": feat["geometry"],
            }
        )
    target = ROOT / "app" / "static" / "geo" / "malaysia_districts.geojson"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    log(f"geojson: {len(out['features'])} features ({len(missing)} unmatched: {missing[:8]})")


def main() -> None:
    args = set(sys.argv[1:])

    if "--profiles-only" in args:
        conn = sqlite3.connect(DB_PATH)
        try:
            build_profiles(conn)
            conn.commit()
        finally:
            conn.close()
        log("profiles rebuilt")
        return

    if "--basket-only" in args:
        conn = sqlite3.connect(DB_PATH)
        try:
            months = sorted(
                pd.read_sql_query("SELECT DISTINCT month FROM price_district", conn)[
                    "month"
                ].tolist()
            )
            build_basket(conn, months)
            build_profiles(conn)
            conn.commit()
        finally:
            conn.close()
        log("basket + profiles rebuilt")
        return

    if "--prices-only" in args:
        conn = sqlite3.connect(DB_PATH)
        try:
            n_months = int(os.environ.get("KHK_MONTHS", "36"))
            months = sources.recent_months(n_months)
            build_prices(conn, months)
            build_basket(conn, months)
            build_profiles(conn)
            conn.commit()
        finally:
            conn.close()
        log("prices + basket + profiles rebuilt")
        return

    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)
    try:
        build_opr(conn)
        build_srr(conn)
        build_household_loans(conn)
        build_loans_state(conn)
        build_interest_rates(conn)
        build_cpi(conn)
        build_cpi_state(conn)
        build_income(conn)
        build_poverty(conn)
        build_population(conn)
        build_labour(conn)
        build_fuel(conn)
        build_items(conn)

        n_months = int(os.environ.get("KHK_MONTHS", "13"))
        months = [m for m in sources.recent_months(n_months)]
        build_prices(conn, months)
        build_basket(conn, months)
        build_profiles(conn)
        export_geojson(conn)
        conn.commit()
        log(f"database ready: {DB_PATH}")
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
