"""Builds the master table from the raw source tables."""

import pandas as pd

BCB_COLUMNS = ("selic", "ipca_yoy", "desemprego_br")


def build_master(fred: pd.DataFrame, bls: pd.DataFrame, bcb: pd.DataFrame | None = None) -> pd.DataFrame:
    """
    Merge FRED and BLS (inner join: months present in both) and left-join BCB when available.

    Derived columns:
      cpi_yoy      — US CPI 12-month % change
      payrolls_mom — month-over-month change in total nonfarm payrolls (thousands)
    """
    master = fred.merge(bls, on="date", how="inner").sort_values("date").reset_index(drop=True)

    master["cpi_yoy"] = master["CPIAUCSL"].pct_change(periods=12, fill_method=None) * 100
    master["payrolls_mom"] = master["payrolls_total"].diff()

    if bcb is not None and not bcb.empty:
        columns = [c for c in BCB_COLUMNS if c in bcb.columns]
        if columns:
            master = master.merge(bcb[["date", *columns]], on="date", how="left")

    return master
