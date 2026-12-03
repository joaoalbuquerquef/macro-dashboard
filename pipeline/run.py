"""Runs the whole pipeline: fetch → build → validate → save."""

import logging
from collections.abc import Callable

import pandas as pd

from pipeline.sources import bcb, bls, fred
from pipeline.storage import CsvStore, Store
from pipeline.transform import BCB_COLUMNS, build_master
from pipeline.validate import validate_master

logger = logging.getLogger(__name__)

# (module, user-facing progress label, required)
STEPS = [
    (fred, "Buscando dados do FRED…", True),
    (bls,  "Buscando dados do BLS…",  True),
    (bcb,  "Buscando dados do BCB…",  False),
]


class PipelineError(RuntimeError):
    """A required step failed; `step` is a user-facing label."""

    def __init__(self, step: str, cause: Exception):
        super().__init__(f"{step}: {cause}")
        self.step = step
        self.cause = cause


def run_pipeline(store: Store | None = None,
                 on_step: Callable[[str], None] | None = None,
                 sources: list | None = None) -> pd.DataFrame:
    """
    Fetch all sources and replace the master table. Returns the new master table.

    `sources` replaces the public-API modules, e.g. with LakehouseSource objects
    (see pipeline.sources.lakehouse). Each needs NAME ("FRED", "BLS" or "BCB") and fetch().
    """
    store = store or CsvStore()
    report = on_step or (lambda label: None)
    raw: dict[str, pd.DataFrame | None] = {"BCB": None}

    steps = STEPS
    if sources is not None:
        required = {"FRED": True, "BLS": True, "BCB": False}
        steps = [(s, f"Lendo {s.NAME} do Lakehouse…", required.get(s.NAME, False)) for s in sources]
        missing = {"FRED", "BLS"} - {s.NAME for s in sources}
        if missing:
            raise ValueError(f"sources must include {sorted(missing)}")

    for source, label, required in steps:
        report(label)
        try:
            raw[source.NAME] = source.fetch()
        except Exception as exc:
            if required:
                raise PipelineError(f"Falha ao obter dados do {source.NAME}", exc) from exc
            logger.warning("Optional source %s failed, continuing without it: %s", source.NAME, exc)
            raw[source.NAME] = None

    previous = store.read_master()
    bcb_data = raw["BCB"]
    if bcb_data is None and previous is not None:
        # Keep the last known Brazil series instead of dropping them from the dashboard.
        kept = [c for c in BCB_COLUMNS if c in previous.columns]
        if kept:
            bcb_data = previous[["date", *kept]].dropna(how="all", subset=kept)
            logger.warning("Using previous BCB data (through %s)", bcb_data["date"].max().date())

    report("Reconstruindo a base…")
    try:
        master = build_master(raw["FRED"], raw["BLS"], bcb_data)
        warnings = validate_master(master, previous)
    except Exception as exc:
        raise PipelineError("Dados novos reprovados na validação", exc) from exc
    for warning in warnings:
        logger.warning("Validation warning: %s", warning)

    for name, df in raw.items():
        if df is not None:
            store.write_raw(name, df)
    store.write_master(master)
    logger.info("Master table saved: %d rows, latest month %s", len(master), master["date"].max().date())
    return master
