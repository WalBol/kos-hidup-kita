"""Download + cache helpers for BNM and OpenDOSM sources."""
from __future__ import annotations

import os
import time
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

UA = {"User-Agent": "KosHidupKita/0.1 (open-data research; contact: local)"}

BNM = "https://data.bnm.gov.my/dataset/{id}.csv"

DOSM_API = "https://api.data.gov.my/data-catalogue?id={id}&limit=100000"

DOSM_STORAGE = {
    "population_district": "https://storage.dosm.gov.my/population/population_district.parquet",
    "fuelprice": "https://storage.data.gov.my/commodities/fuelprice.csv",
    "lookup_item": "https://storage.data.gov.my/pricecatcher/lookup_item.csv",
    "lookup_premise": "https://storage.data.gov.my/pricecatcher/lookup_premise.csv",
}

PRICECATCHER = "https://storage.data.gov.my/pricecatcher/pricecatcher_{month}.parquet"

GEO_ADM2 = (
    "https://www.geoboundaries.org/data/snapshots/"
    "1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/"
    "gbOpen/MYS/ADM2/geoBoundaries-MYS-ADM2.geojson"
)


def _get(url: str, *, timeout: int = 120) -> requests.Response:
    last = None
    for attempt in range(3):
        try:
            r = requests.get(url, headers=UA, timeout=timeout)
            r.raise_for_status()
            return r
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"Failed to fetch {url}: {last}")


def bnm_csv(dataset: str, *, refresh: bool = False) -> pd.DataFrame:
    path = RAW / f"bnm_{dataset}.csv"
    if refresh or not path.exists():
        path.write_bytes(_get(BNM.format(id=dataset)).content)
    return pd.read_csv(path)


def dosm_api(dataset: str, *, refresh: bool = False) -> pd.DataFrame:
    path = RAW / f"dosm_{dataset}.csv"
    if refresh or not path.exists():
        payload = _get(DOSM_API.format(id=dataset)).json()
        pd.DataFrame(payload).to_csv(path, index=False)
    return pd.read_csv(path)


def dosm_file(name: str, *, refresh: bool = False) -> pd.DataFrame:
    path = RAW / f"{name}{Path(DOSM_STORAGE[name]).suffix}"
    if refresh or not path.exists():
        path.write_bytes(_get(DOSM_STORAGE[name]).content)
    if path.suffix == ".parquet":
        return pd.read_parquet(path)
    return pd.read_csv(path)


def pricecatcher(month: str, *, refresh: bool = False) -> pd.DataFrame:
    path = RAW / f"pricecatcher_{month}.parquet"
    if refresh or not path.exists():
        path.write_bytes(_get(PRICECATCHER.format(month=month)).content)
    return pd.read_parquet(path)


def geojson_adm2(*, refresh: bool = False) -> dict:
    import json

    path = ROOT / "data" / "geo" / "mys_adm2.geojson"
    path.parent.mkdir(parents=True, exist_ok=True)
    if refresh or not path.exists():
        path.write_bytes(_get(GEO_ADM2, timeout=300).content)
    return json.loads(path.read_text(encoding="utf-8"))


def recent_months(n: int = 13) -> list[str]:
    """Latest n pricecatcher months, newest first, based on today's date."""
    today = pd.Timestamp.today().normalize().replace(day=1)
    return [(today - pd.DateOffset(months=i)).strftime("%Y-%m") for i in range(n)]
