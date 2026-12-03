"""
Where the pipeline reads and writes its tables.

CsvStore keeps everything in a local folder. Another platform (e.g. Delta tables in a
Microsoft Fabric Lakehouse) only needs a class with the same three methods.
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
