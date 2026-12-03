"""Access to the master table used by the dashboard."""

import os
from datetime import datetime

import pandas as pd

from pipeline.storage import CsvStore

store = CsvStore(os.getenv("DATA_DIR", "data"))


def load_master() -> pd.DataFrame:
    df = store.read_master()
    if df is None:
        raise FileNotFoundError(f"{store.master_path} not found; run `python -m pipeline` first")
    return df


def collected_at() -> datetime | None:
    """When the master table was last written."""
    if not os.path.exists(store.master_path):
        return None
    return datetime.fromtimestamp(os.path.getmtime(store.master_path))
