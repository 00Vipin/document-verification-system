"""Application factory."""
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from flask import Flask, redirect, render_template, url_for

from config import Config, load_secret_key
from . import db, security


def create_app(overrides: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    app.config.update(overrides or {})
    if not app.config.get("SECRET_KEY"):
        app.config["SECRET_KEY"] = load_secret_key()

    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    _configure_logging(app)
    db.init_app(app)
    security.init_app(app)

    from .blueprints import admin, auth, dashboard, documents
    for module in (auth, documents, dashboard, admin):
        app.register_blueprint(module.bp)

    app.add_url_rule("/", "index", lambda: redirect(url_for("dashboard.home")))
    app.add_template_filter(_human_size, "filesize")
    _register_error_pages(app)

    with app.app_context():
        db.init_db()
    return app


def _human_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.2f} MB"


def _configure_logging(app: Flask) -> None:
    handler = RotatingFileHandler(app.config["LOG_FILE"], maxBytes=1_000_000, backupCount=3)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s"))
    logger = logging.getLogger("app")
    for old in list(logger.handlers):
        logger.removeHandler(old)
        old.close()
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


def _register_error_pages(app: Flask) -> None:
    messages = {
        400: "The request was invalid or the form expired. Go back, refresh and try again.",
        403: "You do not have permission to view this page.",
        404: "The page or document was not found.",
        413: "The file is too large.",
        500: "Something went wrong. The error has been logged.",
    }

    def handler(error):
        code = getattr(error, "code", 500)
        if code == 500:
            logging.getLogger("app").error("Server error: %s", error)
        return render_template("error.html", code=code, message=messages.get(code, "Error")), code

    for code in messages:
        app.register_error_handler(code, handler)
