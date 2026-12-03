"""
Macro dashboard — Flask entry point.

Layout:
  pipeline/   data collection (FRED, BLS, BCB), validation and storage; no Flask dependency
  services/   indicators, charts, AI commentary and background refresh
  prompts/    prompt sent to the model
  routes/     HTTP routes (pages and JSON API)
  auth.py     login, roles, CSRF and rate limits
"""

import logging
import os
import sys

from dotenv import load_dotenv
from flask import Flask

load_dotenv()

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    stream=sys.stdout,
)

from auth import init_auth  # noqa: E402  (logging must be configured first)
from routes import register_routes  # noqa: E402
from routes.api import refresh_job  # noqa: E402


def create_app() -> Flask:
    app = Flask(__name__)
    init_auth(app, "Painel Macro")
    register_routes(app)
    return app


app = create_app()

# On Railway the container starts with the master.csv from the last deploy: refresh in the background.
if os.getenv("RAILWAY_ENVIRONMENT") and os.getenv("AUTO_REFRESH", "1") == "1":
    refresh_job.start()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
