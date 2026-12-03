"""Runs the data pipeline in a background thread and tracks its progress for the UI."""

import logging
import threading
from collections.abc import Callable
from datetime import datetime

from pipeline import PipelineError, run_pipeline
from services.data import store
from services.formatting import month_year

logger = logging.getLogger(__name__)

GENERIC_ERROR = "Não foi possível atualizar os dados. Os detalhes estão nos logs do servidor."


class RefreshJob:
    def __init__(self, on_success: Callable[[], None] | None = None):
        self._lock = threading.Lock()
        self._on_success = on_success or (lambda: None)
        self._state = {
            "status": "idle",   # idle | running | done | error
            "step": "",
            "started_at": None,
            "finished_at": None,
            "last_updated": None,
            "error": None,
        }

    def status(self) -> dict:
        with self._lock:
            state = dict(self._state)
        for key in ("started_at", "finished_at"):
            if state[key] is not None:
                state[key] = state[key].isoformat()
        return state

    def start(self) -> bool:
        """Start a refresh; returns False if one is already running."""
        with self._lock:
            if self._state["status"] == "running":
                return False
            self._state.update(status="running", step="Iniciando…", started_at=datetime.now(),
                               finished_at=None, last_updated=None, error=None)
        threading.Thread(target=self._run, daemon=True, name="refresh").start()
        return True

    def current_step(self) -> str:
        with self._lock:
            return self._state["step"]

    def _set_step(self, label: str) -> None:
        with self._lock:
            self._state["step"] = label

    def _run(self) -> None:
        logger.info("Refresh started")
        try:
            master = run_pipeline(store=store, on_step=self._set_step)
        except PipelineError as exc:
            logger.error("Refresh failed at '%s'", exc.step, exc_info=exc.cause)
            self._finish("error", exc.step, error=GENERIC_ERROR)
            return
        except Exception:
            logger.exception("Unexpected error during refresh")
            self._finish("error", "Falha inesperada", error=GENERIC_ERROR)
            return

        self._on_success()
        logger.info("Refresh finished; data through %s", master["date"].max().date())
        self._finish("done", "Concluído", last_updated=month_year(master["date"].max()))

    def _finish(self, status: str, step: str, **extra) -> None:
        with self._lock:
            self._state.update(status=status, step=step, finished_at=datetime.now(), **extra)
