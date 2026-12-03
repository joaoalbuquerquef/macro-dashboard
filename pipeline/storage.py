"""
Where the pipeline reads and writes its tables.

CsvStore keeps everything in a local folder; DeltaStore writes Delta tables
(e.g. the Tables area of a Microsoft Fabric Lakehouse). Both have the same three methods.
"""

import os
import tempfile
from typing import Protocol

import pandas as pd


class Store(Protocol):
    def read_master(self) -> pd.DataFrame | None: ...
    def write_master(self, df: pd.DataFrame) -> None: ...
    def write_raw(self, source: str, df: pd.DataFrame) -> None: ...


class CsvStore:
    def __init__(self, data_dir: str = "data"):
        self.data_dir = data_dir
        os.makedirs(data_dir, exist_ok=True)

    @property
    def master_path(self) -> str:
        return os.path.join(self.data_dir, "master.csv")

    def read_master(self) -> pd.DataFrame | None:
        if not os.path.exists(self.master_path):
            return None
        df = pd.read_csv(self.master_path, parse_dates=["date"])
        return df.sort_values("date").reset_index(drop=True)

    def write_master(self, df: pd.DataFrame) -> None:
        self._atomic_write(df, self.master_path)

    def write_raw(self, source: str, df: pd.DataFrame) -> None:
        self._atomic_write(df, os.path.join(self.data_dir, f"{source.lower()}_raw.csv"))

    def _atomic_write(self, df: pd.DataFrame, path: str) -> None:
        # Write to a temp file and swap it in, so readers never see a half-written file.
        fd, tmp = tempfile.mkstemp(dir=self.data_dir, suffix=".csv.tmp")
        os.close(fd)
        try:
            df.to_csv(tmp, index=False)
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp):
                os.remove(tmp)


class DeltaStore:
    """
    Delta tables under `tables_path` (e.g. /lakehouse/default/Tables).

    master_table holds the dashboard table; raw tables are named f"{raw_prefix}{source}".
    Overwrites on every run: history lives in the Delta log (time travel).
    """

    def __init__(self, tables_path: str = "/lakehouse/default/Tables",
                 master_table: str = "macro_master", raw_prefix: str = "macro_raw_",
                 storage_options: dict | None = None):
        self.tables_path = tables_path.rstrip("/")
        self.master_table = master_table
        self.raw_prefix = raw_prefix
        self.storage_options = storage_options or None

    def _path(self, table: str) -> str:
        return f"{self.tables_path}/{table}"

    def read_master(self) -> pd.DataFrame | None:
        from deltalake import DeltaTable
        from deltalake.exceptions import TableNotFoundError
        try:
            df = DeltaTable(self._path(self.master_table), storage_options=self.storage_options).to_pandas()
        except TableNotFoundError:
            return None
        df["date"] = pd.to_datetime(df["date"])
        return df.sort_values("date").reset_index(drop=True)

    def write_master(self, df: pd.DataFrame) -> None:
        self._write(df, self.master_table)

    def write_raw(self, source: str, df: pd.DataFrame) -> None:
        self._write(df, f"{self.raw_prefix}{source.lower()}")

    def _write(self, df: pd.DataFrame, table: str) -> None:
        from deltalake import write_deltalake
        df = df.copy()
        df["date"] = pd.to_datetime(df["date"]).astype("datetime64[us]")
        # Delta needs a stable schema; numeric columns go as float64.
        for col in df.columns.drop("date"):
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("float64")
        write_deltalake(self._path(table), df, mode="overwrite", schema_mode="overwrite",
                        storage_options=self.storage_options)
