"""Member Workspace routes (`Çalışma Alanım`): Favorites, Notebooks, Flashcards, Suggestions."""

from __future__ import annotations

from flask import (
    Blueprint,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)

from app.auth import login_required
from app.repositories import user_repo

workspace_bp = Blueprint("workspace", __name__)


@workspace_bp.get("/calisma-alanim")
@login_required
def dashboard():
    user_id = int(g.current_user["kullanici_id"])
    active_tab = request.args.get("tab", "genel")
    prefill_word = (request.args.get("oneri_kelime") or "").strip()
    if prefill_word and active_tab == "genel":
        active_tab = "oneriler"

    favorites = user_repo.get_user_favorites(user_id, g.ui_dil_id)
    notebooks = user_repo.get_user_notebooks(user_id)
    flashcard_stats = user_repo.get_user_flashcard_stats(user_id)
    flashcards_list = user_repo.get_user_flashcards_list(user_id, g.ui_dil_id)
    suggestions = user_repo.get_user_suggestions(user_id, g.ui_dil_id)

    return render_template(
        "workspace/dashboard.html",
        active_tab=active_tab,
        favorites=favorites,
        notebooks=notebooks,
        flashcard_stats=flashcard_stats,
        flashcards_list=flashcards_list,
        suggestions=suggestions,
        prefill_word=prefill_word,
    )


@workspace_bp.post("/calisma-alanim/favori/<int:kelime_id>")
@login_required
def toggle_favorite_form(kelime_id: int):
    user_id = int(g.current_user["kullanici_id"])
    added = user_repo.toggle_favorite(user_id, kelime_id)
    flash("Kelime favorilerinize eklendi." if added else "Kelime favorilerinizden çıkarıldı.", "success")
    next_url = request.form.get("next")
    if next_url and next_url.startswith("/"):
        return redirect(next_url)
    return redirect(url_for("workspace.dashboard", tab="favoriler"))


@workspace_bp.post("/calisma-alanim/defter/olustur")
@login_required
def create_notebook():
    user_id = int(g.current_user["kullanici_id"])
    defter_adi = (request.form.get("defter_adi") or "").strip()
    aciklama = (request.form.get("aciklama") or "").strip()

    if not defter_adi:
        flash("Defter adı boş bırakılamaz.", "danger")
        return redirect(url_for("workspace.dashboard", tab="defterler"))

    defter_id = user_repo.create_notebook(user_id, defter_adi, aciklama)
    kelime_id = request.form.get("kelime_id", type=int)
    if kelime_id:
        user_repo.toggle_word_in_notebook(defter_id, user_id, kelime_id)
        flash(f"'{defter_adi}' defteri oluşturuldu ve kelime eklendi.", "success")
        return redirect(url_for("public.word_detail", kelime_id=kelime_id))

    flash(f"'{defter_adi}' kelime defteri oluşturuldu.", "success")
    return redirect(url_for("workspace.notebook_detail", defter_id=defter_id))


@workspace_bp.get("/calisma-alanim/defter/<int:defter_id>")
@login_required
def notebook_detail(defter_id: int):
    user_id = int(g.current_user["kullanici_id"])
    notebook = user_repo.get_notebook_detail(defter_id, user_id, g.ui_dil_id)
    if notebook is None:
        abort(404)
    return render_template("workspace/notebook_detail.html", notebook=notebook)


@workspace_bp.post("/calisma-alanim/defter/<int:defter_id>/guncelle")
@login_required
def update_notebook(defter_id: int):
    user_id = int(g.current_user["kullanici_id"])
    defter_adi = (request.form.get("defter_adi") or "").strip()
    aciklama = (request.form.get("aciklama") or "").strip()
    if not defter_adi:
        flash("Defter adı boş bırakılamaz.", "danger")
        return redirect(url_for("workspace.notebook_detail", defter_id=defter_id))

    ok = user_repo.update_notebook(defter_id, user_id, defter_adi, aciklama)
    if not ok:
        abort(404)
    flash("Kelime defteri güncellendi.", "success")
    return redirect(url_for("workspace.notebook_detail", defter_id=defter_id))


@workspace_bp.post("/calisma-alanim/defter/<int:defter_id>/sil")
@login_required
def delete_notebook(defter_id: int):
    user_id = int(g.current_user["kullanici_id"])
    ok = user_repo.delete_notebook(defter_id, user_id)
    if not ok:
        abort(404)
    flash("Kelime defteri silindi (sözlükteki kelimeler korundu).", "info")
    return redirect(url_for("workspace.dashboard", tab="defterler"))


@workspace_bp.post("/calisma-alanim/defter/<int:defter_id>/kelime-cikar/<int:kelime_id>")
@login_required
def remove_notebook_word(defter_id: int, kelime_id: int):
    user_id = int(g.current_user["kullanici_id"])
    user_repo.remove_word_from_notebook(defter_id, user_id, kelime_id)
    flash("Kelime defterden çıkarıldı.", "info")
    return redirect(url_for("workspace.notebook_detail", defter_id=defter_id))


@workspace_bp.get("/calisma-kartlari")
@login_required
def flashcards_study():
    user_id = int(g.current_user["kullanici_id"])
    mode = request.args.get("mode", "due")
    if mode not in {"due", "all"}:
        mode = "due"
    defter_id = request.args.get("defter_id", type=int)

    notebook = None
    if defter_id:
        notebook = user_repo.get_notebook_detail(defter_id, user_id, g.ui_dil_id)
        if notebook is None:
            abort(404)

    deck = user_repo.get_flashcard_study_deck(
        user_id, g.ui_dil_id, mode=mode, defter_id=defter_id
    )
    stats = user_repo.get_user_flashcard_stats(user_id)

    return render_template(
        "workspace/flashcards.html",
        deck=deck,
        stats=stats,
        mode=mode,
        notebook=notebook,
    )


@workspace_bp.post("/calisma-alanim/kart-ekle/<int:kelime_id>")
@login_required
def add_flashcard_form(kelime_id: int):
    user_id = int(g.current_user["kullanici_id"])
    created = user_repo.ensure_flashcard(user_id, kelime_id)
    flash(
        "Kelime çalışma kartlarınıza eklendi."
        if created
        else "Bu kelime zaten çalışma kartlarınızda yer alıyor.",
        "success" if created else "info",
    )
    next_url = request.form.get("next")
    if next_url and next_url.startswith("/"):
        return redirect(next_url)
    return redirect(url_for("public.word_detail", kelime_id=kelime_id))


@workspace_bp.post("/calisma-alanim/kart-sil/<int:kelime_id>")
@login_required
def remove_flashcard_form(kelime_id: int):
    user_id = int(g.current_user["kullanici_id"])
    user_repo.remove_flashcard(user_id, kelime_id)
    flash("Kelime çalışma kartlarından çıkarıldı.", "info")
    return redirect(url_for("workspace.dashboard", tab="kartlar"))


@workspace_bp.post("/calisma-alanim/oneri-gonder")
@login_required
def submit_suggestion():
    user_id = int(g.current_user["kullanici_id"])
    dil_id = request.form.get("dil_id", type=int)
    onerilen_kelime = (request.form.get("onerilen_kelime") or "").strip()
    onerilen_anlam = (request.form.get("onerilen_anlam") or "").strip()

    if not dil_id or not onerilen_kelime or not onerilen_anlam:
        flash("Lütfen dil, önerilen kelime ve anlam alanlarının tamamını doldurun.", "danger")
        return redirect(url_for("workspace.dashboard", tab="oneriler"))

    user_repo.create_suggestion(user_id, dil_id, onerilen_kelime, onerilen_anlam)
    flash(f"'{onerilen_kelime}' kelime öneriniz editör onay kuyruğuna iletildi.", "success")
    return redirect(url_for("workspace.dashboard", tab="oneriler"))
