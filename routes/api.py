"""JSON API: raw data, data refresh and AI commentary."""

import logging

from flask import Blueprint, jsonify

from auth import COMMENTARY_RATE_LIMIT, REFRESH_RATE_LIMIT, admin_required, limiter
from services import commentary
from services.data import load_master
from services.refresh import RefreshJob

logger = logging.getLogger(__name__)
bp = Blueprint("api", __name__, url_prefix="/api")

# Fresh data makes the cached commentary obsolete.
refresh_job = RefreshJob(on_success=commentary.cache.clear)


@bp.route("/data")
def data():
    df = load_master()
    df["date"] = df["date"].dt.strftime("%Y-%m-%d")
    return jsonify(df.astype(object).where(df.notna(), None).to_dict(orient="records"))


@bp.route("/refresh", methods=["POST"])
@admin_required
@limiter.limit(REFRESH_RATE_LIMIT)
def refresh():
    """Start the pipeline in the background (non-blocking)."""
    if not refresh_job.start():
        return jsonify({"status": "running", "step": refresh_job.current_step()}), 409
    return jsonify({"status": "started"}), 202


@bp.route("/refresh/status")
def refresh_status():
    return jsonify(refresh_job.status())


def _commentary_was_generated(response) -> bool:
    """Only count a real model call against the rate limit (cache hits are free)."""
    body = response.get_json(silent=True) or {}
    return response.status_code == 200 and not body.get("cached")


@bp.route("/commentary", methods=["POST"])
@limiter.limit(COMMENTARY_RATE_LIMIT, deduct_when=_commentary_was_generated)
def generate_commentary():
    try:
        result = commentary.cache.get_or_generate(load_master())
    except commentary.CommentaryUnavailable as exc:
        logger.error("Commentary unavailable: %s", exc)
        return jsonify({"error": "O comentário está indisponível no momento."}), 503
    except commentary.CommentaryFailed:
        return jsonify({"error": "Não foi possível gerar o comentário agora. Tente de novo em alguns minutos."}), 502

    return jsonify({
        "commentary":   result["text"],
        "generated_at": result["generated_at"].isoformat(),
        "cached":       result["cached"],
        "model":        result["model"],
    })
