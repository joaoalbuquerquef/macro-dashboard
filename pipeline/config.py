"""Pipeline settings and secret lookup."""

import os
from datetime import date

from dotenv import load_dotenv

load_dotenv()

# First year of history to fetch from every source.
START_YEAR = int(os.getenv("DATA_START_YEAR", "2021"))


def end_year() -> int:
    """Always the current year, so new data keeps arriving after a year change."""
    return date.today().year


def get_secret(name: str) -> str | None:
    """
    Return a secret by name, or None when it is missing or still a placeholder.

    Reads environment variables today. On another platform (e.g. a Key Vault
    in Microsoft Fabric) only this function needs to change.
    """
    value = os.getenv(name, "")
    if not value or value.startswith("your_"):
        return None
    return value
