import logging
import os
import sys
import time

from flask import Flask, g, request

from . import db
from .routes import bp

APP_VERSION = os.getenv("APP_VERSION", "1.0.0")


def _setup_logging() -> None:
    level = os.getenv("LOG_LEVEL", "INFO").upper()
    logging.basicConfig(
        stream=sys.stdout,  # docker logs арқылы оқу үшін stdout-қа жазамыз
        level=level,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )


def create_app(config: dict | None = None) -> Flask:
    _setup_logging()
    app = Flask(__name__)
    app.json.ensure_ascii = False  # қазақша мәтін \uXXXX болмай шығуы үшін
    app.config["DATABASE_URL"] = db.database_url_from_env()
    app.config["APP_VERSION"] = APP_VERSION
    app.config["STARTED_AT"] = time.time()
    if config:
        app.config.update(config)

    db.init_sqlite(app.config["DATABASE_URL"])
    app.teardown_appcontext(db.close_db)
    app.register_blueprint(bp)

    log = logging.getLogger("courier.http")

    @app.before_request
    def _start_timer():
        g.t0 = time.perf_counter()

    @app.after_request
    def _log_request(response):
        ms = (time.perf_counter() - g.get("t0", time.perf_counter())) * 1000
        level = logging.ERROR if response.status_code >= 500 else (
            logging.WARNING if response.status_code >= 400 else logging.INFO
        )
        log.log(level, "%s %s -> %s (%.1f ms)",
                request.method, request.path, response.status_code, ms)
        return response

    return app
