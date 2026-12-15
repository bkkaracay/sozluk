"""Public dictionary routes: Discovery Home, Smart Search, Categories, Word Detail, Language Switch."""

from __future__ import annotations

from flask import (
    Blueprint,
    abort,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from app.repositories import core_repo, dictionary_repo, user_repo

public_bp = Blueprint("public", __name__)


def _safe_redirect_target(target: str | None) -> str:
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return url_for("public.home")


@public_bp.get("/")
def home():
    wotd_list = dictionary_repo.get_words_of_the_day(g.ui_dil_id)
    categories = core_repo.get_categories(g.ui_dil_id)
    featured_words = dictionary_repo.get_featured_words(g.ui_dil_id, limit=8)
    return render_template(
        "public/home.html",
        wotd_list=wotd_list,
        categories=categories,
        featured_words=featured_words,
    )


@public_bp.get("/ara")
def search():
    q = (request.args.get("q") or "").strip()
    source_dil_id = request.args.get("dil_id", type=int)
    target_dil_id = request.args.get("hedef_dil_id", type=int) or g.search_hedef_dil_id
    tur_id = request.args.get("tur_id", type=int)
    kategori_id = request.args.get("kategori_id", type=int)

    results = dictionary_repo.search_words(
        q=q,
        ui_dil_id=g.ui_dil_id,
        source_dil_id=source_dil_id,
        target_dil_id=target_dil_id,
        tur_id=tur_id,
        kategori_id=kategori_id,
        limit=60,
    )
    parts_of_speech = core_repo.get_parts_of_speech(g.ui_dil_id)
    categories = core_repo.get_categories(g.ui_dil_id)

    return render_template(
        "public/search.html",
        q=q,
        selected_dil_id=source_dil_id,
        selected_hedef_dil_id=target_dil_id,
        selected_tur_id=tur_id,
        selected_kategori_id=kategori_id,
        results=results,
        parts_of_speech=parts_of_speech,
        categories=categories,
    )


@public_bp.get("/kategoriler")
def categories_index():
    categories = core_repo.get_categories(g.ui_dil_id)
    return render_template("public/categories.html", categories=categories)


@public_bp.get("/kategori/<string:kategori_kodu>")
def category_detail(kategori_kodu: str):
    category = core_repo.get_category_by_code(kategori_kodu, g.ui_dil_id)
    if category is None:
        abort(404)
    words = dictionary_repo.search_words(
        q="",
        ui_dil_id=g.ui_dil_id,
        target_dil_id=g.search_hedef_dil_id,
        kategori_id=category["kategori_id"],
        limit=80,
    )
    return render_template(
        "public/category_detail.html",
        category=category,
        words=words,
    )


@public_bp.get("/kelime/<int:kelime_id>")
def word_detail(kelime_id: int):
    user_id = g.current_user["kullanici_id"] if g.current_user else None
    target_dil_id = request.args.get("hedef_dil_id", type=int) or g.search_hedef_dil_id
    word = dictionary_repo.get_word_detail(
        kelime_id,
        g.ui_dil_id,
        user_id=user_id,
        target_dil_id=target_dil_id,
    )
    if word is None:
        abort(404)

    user_notebooks = []
    if user_id is not None:
        user_notebooks = user_repo.get_user_notebooks(user_id)

    return render_template(
        "public/word_detail.html",
        word=word,
        user_notebooks=user_notebooks,
        selected_dil_id=word["dil_id"],
        selected_hedef_dil_id=target_dil_id,
    )


@public_bp.post("/dil-degistir")
def switch_language():
    dil_id = request.form.get("dil_id", type=int)
    next_url = _safe_redirect_target(request.form.get("next") or request.referrer)
    if dil_id:
        lang = core_repo.get_language_by_id(dil_id, g.ui_dil_id)
        if lang is not None:
            session["ui_dil_id"] = int(lang["dil_id"])
            session["ui_dil_kodu"] = str(lang["dil_kodu"])
            session["search_hedef_dil_id"] = int(lang["dil_id"])
    return redirect(next_url)


@public_bp.get("/dil/<string:dil_kodu>")
def switch_language_get(dil_kodu: str):
    lang = core_repo.get_language_by_code(dil_kodu)
    if lang is not None:
        session["ui_dil_id"] = int(lang["dil_id"])
        session["ui_dil_kodu"] = str(lang["dil_kodu"])
        session["search_hedef_dil_id"] = int(lang["dil_id"])
    return redirect(_safe_redirect_target(request.args.get("next")))
