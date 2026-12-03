"""HTTP routes, split by area. register_routes() attaches all blueprints to the app."""

from routes.api import bp as api_bp
from routes.dashboard import bp as dashboard_bp


def register_routes(app) -> None:
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(api_bp)
