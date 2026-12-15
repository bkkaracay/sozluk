"""Authentication, password hashing, CSRF protection, and role decorators."""

from __future__ import annotations

import secrets
from functools import wraps
from typing import Any, Callable

from flask import abort, flash, g, jsonify, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using PBKDF2-SHA256."""
    return generate_password_hash(plain_password, method="pbkdf2:sha256")


def verify_password(stored_hash: str, plain_password: str) -> bool:
    """Verify a plaintext password against a Werkzeug hash."""
    if not stored_hash or not plain_password:
        return False
    try:
        return check_password_hash(stored_hash, plain_password)
    except ValueError:
        return False


def generate_csrf_token() -> str:
    """Return or create a session-scoped CSRF token."""
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_hex(24)
    return session["_csrf_token"]


def validate_csrf() -> None:
    """Validate CSRF token on state-changing requests."""
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        expected = session.get("_csrf_token")
        provided = (
            request.form.get("csrf_token")
            or request.headers.get("X-CSRF-Token")
            or (request.get_json(silent=True) or {}).get("csrf_token")
        )
        if not expected or not provided or not secrets.compare_digest(str(expected), str(provided)):
            if request.path.startswith("/api/"):
                abort(jsonify({"ok": False, "error": "CSRF doğrulaması başarısız."}), 400)
            abort(400, description="Geçersiz güvenlik anahtarı (CSRF). Lütfen sayfayı yenileyin.")


def login_required(view: Callable[..., Any]) -> Callable[..., Any]:
    """Require an authenticated user session."""

    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        if g.get("current_user") is None:
            if request.path.startswith("/api/"):
                return jsonify({"ok": False, "error": "Oturum açmanız gerekiyor."}), 401
            flash(g.t("auth_login_required"), "warning")
            return redirect(url_for("auth.login", next=request.full_path))
        return view(*args, **kwargs)

    return wrapped


def editor_required(view: Callable[..., Any]) -> Callable[..., Any]:
    """Require an authenticated user with the EDITOR role."""

    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        user = g.get("current_user")
        if user is None:
            if request.path.startswith("/api/"):
                return jsonify({"ok": False, "error": "Oturum açmanız gerekiyor."}), 401
            flash(g.t("auth_login_required"), "warning")
            return redirect(url_for("auth.login", next=request.full_path))
        if user.get("rol") != "EDITOR":
            if request.path.startswith("/api/"):
                return jsonify({"ok": False, "error": "Editör yetkisi gerekiyor."}), 403
            abort(403)
        return view(*args, **kwargs)

    return wrapped
