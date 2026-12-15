"""Lightweight JSON REST endpoints for live search autocomplete and interactive study actions."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from app.auth import login_required
from app.repositories import dictionary_repo, user_repo

api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.get("/search/autocomplete")
def search_autocomplete():
    q = (request.args.get("q") or "").strip()
    source_dil_id = request.args.get("dil_id", type=int)
    target_dil_id = request.args.get("hedef_dil_id", type=int) or g.get("search_hedef_dil_id") or g.ui_dil_id
    items = dictionary_repo.autocomplete_words(
        q=q,
        ui_dil_id=g.ui_dil_id,
        source_dil_id=source_dil_id,
        target_dil_id=target_dil_id,
        limit=8,
    )
    return jsonify({"ok": True, "items": items, "hedef_dil_id": target_dil_id})


@api_bp.post("/favorites/toggle")
@login_required
def api_toggle_favorite():
    payload = request.get_json(silent=True) or {}
    kelime_id = payload.get("kelime_id") or request.form.get("kelime_id", type=int)
    if not kelime_id:
        return jsonify({"ok": False, "error": "kelime_id gerekli."}), 400
    is_fav = user_repo.toggle_favorite(int(g.current_user["kullanici_id"]), int(kelime_id))
    return jsonify({"ok": True, "is_favorite": is_fav})


@api_bp.post("/notebooks/toggle-word")
@login_required
def api_toggle_notebook_word():
    payload = request.get_json(silent=True) or {}
    defter_id = payload.get("defter_id") or request.form.get("defter_id", type=int)
    kelime_id = payload.get("kelime_id") or request.form.get("kelime_id", type=int)
    if not defter_id or not kelime_id:
        return jsonify({"ok": False, "error": "defter_id ve kelime_id gerekli."}), 400
    try:
        in_notebook = user_repo.toggle_word_in_notebook(
            int(defter_id), int(g.current_user["kullanici_id"]), int(kelime_id)
        )
    except PermissionError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 403
    return jsonify({"ok": True, "in_notebook": in_notebook, "defter_id": int(defter_id)})


@api_bp.post("/flashcards/add")
@login_required
def api_add_flashcard():
    payload = request.get_json(silent=True) or {}
    kelime_id = payload.get("kelime_id") or request.form.get("kelime_id", type=int)
    if not kelime_id:
        return jsonify({"ok": False, "error": "kelime_id gerekli."}), 400
    created = user_repo.ensure_flashcard(int(g.current_user["kullanici_id"]), int(kelime_id))
    return jsonify({"ok": True, "created": created})


@api_bp.post("/flashcards/review")
@login_required
def api_review_flashcard():
    payload = request.get_json(silent=True) or {}
    kelime_id = payload.get("kelime_id")
    is_correct = payload.get("is_correct")
    if kelime_id is None or is_correct is None:
        return jsonify({"ok": False, "error": "kelime_id ve is_correct alanları zorunludur."}), 400

    result = user_repo.record_flashcard_review(
        int(g.current_user["kullanici_id"]),
        int(kelime_id),
        bool(is_correct),
    )
    stats = user_repo.get_user_flashcard_stats(int(g.current_user["kullanici_id"]))
    return jsonify({"ok": True, "review": result, "stats": stats})
