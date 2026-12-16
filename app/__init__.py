"""Flask application factory for Çok Dilli ve Etkileşimli Dijital Sözlük Sistemi."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable

from dotenv import load_dotenv
from flask import Flask, g, render_template, request, session

from app.auth import generate_csrf_token, validate_csrf
from app.config import Config
from app.db import DatabaseConnectionError, init_db_app
from app.i18n import translate_ui
from app.repositories import core_repo, user_repo


def _format_dt(value: Any, include_time: bool = False) -> str:
    if value is None:
        return "—"
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M") if include_time else value.strftime("%Y-%m-%d")
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d")
    text = str(value)
    return text[:16].replace("T", " ") if include_time else text[:10]


def create_app(
    config_override: dict[str, Any] | None = None,
    db_connection_factory: Callable[[], Any] | None = None,
) -> Flask:
    root_dir = Path(__file__).resolve().parent.parent
    load_dotenv(root_dir / ".env")

    cfg = Config.from_env()
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )
    app.secret_key = cfg.SECRET_KEY
    app.config["SESSION_COOKIE_HTTPONLY"] = cfg.SESSION_COOKIE_HTTPONLY
    app.config["SESSION_COOKIE_SAMESITE"] = cfg.SESSION_COOKIE_SAMESITE
    app.config["MSSQL_SERVER"] = cfg.MSSQL_SERVER
    app.config["MSSQL_DATABASE"] = cfg.MSSQL_DATABASE
    app.config["RESOLVED_MSSQL_CONNECTION_STRING"] = cfg.build_connection_string()

    if config_override:
        app.config.update(config_override)

    if db_connection_factory is not None:
        app.extensions["db_connection_factory"] = db_connection_factory

    init_db_app(app)

    # Jinja2 filters
    app.jinja_env.filters["fmt_date"] = lambda v: _format_dt(v, include_time=False)
    app.jinja_env.filters["fmt_datetime"] = lambda v: _format_dt(v, include_time=True)

    @app.before_request
    def load_request_context() -> None:
        if request.endpoint == "static":
            return

        validate_csrf()

        # Default fallback context before DB queries run
        g.current_user = None
        g.ui_dil_id = int(session.get("ui_dil_id", 1))
        g.ui_dil_kodu = str(session.get("ui_dil_kodu", "tr"))
        g.languages = []
        g.t = lambda key: translate_ui(g.ui_dil_kodu, key)

        user_id = session.get("user_id")
        if user_id is not None:
            user = user_repo.get_user_by_id(int(user_id))
            if user is None:
                session.pop("user_id", None)
            else:
                g.current_user = user

        langs = core_repo.get_all_languages(g.ui_dil_id)
        if langs:
            matched = next((l for l in langs if l["dil_id"] == g.ui_dil_id), None)
            if matched is None:
                matched = langs[0]
                g.ui_dil_id = int(matched["dil_id"])
                session["ui_dil_id"] = g.ui_dil_id
            g.ui_dil_kodu = str(matched["dil_kodu"])
            session["ui_dil_kodu"] = g.ui_dil_kodu
            g.languages = core_repo.get_all_languages(g.ui_dil_id)

        g.t = lambda key: translate_ui(g.ui_dil_kodu, key)
        req_hedef = request.args.get("hedef_dil_id", type=int)
        if req_hedef:
            session["search_hedef_dil_id"] = req_hedef
        g.search_hedef_dil_id = int(session.get("search_hedef_dil_id") or g.ui_dil_id)

        req_kaynak = request.args.get("dil_id", type=int)
        if req_kaynak:
            session["search_source_dil_id"] = req_kaynak
        default_source = 2 if g.search_hedef_dil_id == 1 else 1
        g.search_source_dil_id = int(session.get("search_source_dil_id") or default_source)
        if g.search_source_dil_id == g.search_hedef_dil_id:
            g.search_source_dil_id = 2 if g.search_hedef_dil_id == 1 else 1

    @app.context_processor
    def inject_template_globals() -> dict[str, Any]:
        return {
            "csrf_token": generate_csrf_token,
            "current_user": g.get("current_user"),
            "languages": g.get("languages", []),
            "ui_dil_id": g.get("ui_dil_id", 1),
            "ui_dil_kodu": g.get("ui_dil_kodu", "tr"),
            "search_source_dil_id": g.get("search_source_dil_id", 2),
            "search_hedef_dil_id": g.get("search_hedef_dil_id", g.get("ui_dil_id", 1)),
            "t": g.get("t", lambda k: translate_ui("tr", k)),
        }

    # Register Blueprints
    from app.routes.api import api_bp
    from app.routes.auth import auth_bp
    from app.routes.editor import editor_bp
    from app.routes.public import public_bp
    from app.routes.workspace import workspace_bp

    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(workspace_bp)
    app.register_blueprint(editor_bp)
    app.register_blueprint(api_bp)

    # Error Handlers
    @app.errorhandler(DatabaseConnectionError)
    def handle_db_error(err: DatabaseConnectionError):
        return (
            render_template(
                "public/error.html",
                code=503,
                title="MSSQL Veritabanı Bağlantısı Kurulamadı",
                message=str(err),
                show_db_help=True,
            ),
            503,
        )

    @app.errorhandler(403)
    def handle_forbidden(_err):
        return (
            render_template(
                "public/error.html",
                code=403,
                title="Erişim Yetkisi Gerekli (403)",
                message="Bu sayfaya yalnızca EDITOR rolüne sahip kullanıcılar erişebilir.",
                show_db_help=False,
            ),
            403,
        )

    @app.errorhandler(404)
    def handle_not_found(_err):
        return (
            render_template(
                "public/error.html",
                code=404,
                title="Sayfa veya Kayıt Bulunamadı (404)",
                message="Aradığınız sözlük kaydı silinmiş veya adres yanlış yazılmış olabilir.",
                show_db_help=False,
            ),
            404,
        )

    @app.errorhandler(400)
    def handle_bad_request(err):
        return (
            render_template(
                "public/error.html",
                code=400,
                title="Geçersiz İstek (400)",
                message=getattr(err, "description", "İstek doğrulanamadı."),
                show_db_help=False,
            ),
            400,
        )

    return app
