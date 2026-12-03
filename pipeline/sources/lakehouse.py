"""
Reads source series that another team's pipelines already landed in a Lakehouse
(e.g. Microsoft Fabric / OneLake), instead of calling the public APIs directly.

Everything about *where* and *in which format* the data lands lives in a JSON config,
so the code does not change when the data team picks paths or formats. See
fabric/lakehouse_sources.example.json.

Supported formats per series:
  bcb_json   raw BCB SGS response(s):  [{"data": "dd/mm/aaaa", "valor": "x"}, ...]
  fred_json  raw FRED response(s):     {"observations": [{"date": ..., "value": ...}]}
  bls_json   raw BLS response(s):      {"Results": {"series": [{"seriesID": ..., "data": [...]}]}}
  delta      a Delta table with a date column and a value column (optionally filtered)
  csv        a CSV file with a date column and a value column

`path` may be a file, a folder or a glob, relative to `base_path`. When several files
match (e.g. one per load), they are read in name order and later files win for the
same month, so re-landed or revised data replaces the older value.

Every series is reduced to one value per month (first day of the month), using
`monthly` = "last" (default) or "mean" — e.g. "mean" turns daily Fed Funds (DFF)
into the monthly average that FEDFUNDS publishes.
"""

import glob
import json
import logging
import os
from dataclasses import dataclass, field

import pandas as pd

from pipeline.sources import bls, fred

logger = logging.getLogger(__name__)

FORMATS = ("bcb_json", "fred_json", "bls_json", "delta", "csv")


@dataclass
class SeriesSpec:
    column: str                   # column name in the master table (e.g. "selic")
    format: str
    path: str
    monthly: str = "last"         # "last" or "mean"
    series_id: str | None = None  # BLS seriesID inside a multi-series response, or filter value for delta/csv
    date_column: str = "date"
    value_column: str = "value"
    filter_column: str | None = None
    date_format: str | None = None  # e.g. "%d/%m/%Y"; None lets pandas infer
    label: str | None = None        # free text, e.g. the id of the item in the data request
    optional: bool = False          # True: skip (with a warning) while the series is not in the Lakehouse yet


@dataclass
class LakehouseSource:
    """Drop-in replacement for pipeline.sources.fred/bls/bcb: has NAME and fetch()."""
    NAME: str
    series: list[SeriesSpec]
    base_path: str = "/lakehouse/default"
    storage_options: dict = field(default_factory=dict)

    def fetch(self) -> pd.DataFrame:
        combined = None
        for spec in self.series:
            try:
                df = read_series(spec, self.base_path, self.storage_options)
            except FileNotFoundError:
                if not spec.optional:
                    raise
                logger.warning("Lakehouse %s %s: not found, skipped (optional)", self.NAME, spec.column)
                continue
            logger.info("Lakehouse %s %s: %d months%s", self.NAME, spec.column, len(df),
                        f" ({spec.label})" if spec.label else "")
            combined = df if combined is None else combined.merge(df, on="date", how="outer")
        if combined is None or combined.empty:
            raise RuntimeError(f"no data found in the Lakehouse for {self.NAME}")
        return combined.sort_values("date").reset_index(drop=True)


# ── Config ──────────────────────────────────────────────────────────────────

def load_sources(config_path: str) -> list[LakehouseSource]:
    """Build one LakehouseSource per group (FRED, BLS, BCB) from the JSON config."""
    with open(config_path, encoding="utf-8") as f:
        config = json.load(f)
    base_path = config.get("base_path", "/lakehouse/default")
    storage_options = config.get("storage_options", {})

    sources = []
    for name, entries in config["sources"].items():
        specs = []
        for entry in entries:
            spec = SeriesSpec(**entry)
            if spec.format not in FORMATS:
                raise ValueError(f"{name}.{spec.column}: unknown format {spec.format!r} (use one of {FORMATS})")
            if spec.monthly not in ("last", "mean"):
                raise ValueError(f"{name}.{spec.column}: monthly must be 'last' or 'mean'")
            specs.append(spec)
        sources.append(LakehouseSource(NAME=name, series=specs, base_path=base_path,
                                       storage_options=storage_options))
    return sources


# ── Reading ─────────────────────────────────────────────────────────────────

def _resolve(base_path: str, path: str) -> list[str]:
    full = path if os.path.isabs(path) or "://" in path else os.path.join(base_path, path)
    if "://" in full:
        return [full]
    if os.path.isdir(full) and not os.path.exists(os.path.join(full, "_delta_log")):
        full = os.path.join(full, "*")
    matches = sorted(p for p in glob.glob(full) if not os.path.isdir(p) or os.path.exists(os.path.join(p, "_delta_log")))
    if not matches:
        raise FileNotFoundError(f"nothing found at {full}")
    return matches


def _to_monthly(df: pd.DataFrame, column: str, how: str) -> pd.DataFrame:
    """One row per month (first day), later rows win when how='last'."""
    if df.empty:
        return pd.DataFrame(columns=["date", column])
    df = df.dropna(subset=["date"]).copy()
    df["date"] = pd.to_datetime(df["date"]).dt.to_period("M").dt.to_timestamp()
    df[column] = pd.to_numeric(df[column], errors="coerce")
    grouped = df.groupby("date", as_index=False)[column]
    out = grouped.mean() if how == "mean" else grouped.last()
    return out.sort_values("date").reset_index(drop=True)


def _read_json_files(paths: list[str]) -> list:
    payloads = []
    for p in paths:
        with open(p, encoding="utf-8-sig") as f:
            payloads.append(json.load(f))
    return payloads


def read_series(spec: SeriesSpec, base_path: str = "/lakehouse/default",
                storage_options: dict | None = None) -> pd.DataFrame:
    """Read one series and return a monthly (date, <spec.column>) DataFrame."""
    paths = _resolve(base_path, spec.path)
    frames: list[pd.DataFrame] = []

    if spec.format == "bcb_json":
        for raw in _read_json_files(paths):
            # Keep daily resolution here; _to_monthly applies last/mean below.
            rows = [{"date": pd.to_datetime(o["data"], dayfirst=True),
                     spec.column: str(o["valor"]).replace(",", ".")}
                    for o in raw if isinstance(o, dict) and "data" in o and "valor" in o]
            frames.append(pd.DataFrame(rows, columns=["date", spec.column]))

    elif spec.format == "fred_json":
        for raw in _read_json_files(paths):
            frames.append(fred.parse_observations(raw, spec.column))

    elif spec.format == "bls_json":
        for raw in _read_json_files(paths):
            for series_data in raw.get("Results", {}).get("series", []):
                if spec.series_id and series_data.get("seriesID") != spec.series_id:
                    continue
                frames.append(bls.parse_series(series_data, spec.column))

    elif spec.format in ("delta", "csv"):
        for p in paths:
            if spec.format == "delta":
                from deltalake import DeltaTable  # preinstalled in Fabric Python notebooks
                table = DeltaTable(p, storage_options=storage_options or None).to_pandas()
            else:
                table = pd.read_csv(p)
            if spec.filter_column and spec.series_id is not None:
                table = table[table[spec.filter_column].astype(str) == str(spec.series_id)]
            dates = pd.to_datetime(table[spec.date_column], format=spec.date_format,
                                   dayfirst=spec.date_format is None and spec.format == "csv")
            frames.append(pd.DataFrame({"date": dates, spec.column: table[spec.value_column].values}))

    frames = [f for f in frames if not f.empty]
    if not frames:
        raise RuntimeError(f"{spec.column}: files found but no observations ({spec.path})")
    return _to_monthly(pd.concat(frames, ignore_index=True), spec.column, spec.monthly)
