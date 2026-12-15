"""Authentication and User Profile routes (`Kullanicilar`)."""

from __future__ import annotations

import re

from flask import (
    Blueprint,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from app.auth import hash_password, login_required, verify_password
from app.repositories import core_repo, user_repo

auth_bp = Blueprint("auth", __name__)

USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,50}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _safe_next(target: str | None) -> str:
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return url_for("public.home")


@auth_bp.route("/giris", methods=["GET", "POST"])
def login():
    if g.current_user is not None:
        return redirect(url_for("public.home"))

    next_url = request.args.get("next") or request.form.get("next") or ""

    if request.method == "POST":
        identifier = (request.form.get("identifier") or "").strip()
        password = request.form.get("password") or ""

        user = user_repo.get_user_by_login(identifier)
        if user is None or not verify_password(user["sifre_hash"], password):
            flash("Kullanıcı adı/e-posta veya şifre hatalı.", "danger")
            return render_template("auth/login.html", identifier=identifier, next_url=next_url)

        session["user_id"] = int(user["kullanici_id"])
        session["ui_dil_id"] = int(user["tercih_edilen_dil_id"])
        session["ui_dil_kodu"] = str(user["tercih_dil_kodu"])
        flash(f"Hoş geldiniz, {user['kullanici_adi']}!", "success")
        return redirect(_safe_next(next_url))

    return render_template("auth/login.html", identifier="", next_url=next_url)


@auth_bp.route("/kayit", methods=["GET", "POST"])
def register():
    if g.current_user is not None:
        return redirect(url_for("public.home"))

    if request.method == "POST":
        kullanici_adi = (request.form.get("kullanici_adi") or "").strip()
        eposta = (request.form.get("eposta") or "").strip()
        sifre = request.form.get("sifre") or ""
        sifre_tekrar = request.form.get("sifre_tekrar") or ""
        tercih_dil_id = request.form.get("tercih_edilen_dil_id", type=int) or g.ui_dil_id

        if not USERNAME_RE.match(kullanici_adi):
            flash("Kullanıcı adı 3-50 karakter olmalı ve yalnızca harf, rakam veya `_.-` içermelidir.", "danger")
            return render_template("auth/register.html", form_data=request.form)

        if not EMAIL_RE.match(eposta):
            flash("Lütfen geçerli bir e-posta adresi girin.", "danger")
            return render_template("auth/register.html", form_data=request.form)

        if len(sifre) < 6:
            flash("Şifreniz en az 6 karakter uzunluğunda olmalıdır.", "danger")
            return render_template("auth/register.html", form_data=request.form)

        if sifre != sifre_tekrar:
            flash("Girilen şifreler birbiriyle eşleşmiyor.", "danger")
            return render_template("auth/register.html", form_data=request.form)

        conflict = user_repo.username_or_email_exists(kullanici_adi, eposta)
        if conflict == "kullanici_adi":
            flash("Bu kullanıcı adı zaten kullanımda.", "danger")
            return render_template("auth/register.html", form_data=request.form)
        if conflict == "eposta":
            flash("Bu e-posta adresi ile kayıtlı bir hesap zaten mevcut.", "danger")
            return render_template("auth/register.html", form_data=request.form)

        lang = core_repo.get_language_by_id(tercih_dil_id, g.ui_dil_id)
        if lang is None:
            tercih_dil_id = 1

        new_user_id = user_repo.create_user(
            kullanici_adi=kullanici_adi,
            eposta=eposta,
            sifre_hash=hash_password(sifre),
            tercih_edilen_dil_id=tercih_dil_id,
            rol="UYE",
        )
        new_user = user_repo.get_user_by_id(new_user_id)
        session["user_id"] = new_user_id
        if new_user:
            session["ui_dil_id"] = int(new_user["tercih_edilen_dil_id"])
            session["ui_dil_kodu"] = str(new_user["tercih_dil_kodu"])

        flash("Hesabınız başarıyla oluşturuldu ve oturumunuz açıldı.", "success")
        return redirect(url_for("workspace.dashboard"))

    return render_template("auth/register.html", form_data={})


@auth_bp.post("/cikis")
def logout():
    session.pop("user_id", None)
    flash("Oturumunuz güvenli bir şekilde kapatıldı.", "info")
    return redirect(url_for("public.home"))


@auth_bp.route("/profil", methods=["GET", "POST"])
@login_required
def profile():
    user = g.current_user
    user_id = int(user["kullanici_id"])

    if request.method == "POST":
        action = request.form.get("form_action", "profile")

        if action == "profile":
            kullanici_adi = (request.form.get("kullanici_adi") or "").strip()
            eposta = (request.form.get("eposta") or "").strip()
            tercih_dil_id = request.form.get("tercih_edilen_dil_id", type=int) or user["tercih_edilen_dil_id"]

            if not USERNAME_RE.match(kullanici_adi):
                flash("Geçersiz kullanıcı adı formatı.", "danger")
                return redirect(url_for("auth.profile"))
            if not EMAIL_RE.match(eposta):
                flash("Geçersiz e-posta adresi.", "danger")
                return redirect(url_for("auth.profile"))

            conflict = user_repo.username_or_email_exists(kullanici_adi, eposta, exclude_user_id=user_id)
            if conflict:
                flash("Kullanıcı adı veya e-posta başka bir kullanıcı tarafından kullanılıyor.", "danger")
                return redirect(url_for("auth.profile"))

            lang = core_repo.get_language_by_id(tercih_dil_id, g.ui_dil_id)
            if lang is None:
                flash("Seçilen arayüz dili geçersiz.", "danger")
                return redirect(url_for("auth.profile"))

            user_repo.update_user_profile(user_id, kullanici_adi, eposta, tercih_dil_id)
            session["ui_dil_id"] = int(lang["dil_id"])
            session["ui_dil_kodu"] = str(lang["dil_kodu"])
            flash("Profil bilgileriniz ve tercih edilen arayüz diliniz güncellendi.", "success")
            return redirect(url_for("auth.profile"))

        elif action == "password":
            mevcut_sifre = request.form.get("mevcut_sifre") or ""
            yeni_sifre = request.form.get("yeni_sifre") or ""
            yeni_sifre_tekrar = request.form.get("yeni_sifre_tekrar") or ""

            if not verify_password(user["sifre_hash"], mevcut_sifre):
                flash("Mevcut şifreniz doğrulamadı.", "danger")
                return redirect(url_for("auth.profile"))
            if len(yeni_sifre) < 6:
                flash("Yeni şifre en az 6 karakter olmalıdır.", "danger")
                return redirect(url_for("auth.profile"))
            if yeni_sifre != yeni_sifre_tekrar:
                flash("Yeni şifreler eşleşmiyor.", "danger")
                return redirect(url_for("auth.profile"))

            user_repo.update_user_password(user_id, hash_password(yeni_sifre))
            flash("Şifreniz başarıyla güncellendi.", "success")
            return redirect(url_for("auth.profile"))

    favorites = user_repo.get_user_favorites(user_id, g.ui_dil_id)
    notebooks = user_repo.get_user_notebooks(user_id)
    flashcard_stats = user_repo.get_user_flashcard_stats(user_id)
    suggestions = user_repo.get_user_suggestions(user_id, g.ui_dil_id)

    return render_template(
        "auth/profile.html",
        favorites_count=len(favorites),
        notebooks_count=len(notebooks),
        flashcard_stats=flashcard_stats,
        suggestions_count=len(suggestions),
    )
