"""BLS (Bureau of Labor Statistics): nonfarm payrolls by sector and unemployment rate."""

import logging

import pandas as pd
import requests

from pipeline.config import START_YEAR, end_year, get_secret

logger = logging.getLogger(__name__)

NAME = "BLS"
V1_URL = "https://api.bls.gov/publicAPI/v1/timeseries/data/"
V2_URL = "https://api.bls.gov/publicAPI/v2/timeseries/data/"

SERIES = {
    "CES0000000001": "payrolls_total",
    "CES0500000001": "payrolls_private",
    "CES0600000001": "payrolls_goods",
    "CES0800000001": "payrolls_private_services",
    "LNS14000000":   "unemployment_rate_bls",
}


def parse_series(series_data: dict, column: str) -> pd.DataFrame:
    """Turn one BLS series into a tidy (date, <column>) DataFrame; drops annual averages (M13)."""
    rows = []
    for obs in series_data.get("data", []):
        period = obs["period"]
        if not period.startswith("M") or period == "M13":
            continue
        rows.append({
            "date": pd.Timestamp(year=int(obs["year"]), month=int(period[1:]), day=1),
            column: pd.to_numeric(obs["value"], errors="coerce"),
        })
    if not rows:
        return pd.DataFrame(columns=["date", column])
    return pd.DataFrame(rows).sort_values("date").reset_index(drop=True)


def fetch() -> pd.DataFrame:
    api_key = get_secret("BLS_API_KEY")
    if api_key:
        # v2: explicit date range, higher daily quota.
        url = V2_URL
        payload = {
            "seriesid": list(SERIES),
            "startyear": str(START_YEAR),
            "endyear": str(end_year()),
            "registrationkey": api_key,
        }
    else:
        # v1: no key, returns roughly the last three years.
        url = V1_URL
        payload = {"seriesid": list(SERIES)}
        logger.info("BLS_API_KEY not set: using v1 API (about three years of history)")

    response = requests.post(url, json=payload, timeout=20)
    response.raise_for_status()
    raw = response.json()
    if raw.get("status") != "REQUEST_SUCCEEDED":
        raise RuntimeError(f"BLS request failed: {raw.get('status')} {raw.get('message')}")

    combined = None
    for series_data in raw.get("Results", {}).get("series", []):
        column = SERIES.get(series_data.get("seriesID"))
        if column is None:
            continue
        df = parse_series(series_data, column)
        logger.info("BLS %s: %d observations", series_data["seriesID"], len(df))
        combined = df if combined is None else combined.merge(df, on="date", how="outer")

    if combined is None or combined.empty:
        raise RuntimeError("BLS returned no data")
    return combined.sort_values("date").reset_index(drop=True)
