"""Editor Panel routes (`Editör Paneli` — restricted to `EDITOR` role)."""

from __future__ import annotations

from datetime import date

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

from app.auth import editor_required
from app.repositories import core_repo, dictionary_repo, editor_repo

editor_bp = Blueprint("editor", __name__, url_prefix="/editor")


@editor_bp.get("")
@editor_bp.get("/")
@editor_required
def dashboard():
    durum = request.args.get("durum", "").strip().upper() or None
    stats = editor_repo.get_editor_dashboard_stats()
    suggestions = editor_repo.list_suggestions(durum_filter=durum, ui_dil_id=g.ui_dil_id)
    parts_of_speech = core_repo.get_parts_of_speech(g.ui_dil_id)
    categories = core_repo.get_categories(g.ui_dil_id)

    return render_template(
        "editor/dashboard.html",
        stats=stats,
        suggestions=suggestions,
        selected_durum=durum or "",
        parts_of_speech=parts_of_speech,
        categories=categories,
    )


@editor_bp.post("/oneri/<int:oneri_id>/durum")
@editor_required
def moderate_suggestion(oneri_id: int):
    durum = (request.form.get("durum") or "").strip().upper()
    try:
        editor_repo.update_suggestion_status(oneri_id, durum)
        flash(f"Öneri #{oneri_id} durumu '{durum}' olarak güncellendi.", "success")
    except ValueError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("editor.dashboard"))


@editor_bp.post("/oneri/<int:oneri_id>/yayinla")
@editor_required
def publish_suggestion(oneri_id: int):
    suggestion = editor_repo.get_suggestion_by_id(oneri_id)
    if suggestion is None:
        abort(404)

    dil_id = request.form.get("dil_id", type=int) or suggestion["dil_id"]
    kelime_metni = (request.form.get("kelime_metni") or suggestion["onerilen_kelime"]).strip()
    okunus_ipa = (request.form.get("okunus_ipa") or "").strip()
    tur_id = request.form.get("tur_id", type=int) or 1
    siklik = (request.form.get("kullanim_sikligi_kodu") or "YAYGIN").strip()
    tanim_dil_id = request.form.get("tanim_dil_id", type=int) or g.ui_dil_id
    tanim_metni = (request.form.get("tanim_metni") or suggestion["onerilen_anlam"]).strip()
    yaygin_kullanim = (request.form.get("yaygin_kullanim") or "").strip()
    kategori_ids = [int(x) for x in request.form.getlist("kategori_ids") if x.isdigit()]

    if not kelime_metni or not tanim_metni:
        flash("Kelime metni ve tanım boş bırakılamaz.", "danger")
        return redirect(url_for("editor.dashboard"))

    kelime_id = editor_repo.approve_and_publish_suggestion(
        oneri_id=oneri_id,
        dil_id=dil_id,
        kelime_metni=kelime_metni,
        okunus_ipa=okunus_ipa,
        tur_id=tur_id,
        kullanim_sikligi_kodu=siklik,
        tanim_dil_id=tanim_dil_id,
        tanim_metni=tanim_metni,
        yaygin_kullanim=yaygin_kullanim,
        kategori_ids=kategori_ids,
    )
    flash(f"Öneri onaylandı ve '{kelime_metni}' sözlüğe eklendi!", "success")
    return redirect(url_for("editor.word_studio", kelime_id=kelime_id))


# ============================================================================
# KELİME LİSTESİ VE TAM KAPSAMLI KELİME STÜDYOSU
# ============================================================================


@editor_bp.get("/kelimeler")
@editor_required
def words_list():
    q = (request.args.get("q") or "").strip()
    dil_id = request.args.get("dil_id", type=int)
    words = editor_repo.list_words_admin(q=q, dil_id=dil_id, ui_dil_id=g.ui_dil_id, limit=120)
    stats = editor_repo.get_editor_dashboard_stats()
    return render_template(
        "editor/words.html",
        words=words,
        q=q,
        selected_dil_id=dil_id,
        stats=stats,
    )


@editor_bp.post("/kelimeler/ekle")
@editor_required
def create_word():
    dil_id = request.form.get("dil_id", type=int)
    kelime_metni = (request.form.get("kelime_metni") or "").strip()
    okunus_ipa = (request.form.get("okunus_ipa") or "").strip()

    if not dil_id or not kelime_metni:
        flash("Dil ve kelime metni zorunludur.", "danger")
        return redirect(url_for("editor.words_list"))

    kelime_id = editor_repo.create_word(dil_id, kelime_metni, okunus_ipa)
    flash(f"'{kelime_metni}' sözlüğe eklendi. Şimdi anlam ve çevirilerini tanımlayabilirsiniz.", "success")
    return redirect(url_for("editor.word_studio", kelime_id=kelime_id))


@editor_bp.get("/kelime/<int:kelime_id>")
@editor_required
def word_studio(kelime_id: int):
    word = dictionary_repo.get_word_detail(kelime_id, g.ui_dil_id, user_id=None)
    if word is None:
        abort(404)

    parts_of_speech = core_repo.get_parts_of_speech(g.ui_dil_id)
    categories = core_repo.get_categories(g.ui_dil_id)
    all_senses = editor_repo.list_all_senses_for_picker(g.ui_dil_id)
    sense_ids = [s["anlam_id"] for s in word["anlamlar"]]
    images_by_sense = editor_repo.get_images_with_translations(sense_ids)

    return render_template(
        "editor/word_studio.html",
        word=word,
        parts_of_speech=parts_of_speech,
        categories=categories,
        all_senses=all_senses,
        images_by_sense=images_by_sense,
    )


@editor_bp.post("/kelime/<int:kelime_id>/guncelle")
@editor_required
def update_word(kelime_id: int):
    dil_id = request.form.get("dil_id", type=int)
    kelime_metni = (request.form.get("kelime_metni") or "").strip()
    okunus_ipa = (request.form.get("okunus_ipa") or "").strip()
    if not dil_id or not kelime_metni:
        flash("Dil ve kelime metni boş bırakılamaz.", "danger")
        return redirect(url_for("editor.word_studio", kelime_id=kelime_id))
    editor_repo.update_word(kelime_id, dil_id, kelime_metni, okunus_ipa)
    flash("Kelime temel bilgileri güncellendi.", "success")
    return redirect(url_for("editor.word_studio", kelime_id=kelime_id))


@editor_bp.post("/kelime/<int:kelime_id>/sil")
@editor_required
def delete_word(kelime_id: int):
    editor_repo.delete_word(kelime_id)
    flash("Kelime ve bağlı alt kayıtları güvenle silindi.", "info")
    return redirect(url_for("editor.words_list"))


@editor_bp.post("/kelime/<int:kelime_id>/yazim-ekle")
@editor_required
def add_spelling(kelime_id: int):
    alternatif_yazim = (request.form.get("alternatif_yazim") or "").strip()
    bolge = (request.form.get("yazim_bolge_kodu") or "").strip()
    if not alternatif_yazim:
        flash("Alternatif yazım metni zorunludur.", "danger")
        return redirect(url_for("editor.word_studio", kelime_id=kelime_id))
    editor_repo.add_spelling(kelime_id, alternatif_yazim, bolge)
    flash("Alternatif yazım eklendi.", "success")
    return redirect(url_for("editor.word_studio", kelime_id=kelime_id))


@editor_bp.post("/kelime/<int:kelime_id>/yazim-sil/<int:yazim_id>")
@editor_required
def delete_spelling(kelime_id: int, yazim_id: int):
    editor_repo.delete_spelling(yazim_id)
    flash("Alternatif yazım silindi.", "info")
    return redirect(url_for("editor.word_studio", kelime_id=kelime_id))


@editor_bp.post("/kelime/<int:kelime_id>/koken-kaydet")
@editor_required
def save_etymology(kelime_id: int):
    dil_id = request.form.get("dil_id", type=int)
    koken_bilgisi = (request.form.get("koken_bilgisi") or "").strip()
    if not dil_id or not koken_bilgisi:
        flash("Köken dili ve açıklaması zorunludur.", "danger")
        return redirect(url_for("editor.word_studio", kelime_id=kelime_id))
    editor_repo.upsert_etymology(kelime_id, dil_id, koken_bilgisi)
    flash("Köken (etimoloji) açıklaması kaydedildi.", "success")
    return redirect(url_for("editor.word_studio", kelime_id=kelime_id))


@editor_bp.post("/kelime/<int:kelime_id>/koken-sil/<int:dil_id>")
@editor_required
def delete_etymology(kelime_id: int, dil_id: int):
    editor_repo.delete_etymology(kelime_id, dil_id)
    flash("Köken çevirisi silindi.", "info")
    return redirect(url_for("editor.word_studio", kelime_id=kelime_id))


@editor_bp.post("/kelime/<int:kelime_id>/anlam-ekle")
@editor_required
def add_sense(kelime_id: int):
    tur_id = request.form.get("tur_id", type=int)
    siklik = (request.form.get("kullanim_sikligi_kodu") or "").strip()
    kategori_ids = [int(x) for x in request.form.getlist("kategori_ids") if x.isdigit()]
    tanim_dil_id = request.form.get("tanim_dil_id", type=int)
    tanim_metni = (request.form.get("tanim_metni") or "").strip()
    yaygin_kullanim = (request.form.get("yaygin_kullanim") or "").strip()

    if not tur_id:
        flash("Sözcük türü seçilmelidir.", "danger")
        return redirect(url_for("editor.word_studio", kelime_id=kelime_id))

    anlam_id = editor_repo.create_sense(kelime_id, tur_id, siklik, kategori_ids)
    if tanim_dil_id and tanim_metni:
        editor_repo.upsert_sense_translation(anlam_id, tanim_dil_id, tanim_metni, yaygin_kullanim)
    flash("Yeni anlam kaydı eklendi.", "success")
    return redirect(url_for("editor.word_studio", kelime_id=kelime_id) + f"#anlam-{anlam_id}")


@editor_bp.post("/kelime/<int:kelime_id>/anlam/<int:anlam_id>/guncelle")
@editor_required
def update_sense(kelime_id: int, anlam_id: int):
    tur_id = request.form.get("tur_id", type=int)
    siklik = (request.form.get("kullanim_sikligi_kodu") or "").strip()
    kategori_ids = [int(x) for x in request.form.getlist("kategori_ids") if x.isdigit()]
    if not tur_id:
        flash("Sözcük türü zorunludur.", "danger")
        return redirect(url_for("editor.word_studio", kelime_id=kelime_id))
    editor_repo.update_sense(anlam_id, tur_id, siklik, kategori_ids)
    flash("Anlam özellikleri ve kategorileri güncellendi.", "success")
    return redirect(url_for("editor.word_studio", kelime_id=kelime_id) + f"#anlam-{anlam_id}")


@editor_bp.post("/kelime/<int:kelime_id>/anlam/<int:anlam_id>/sil")
@editor_required
def delete_sense(kelime_id: int, anlam_id: int):
    editor_repo.delete_sense(anlam_id)
    flash("Anlam ve bağlı çeviri/örnek/görsel kayıtları silindi.", "info")
    return redirect(url_for("editor.word_studio", kelime_id=kelime_id))


@editor_bp.post("/kelime/<int:kelime_id>/anlam/<int:anlam_id>/tanim-kaydet")
@editor_required
def save_sense_translation(kelime_id: int, anlam_id: int):
    dil_id = request.form.get("dil_id", type=int)
    tanim_metni = (request.form.get("tanim_metni") or "").strip()
    yaygin_kullanim = (request.form.get("yaygin_kullanim") or "").strip()
    if not dil_id or not tanim_metni:
        flash("Tanım dili ve metni zorunludur.", "danger")
        return redirect(url_for("editor.word_studio", kelime_id=kelime_id) + f"#anlam-{anlam_id}")
    editor_repo.upsert_sense_translation(anlam_id, dil_id, tanim_metni, yaygin_kullanim)
    flash("Anlam tanımı kaydedildi.", "success")
    return redirect(url_for("editor.word_studio", kelime_id=kelime_id) + f"#anlam-{anlam_id}")


@editor_bp.post("/kelime/<int:kelime_id>/anlam/<int:anlam_id>/tanim-sil/<int:dil_id>")
@editor_required
def delete_sense_translation(kelime_id: int, anlam_id: int, dil_id: int):
    editor_repo.delete_sense_translation(anlam_id, dil_id)
    flash("Anlam tanımı silindi.", "info")
    return redirect(url_for("editor.word_studio", kelime_id=kelime_id) + f"#anlam-{anlam_id}")


@editor_bp.post("/kelime/<int:kelime_id>/anlam/<int:anlam_id>/iliski-ekle")
@editor_required
def add_sense_relation(kelime_id: int, anlam_id: int):
    hedef_anlam_id = request.form.get("hedef_anlam_id", type=int)
    iliski_turu = (request.form.get("iliski_turu") or "").strip().upper()
    if not hedef_anlam_id:
        flash("Hedef anlam seçilmelidir.", "danger")
        return redirect(url_for("editor.word_studio", kelime_id=kelime_id) + f"#anlam-{anlam_id}")
    try:
        editor_repo.add_sense_relation(anlam_id, hedef_anlam_id, iliski_turu)
        flash("Anlamsal ilişki eklendi.", "success")
    except ValueError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("editor.word_studio", kelime_id=kelime_id) + f"#anlam-{anlam_id}")


@editor_bp.post("/kelime/<int:kelime_id>/iliski-sil/<int:iliski_id>")
@editor_required
def delete_sense_relation(kelime_id: int, iliski_id: int):
    editor_repo.delete_sense_relation(iliski_id)
    flash("Anlamsal ilişki kaldırıldı.", "info")
    return redirect(url_for("editor.word_studio", kelime_id=kelime_id))


@editor_bp.post("/kelime/<int:kelime_id>/anlam/<int:anlam_id>/cumle-ekle")
@editor_required
def add_example_sentence(kelime_id: int, anlam_id: int):
    cumle_metni = (request.form.get("cumle_metni") or "").strip()
    hedef_dil_id = request.form.get("hedef_dil_id", type=int)
    ceviri_metni = (request.form.get("ceviri_metni") or "").strip()
    if not cumle_metni:
        flash("Örnek cümle metni boş bırakılamaz.", "danger")
        return redirect(url_for("editor.word_studio", kelime_id=kelime_id) + f"#anlam-{anlam_id}")

    cumle_id = editor_repo.add_example_sentence(anlam_id, cumle_metni)
    if hedef_dil_id and ceviri_metni:
        editor_repo.upsert_example_translation(cumle_id, hedef_dil_id, ceviri_metni)
    flash("Örnek cümle eklendi.", "success")
    return redirect(url_for("editor.word_studio", kelime_id=kelime_id) + f"#anlam-{anlam_id}")


@editor_bp.post("/kelime/<int:kelime_id>/cumle/<int:cumle_id>/ceviri-kaydet")
@editor_required
def save_example_translation(kelime_id: int, cumle_id: int):
    hedef_dil_id = request.form.get("hedef_dil_id", type=int)
    ceviri_metni = (request.form.get("ceviri_metni") or "").strip()
    if not hedef_dil_id or not ceviri_metni:
        flash("Çeviri dili ve metni zorunludur.", "danger")
        return redirect(url_for("editor.word_studio", kelime_id=kelime_id))
    editor_repo.upsert_example_translation(cumle_id, hedef_dil_id, ceviri_metni)
    flash("Örnek cümle çevirisi kaydedildi.", "success")
    return redirect(url_for("editor.word_studio", kelime_id=kelime_id))


@editor_bp.post("/kelime/<int:kelime_id>/cumle-sil/<int:cumle_id>")
@editor_required
def delete_example_sentence(kelime_id: int, cumle_id: int):
    editor_repo.delete_example_sentence(cumle_id)
    flash("Örnek cümle silindi.", "info")
    return redirect(url_for("editor.word_studio", kelime_id=kelime_id))


@editor_bp.post("/kelime/<int:kelime_id>/anlam/<int:anlam_id>/gorsel-ekle")
@editor_required
def add_sense_image(kelime_id: int, anlam_id: int):
    gorsel_url = (request.form.get("gorsel_url") or "").strip()
    dil_id = request.form.get("dil_id", type=int)
    alt_metin = (request.form.get("alt_metin") or "").strip()
    if not gorsel_url:
        flash("Görsel adresi (URL) zorunludur.", "danger")
        return redirect(url_for("editor.word_studio", kelime_id=kelime_id) + f"#anlam-{anlam_id}")
    editor_repo.add_sense_image(anlam_id, gorsel_url, dil_id, alt_metin)
    flash("Görsel ve erişilebilirlik metni eklendi.", "success")
    return redirect(url_for("editor.word_studio", kelime_id=kelime_id) + f"#anlam-{anlam_id}")


@editor_bp.post("/kelime/<int:kelime_id>/gorsel/<int:gorsel_id>/alt-kaydet")
@editor_required
def save_image_alt(kelime_id: int, gorsel_id: int):
    dil_id = request.form.get("dil_id", type=int)
    alt_metin = (request.form.get("alt_metin") or "").strip()
    if not dil_id or not alt_metin:
        flash("Dil ve alternatif açıklama metni zorunludur.", "danger")
        return redirect(url_for("editor.word_studio", kelime_id=kelime_id))
    editor_repo.upsert_image_translation(gorsel_id, dil_id, alt_metin)
    flash("Görsel alternatif metni güncellendi.", "success")
    return redirect(url_for("editor.word_studio", kelime_id=kelime_id))


@editor_bp.post("/kelime/<int:kelime_id>/gorsel-sil/<int:gorsel_id>")
@editor_required
def delete_sense_image(kelime_id: int, gorsel_id: int):
    editor_repo.delete_sense_image(gorsel_id)
    flash("Görsel silindi.", "info")
    return redirect(url_for("editor.word_studio", kelime_id=kelime_id))


# ============================================================================
# KATEGORİLER, DİLLER VE SÖZCÜK TÜRLERİ YÖNETİMİ
# ============================================================================


@editor_bp.get("/taksonomi")
@editor_required
def taxonomy():
    categories = editor_repo.list_categories_admin()
    languages_admin = editor_repo.list_languages_admin()
    pos_admin = editor_repo.list_pos_admin()
    stats = editor_repo.get_editor_dashboard_stats()
    return render_template(
        "editor/taxonomy.html",
        categories=categories,
        languages_admin=languages_admin,
        pos_admin=pos_admin,
        stats=stats,
    )


@editor_bp.post("/taksonomi/kategori-ekle")
@editor_required
def add_category():
    kod = (request.form.get("kategori_kodu") or "").strip().upper()
    dil_id = request.form.get("dil_id", type=int)
    adi = (request.form.get("kategori_adi") or "").strip()
    aciklama = (request.form.get("aciklama") or "").strip()
    if not kod:
        flash("Kategori sistem kodu zorunludur.", "danger")
        return redirect(url_for("editor.taxonomy"))
    try:
        kat_id = editor_repo.create_category(kod)
        if dil_id and adi:
            editor_repo.upsert_category_translation(kat_id, dil_id, adi, aciklama)
        flash(f"'{kod}' kategorisi oluşturuldu.", "success")
    except Exception as exc:
        flash(f"Kategori oluşturulamadı: {exc}", "danger")
    return redirect(url_for("editor.taxonomy"))


@editor_bp.post("/taksonomi/kategori-ceviri")
@editor_required
def save_category_translation():
    kategori_id = request.form.get("kategori_id", type=int)
    dil_id = request.form.get("dil_id", type=int)
    adi = (request.form.get("kategori_adi") or "").strip()
    aciklama = (request.form.get("aciklama") or "").strip()
    if kategori_id and dil_id and adi:
        editor_repo.upsert_category_translation(kategori_id, dil_id, adi, aciklama)
        flash("Kategori çevirisi kaydedildi.", "success")
    return redirect(url_for("editor.taxonomy"))


@editor_bp.post("/taksonomi/kategori-sil/<int:kategori_id>")
@editor_required
def delete_category(kategori_id: int):
    editor_repo.delete_category(kategori_id)
    flash("Kategori silindi.", "info")
    return redirect(url_for("editor.taxonomy"))


@editor_bp.post("/taksonomi/dil-ekle")
@editor_required
def add_language():
    dil_kodu = (request.form.get("dil_kodu") or "").strip().lower()
    hedef_dil_id = request.form.get("hedef_dil_id", type=int)
    dil_adi = (request.form.get("dil_adi") or "").strip()
    if not dil_kodu:
        flash("Dil kodu (örn. fr, es) zorunludur.", "danger")
        return redirect(url_for("editor.taxonomy"))
    try:
        new_id = editor_repo.create_language(dil_kodu)
        if hedef_dil_id and dil_adi:
            editor_repo.upsert_language_translation(new_id, hedef_dil_id, dil_adi)
        flash(f"'{dil_kodu}' dili sisteme eklendi.", "success")
    except Exception as exc:
        flash(f"Dil eklenemedi: {exc}", "danger")
    return redirect(url_for("editor.taxonomy"))


@editor_bp.post("/taksonomi/dil-ceviri")
@editor_required
def save_language_translation():
    dil_id = request.form.get("dil_id", type=int)
    hedef_dil_id = request.form.get("hedef_dil_id", type=int)
    dil_adi = (request.form.get("dil_adi") or "").strip()
    if dil_id and hedef_dil_id and dil_adi:
        editor_repo.upsert_language_translation(dil_id, hedef_dil_id, dil_adi)
        flash("Dil adı çevirisi kaydedildi.", "success")
    return redirect(url_for("editor.taxonomy"))


@editor_bp.post("/taksonomi/dil-sil/<int:dil_id>")
@editor_required
def delete_language(dil_id: int):
    try:
        editor_repo.delete_language(dil_id)
        flash("Dil kaydı silindi.", "info")
    except ValueError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("editor.taxonomy"))


@editor_bp.post("/taksonomi/tur-ekle")
@editor_required
def add_pos():
    tur_kodu = (request.form.get("tur_kodu") or "").strip().upper()
    dil_id = request.form.get("dil_id", type=int)
    tur_adi = (request.form.get("tur_adi") or "").strip()
    if not tur_kodu:
        flash("Sözcük türü kodu (örn. ADV) zorunludur.", "danger")
        return redirect(url_for("editor.taxonomy"))
    try:
        tur_id = editor_repo.create_pos(tur_kodu)
        if dil_id and tur_adi:
            editor_repo.upsert_pos_translation(tur_id, dil_id, tur_adi)
        flash(f"'{tur_kodu}' sözcük türü eklendi.", "success")
    except Exception as exc:
        flash(f"Sözcük türü eklenemedi: {exc}", "danger")
    return redirect(url_for("editor.taxonomy"))


@editor_bp.post("/taksonomi/tur-ceviri")
@editor_required
def save_pos_translation():
    tur_id = request.form.get("tur_id", type=int)
    dil_id = request.form.get("dil_id", type=int)
    tur_adi = (request.form.get("tur_adi") or "").strip()
    if tur_id and dil_id and tur_adi:
        editor_repo.upsert_pos_translation(tur_id, dil_id, tur_adi)
        flash("Sözcük türü çevirisi kaydedildi.", "success")
    return redirect(url_for("editor.taxonomy"))


@editor_bp.post("/taksonomi/tur-sil/<int:tur_id>")
@editor_required
def delete_pos(tur_id: int):
    try:
        editor_repo.delete_pos(tur_id)
        flash("Sözcük türü silindi.", "info")
    except ValueError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("editor.taxonomy"))


# ============================================================================
# GÜNÜN KELİMESİ YÖNETİMİ
# ============================================================================


@editor_bp.get("/gunun-kelimesi")
@editor_required
def wotd_manage():
    items = editor_repo.list_wotd_admin()
    words = editor_repo.list_words_admin(ui_dil_id=g.ui_dil_id, limit=200)
    stats = editor_repo.get_editor_dashboard_stats()
    today_iso = date.today().isoformat()
    return render_template(
        "editor/wotd.html",
        items=items,
        words=words,
        stats=stats,
        today_iso=today_iso,
    )


@editor_bp.post("/gunun-kelimesi/ekle")
@editor_required
def add_wotd():
    tarih = (request.form.get("tarih") or "").strip()
    kelime_id = request.form.get("kelime_id", type=int)
    dil_id = request.form.get("dil_id", type=int)
    editor_notu = (request.form.get("editor_notu") or "").strip()

    if not tarih or not kelime_id:
        flash("Tarih ve kelime seçimi zorunludur.", "danger")
        return redirect(url_for("editor.wotd_manage"))
    try:
        editor_repo.create_wotd(tarih, kelime_id, dil_id, editor_notu)
        flash("Günün Kelimesi kaydı oluşturuldu.", "success")
    except ValueError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("editor.wotd_manage"))


@editor_bp.post("/gunun-kelimesi/<int:gunun_kelimesi_id>/not-kaydet")
@editor_required
def save_wotd_note(gunun_kelimesi_id: int):
    dil_id = request.form.get("dil_id", type=int)
    editor_notu = (request.form.get("editor_notu") or "").strip()
    if dil_id and editor_notu:
        editor_repo.upsert_wotd_translation(gunun_kelimesi_id, dil_id, editor_notu)
        flash("Günün kelimesi editör notu kaydedildi.", "success")
    return redirect(url_for("editor.wotd_manage"))


@editor_bp.post("/gunun-kelimesi/<int:gunun_kelimesi_id>/sil")
@editor_required
def delete_wotd(gunun_kelimesi_id: int):
    editor_repo.delete_wotd(gunun_kelimesi_id)
    flash("Günün kelimesi kaydı silindi.", "info")
    return redirect(url_for("editor.wotd_manage"))
