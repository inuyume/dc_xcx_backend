from __future__ import annotations

from flask import Flask

from .db import close_db, ensure_instance_folders, init_app as init_db_app, init_db
from .routes import bp


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(
        __name__,
        instance_relative_config=True,
        template_folder="templates",
        static_folder="static",
    )

    app.config.from_mapping(
        SECRET_KEY="xcx-dev-secret",
        DATABASE="data/xcx.sqlite3",
        QUESTIONS_PATH="../../dc_xcx/tk/questions.json",
        JSON_AS_ASCII=False,
    )

    if test_config is not None:
        app.config.update(test_config)

    ensure_instance_folders(app)
    init_db_app(app)
    app.teardown_appcontext(close_db)
    app.register_blueprint(bp)

    with app.app_context():
        init_db()

    @app.after_request
    def add_cors_headers(response):
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type"
        response.headers["Access-Control-Allow-Methods"] = "GET,POST,OPTIONS"
        return response

    return app
