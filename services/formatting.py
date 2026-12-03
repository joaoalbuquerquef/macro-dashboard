"""Brazilian-Portuguese formatting helpers for numbers and dates shown in the UI."""

import pandas as pd

MONTHS = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
          "agosto", "setembro", "outubro", "novembro", "dezembro"]
MONTHS_SHORT = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def br_decimal(text: str) -> str:
    """Swap the decimal point for a comma: '4.25%' -> '4,25%'."""
    return text.replace(".", ",")


def month_year(ts) -> str:
    """'setembro de 2026'."""
    ts = pd.Timestamp(ts)
    return f"{MONTHS[ts.month - 1]} de {ts.year}"


def month_short(ts) -> str:
    """'set/2026'."""
    ts = pd.Timestamp(ts)
    return f"{MONTHS_SHORT[ts.month - 1]}/{ts.year}"
