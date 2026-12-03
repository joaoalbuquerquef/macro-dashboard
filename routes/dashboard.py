"""Pages: the dashboard itself and the health check."""

import json
import logging

from flask import Blueprint, jsonify, render_template

from services import charts
from services.commentary import MODEL as AI_MODEL
from services.data import load_master
from services.formatting import month_year
from services.stats import freshness, get_stats

logger = logging.getLogger(__name__)
bp = Blueprint("dashboard", __name__)


@bp.route("/")
def index():
    df = load_master()
    figures = {
        "rates":     charts.chart_rates(df),
        "inflation": charts.chart_inflation(df),
        "payrolls":  charts.chart_payrolls(df),
        "sector":    charts.chart_payrolls_sector(df),
        "selic":     charts.chart_selic(df),
    }
    return render_template(
        "index.html",
        charts={name: json.loads(fig.to_json()) for name, fig in figures.items()},
        stats=get_stats(df),
        last_updated=month_year(df["date"].max()),
        freshness=freshness(df),
        ai_model=AI_MODEL,
    )


@bp.route("/health")
def health():
    """Railway health check: no login, no internal details."""
    try:
        df = load_master()
        return jsonify({"status": "ok", "data_until": df["date"].max().strftime("%Y-%m-%d")}), 200
    except Exception:
        logger.exception("Health check could not read the master table")
        return jsonify({"status": "error"}), 503
