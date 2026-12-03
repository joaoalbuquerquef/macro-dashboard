"""BCB (Banco Central do Brasil, SGS API): Selic target, 12-month IPCA and unemployment. No key required."""

import logging

import pandas as pd
import requests

from pipeline.config import START_YEAR, end_year

logger = logging.getLogger(__name__)

NAME = "BCB"
BASE_URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{sid}/dados"

# 432 is daily (kept as the last reading of each month);
# 13522 is already a 12-month accumulated figure;
# 24369 is the PNAD Contínua unemployment rate (IBGE): rolling quarter, NOT seasonally adjusted.
SERIES = {
    432:   "selic",
    13522: "ipca_yoy",
    24369: "desemprego_br",
}


def parse_observations(raw: list, column: str) -> pd.DataFrame:
    """Turn a BCB JSON list into a monthly (date, <column>) DataFrame, last reading per month."""
    rows = []
    for obs in raw:
        try:
            month = pd.to_datetime(obs["data"], dayfirst=True).to_period("M").to_timestamp()
            value = pd.to_numeric(str(obs["valor"]).replace(",", "."), errors="coerce")
        except (KeyError, TypeError, ValueError):
            continue
        rows.append({"date": month, column: value})
    if not rows:
        return pd.DataFrame(columns=["date", column])
    df = pd.DataFrame(rows).groupby("date", as_index=False).last()
    return df.sort_values("date").reset_index(drop=True)


def fetch_series(series_id: int) -> list:
    params = {
        "formato": "json",
        "dataInicial": f"01/01/{START_YEAR}",
        "dataFinal": f"31/12/{end_year()}",
    }
    response = requests.get(BASE_URL.format(sid=series_id), params=params, timeout=20)
    response.raise_for_status()
    return response.json()


def fetch() -> pd.DataFrame:
    combined = None
    for series_id, column in SERIES.items():
        df = parse_observations(fetch_series(series_id), column)
        logger.info("BCB %s: %d monthly rows", series_id, len(df))
        combined = df if combined is None else combined.merge(df, on="date", how="outer")
    return combined.sort_values("date").reset_index(drop=True)
