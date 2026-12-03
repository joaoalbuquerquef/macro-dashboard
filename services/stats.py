"""Headline indicators (cards) and data-freshness information."""

import os
from datetime import datetime

import pandas as pd

from services.data import collected_at
from services.formatting import MONTHS_SHORT, br_decimal, month_short

# Data is monthly and published with a 1–2 month lag; beyond this the page shows a warning.
STALE_AFTER_DAYS = int(os.getenv("STALE_AFTER_DAYS", "80"))

# Reference column for each source, used to know how recent each one is.
SOURCE_COLUMNS = [
    ("FRED", "Federal Reserve Bank of St. Louis", "FEDFUNDS"),
    ("BLS",  "Bureau of Labor Statistics",        "payrolls_total"),
    ("BCB",  "Banco Central do Brasil",           "selic"),
]


def freshness(df: pd.DataFrame, today: datetime | None = None,
              collected: datetime | None = None) -> dict:
    """Latest month per source, collection time and staleness warning.

    `collected` overrides the collection time (by default, when data/master.csv was written),
    for callers that read the master table from somewhere else, such as a Lakehouse.
    """
    today = pd.Timestamp(today or datetime.now()).normalize()
    sources = []
    for name, full_name, column in SOURCE_COLUMNS:
        dates = df.dropna(subset=[column])["date"] if column in df.columns else pd.Series(dtype="datetime64[ns]")
        if dates.empty:
            sources.append({"name": name, "full_name": full_name, "until": "sem dados", "stale": True})
            continue
        last = pd.Timestamp(dates.max())
        sources.append({
            "name": name,
            "full_name": full_name,
            "until": month_short(last),
            "stale": (today - last).days > STALE_AFTER_DAYS,
        })

    collected = collected or collected_at()
    return {
        "sources": sources,
        "collected_at": collected.strftime("%d/%m/%Y %H:%M") if collected else None,
        "stale": [s["name"] for s in sources if s["stale"]],
    }


def get_stats(df: pd.DataFrame) -> dict:
    def _last_two(col):
        """Return (curr, prev, prev_date) for the most recent two non-null rows."""
        s = df.dropna(subset=[col])
        if s.empty:
            return None, None, None
        curr = float(s.iloc[-1][col])
        if len(s) < 2:
            return curr, None, None
        return curr, float(s.iloc[-2][col]), pd.Timestamp(s.iloc[-2]["date"])

    def _delta(curr, prev, prev_ts, good="down", unit="pp"):
        """
        Format a period-over-period change as {"label": str, "cls": str}.

        good  — "down" = falling is an improvement (rates, unemployment, inflation)
                "up"   = rising is an improvement (payrolls)
        unit  — "pp" formats as percentage points; "k" formats as thousands
        """
        if curr is None or prev is None or prev_ts is None:
            return {"label": "—", "cls": "change-neutral"}

        ch    = curr - prev
        month = MONTHS_SHORT[prev_ts.month - 1]

        # Treat micro-changes as unchanged (< 0.005pp or < 500 jobs)
        neutral_threshold = 0.5 if unit == "k" else 0.005
        if abs(ch) < neutral_threshold:
            return {"label": f"→ estável vs {month}", "cls": "change-neutral"}

        arrow   = "↑" if ch > 0 else "↓"
        is_good = (ch < 0) if good == "down" else (ch > 0)

        if unit == "pp":
            label = f"{arrow} {abs(ch):.2f} p.p. vs {month}".replace(".", ",", 1)
        else:
            sign  = "+" if ch > 0 else ""
            label = f"{arrow} {sign}{ch:,.0f} mil vs {month}".replace(",", ".")

        return {"label": label, "cls": "change-pos" if is_good else "change-neg"}

    ff_c, ff_p, ff_pd = _last_two("FEDFUNDS")
    ur_c, ur_p, ur_pd = _last_two("UNRATE")
    cy_c, cy_p, cy_pd = _last_two("cpi_yoy")
    pt_c, pt_p, pt_pd = _last_two("payrolls_total")
    pp_c, pp_p, pp_pd = _last_two("payrolls_private")

    def _same_month_last_year(col):
        """(curr, value 12 months earlier, its date): for series without seasonal adjustment."""
        s = df.dropna(subset=[col])
        if s.empty:
            return None, None, None
        last = s.iloc[-1]
        target = pd.Timestamp(last["date"]) - pd.DateOffset(years=1)
        earlier = s[s["date"] == target]
        if earlier.empty:
            return float(last[col]), None, None
        return float(last[col]), float(earlier.iloc[0][col]), target

    def _delta_yoy(curr, prev, prev_ts):
        """Change against the same month a year earlier, labelled with month and year."""
        d = _delta(curr, prev, prev_ts, good="down", unit="pp")
        if prev_ts is not None:
            d["label"] = d["label"].replace(
                f"vs {MONTHS_SHORT[prev_ts.month - 1]}",
                f"vs {MONTHS_SHORT[prev_ts.month - 1]}/{prev_ts.year % 100:02d}")
        return d

    # Brazil stats — graceful fallback when BCB data is absent
    BCB_UNAVAILABLE = {"label": "Dados indisponíveis", "cls": "change-neutral"}
    has_selic    = "selic"    in df.columns and not df["selic"].isna().all()
    has_ipca_yoy = "ipca_yoy" in df.columns and not df["ipca_yoy"].isna().all()

    if has_selic:
        sl_c, sl_p, sl_pd = _last_two("selic")
        selic_val   = br_decimal(f"{sl_c:.2f}") + "% a.a." if sl_c is not None else "N/D"
        selic_delta = _delta(sl_c, sl_p, sl_pd, good="down", unit="pp")
    else:
        selic_val   = "Indisponível"
        selic_delta = BCB_UNAVAILABLE

    if has_ipca_yoy:
        iy_c, iy_p, iy_pd = _last_two("ipca_yoy")
        ipca_val   = br_decimal(f"{iy_c:.2f}%") if iy_c is not None else "N/D"
        ipca_delta = _delta(iy_c, iy_p, iy_pd, good="down", unit="pp")
    else:
        ipca_val   = "Indisponível"
        ipca_delta = BCB_UNAVAILABLE

    # PNAD Contínua: rolling quarter, not seasonally adjusted -> compare with a year earlier.
    if "desemprego_br" in df.columns and not df["desemprego_br"].isna().all():
        db_c, db_p, db_pd = _same_month_last_year("desemprego_br")
        desemprego_br_val   = br_decimal(f"{db_c:.1f}%")
        desemprego_br_delta = _delta_yoy(db_c, db_p, db_pd)
    else:
        desemprego_br_val   = "Indisponível"
        desemprego_br_delta = BCB_UNAVAILABLE

    return {
        "fed_funds":              br_decimal(f"{ff_c:.2f}%")   if ff_c is not None else "N/D",
        "fed_funds_delta":        _delta(ff_c, ff_p, ff_pd, good="down", unit="pp"),
        "unrate":                 br_decimal(f"{ur_c:.1f}%")   if ur_c is not None else "N/D",
        "unrate_delta":           _delta(ur_c, ur_p, ur_pd, good="down", unit="pp"),
        "cpi_yoy":                br_decimal(f"{cy_c:.2f}%")   if cy_c is not None else "N/D",
        "cpi_yoy_delta":          _delta(cy_c, cy_p, cy_pd, good="down", unit="pp"),
        "payrolls":               f"{pt_c:,.0f} mil".replace(",", ".")  if pt_c is not None else "N/D",
        "payrolls_delta":         _delta(pt_c, pt_p, pt_pd, good="up", unit="k"),
        "payrolls_private":       f"{pp_c:,.0f} mil".replace(",", ".")  if pp_c is not None else "N/D",
        "payrolls_private_delta": _delta(pp_c, pp_p, pp_pd, good="up", unit="k"),
        "selic":                  selic_val,
        "selic_delta":            selic_delta,
        "ipca_yoy":               ipca_val,
        "ipca_yoy_delta":         ipca_delta,
        "desemprego_br":          desemprego_br_val,
        "desemprego_br_delta":    desemprego_br_delta,
    }
