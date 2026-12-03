"""FRED (Federal Reserve Bank of St. Louis): Fed Funds, unemployment rate and CPI."""

import logging

import pandas as pd
import requests

from pipeline.config import START_YEAR, get_secret

logger = logging.getLogger(__name__)

NAME = "FRED"
BASE_URL = "https://api.stlouisfed.org/fred/series/observations"

SERIES = {
    "FEDFUNDS": "Federal Funds Effective Rate (%)",
    "UNRATE":   "Unemployment Rate (%)",
    "CPIAUCSL": "CPI — All Urban Consumers (Index 1982-84=100)",
}


def parse_observations(raw: dict, series_id: str) -> pd.DataFrame:
    """Turn a FRED JSON response into a tidy (date, <series_id>) DataFrame."""
    observations = raw.get("observations", [])
    if not observations:
        return pd.DataFrame(columns=["date", series_id])
    df = pd.DataFrame(observations)[["date", "value"]].rename(columns={"value": series_id})
    # FRED uses "." for missing values.
    df[series_id] = pd.to_numeric(df[series_id], errors="coerce")
    df["date"] = pd.to_datetime(df["date"])
    return df.sort_values("date").reset_index(drop=True)


def fetch_series(series_id: str, api_key: str) -> pd.DataFrame:
    params = {
        "series_id": series_id,
        "api_key": api_key,
        "file_type": "json",
        "observation_start": f"{START_YEAR}-01-01",
    }
    response = requests.get(BASE_URL, params=params, timeout=15)
    response.raise_for_status()
    return parse_observations(response.json(), series_id)


def fetch() -> pd.DataFrame:
    api_key = get_secret("FRED_API_KEY")
    if not api_key:
        raise RuntimeError("FRED_API_KEY is not set")

    combined = None
    for series_id in SERIES:
        df = fetch_series(series_id, api_key)
        logger.info("FRED %s: %d observations", series_id, len(df))
        combined = df if combined is None else combined.merge(df, on="date", how="outer")
    return combined.sort_values("date").reset_index(drop=True)
