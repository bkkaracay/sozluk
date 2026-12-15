#!/usr/bin/env python3
"""Entrypoint to run the Multilingual & Interactive Digital Dictionary server."""

from __future__ import annotations

from app import create_app
from app.config import Config

app = create_app()

if __name__ == "__main__":
    cfg = Config.from_env()
    app.run(
        host=cfg.APP_HOST,
        port=cfg.APP_PORT,
        debug=(cfg.FLASK_ENV == "development"),
    )
