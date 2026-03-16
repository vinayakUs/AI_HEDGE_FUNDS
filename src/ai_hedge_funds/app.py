from __future__ import annotations

from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix

from ai_hedge_funds.config import Settings
from ai_hedge_funds.web.routes import web_bp


def create_app() -> Flask:
    settings = Settings.from_env()

    app = Flask(__name__, template_folder="web/templates")
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1)
    app.config["APP_NAME"] = settings.app_name
    app.config["ENVIRONMENT"] = settings.app_env
    app.config["LOG_LEVEL"] = settings.log_level
    app.config["DATA_DIR"] = str(settings.data_dir)
    app.config["SECRET_KEY"] = settings.secret_key

    settings.ensure_directories()
    app.register_blueprint(web_bp, url_prefix="/api")

    return app
