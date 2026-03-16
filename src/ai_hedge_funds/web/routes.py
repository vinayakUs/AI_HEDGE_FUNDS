from __future__ import annotations

from flask import Blueprint, current_app, jsonify

web_bp = Blueprint("web", __name__)


@web_bp.get("/")
def index():
    return jsonify(
        {
            "message": "AI Hedge Funds backend is running.",
            "app_name": current_app.config["APP_NAME"],
            "environment": current_app.config["ENVIRONMENT"],
            "data_dir": current_app.config["DATA_DIR"],
            "frontend": "Run the Angular UI from the frontend/ directory.",
        }
    )


@web_bp.get("/health")
def health():
    return jsonify(
        {
            "status": "ok",
            "app_name": current_app.config["APP_NAME"],
            "environment": current_app.config["ENVIRONMENT"],
        }
    )
