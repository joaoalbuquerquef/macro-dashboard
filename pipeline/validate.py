"""Sanity checks run before a new master table replaces the current one."""

import pandas as pd

REQUIRED_COLUMNS = (
    "date", "FEDFUNDS", "UNRATE", "CPIAUCSL",
    "payrolls_total", "payrolls_private", "payrolls_goods", "payrolls_private_services",
    "cpi_yoy", "payrolls_mom",
)

# Plausible ranges; a value outside them is almost certainly a source or parsing error.
RANGES = {
    "FEDFUNDS":       (0, 25),
    "UNRATE":         (0, 30),
    "CPIAUCSL":       (100, 1000),
    "payrolls_total": (100_000, 250_000),
    "cpi_yoy":        (-5, 25),
    "selic":          (0, 50),
    "ipca_yoy":       (-5, 50),
    "desemprego_br":  (0, 40),
}

MIN_ROWS = 24


class ValidationError(ValueError):
    pass


def validate_master(new: pd.DataFrame, previous: pd.DataFrame | None = None) -> list[str]:
    """
    Raise ValidationError when the new table must not be saved.
    Returns a list of non-blocking warnings.
    """
    errors: list[str] = []
    warnings: list[str] = []

    missing = [c for c in REQUIRED_COLUMNS if c not in new.columns]
    if missing:
        raise ValidationError(f"missing columns: {missing}")

    if len(new) < MIN_ROWS:
        errors.append(f"only {len(new)} rows (minimum {MIN_ROWS})")
    if new["date"].duplicated().any():
        errors.append("duplicated dates")
    if not new["date"].is_monotonic_increasing:
        errors.append("dates out of order")

    latest = new.iloc[-1] if len(new) else None
    for column, (low, high) in RANGES.items():
        if column not in new.columns:
            continue
        values = new[column].dropna()
        out_of_range = values[(values < low) | (values > high)]
        if not out_of_range.empty:
            errors.append(f"{column} out of range [{low}, {high}]: {out_of_range.tolist()[:3]}")
        if latest is not None and column in ("FEDFUNDS", "UNRATE", "CPIAUCSL", "payrolls_total") \
                and pd.isna(latest[column]):
            # Sources publish on different days; a gap in the newest month is expected for a while.
            warnings.append(f"{column} missing in the latest month")

    if previous is not None and not previous.empty:
        if new["date"].max() < previous["date"].max():
            errors.append(
                f"latest date went backwards ({previous['date'].max().date()} -> {new['date'].max().date()})"
            )
        if len(new) < 0.8 * len(previous):
            errors.append(f"row count dropped from {len(previous)} to {len(new)}")
        for column in ("selic", "ipca_yoy", "desemprego_br"):
            had = column in previous.columns and previous[column].notna().any()
            has = column in new.columns and new[column].notna().any()
            if had and not has:
                warnings.append(f"{column} no longer available (BCB)")

    if errors:
        raise ValidationError("; ".join(errors))
    return warnings
