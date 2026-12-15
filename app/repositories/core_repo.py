"""Core reference repositories: Diller, SozcukTurleri, Kategoriler and their translations."""

from __future__ import annotations

from typing import Any

from app.db import query_all, query_one, query_scalar


def get_all_languages(ui_dil_id: int = 1) -> list[dict[str, Any]]:
    """Return all supported languages with localized display names in `ui_dil_id`."""
    sql = """
        SELECT
            d.dil_id,
            d.dil_kodu,
            COALESCE(dc_ui.dil_adi, dc_self.dil_adi, UPPER(d.dil_kodu)) AS dil_adi
        FROM dbo.Diller d
        LEFT JOIN dbo.DilCevirileri dc_ui
            ON dc_ui.dil_id = d.dil_id AND dc_ui.hedef_dil_id = ?
        LEFT JOIN dbo.DilCevirileri dc_self
            ON dc_self.dil_id = d.dil_id AND dc_self.hedef_dil_id = d.dil_id
        ORDER BY d.dil_id ASC
    """
    return query_all(sql, (ui_dil_id,))


def get_language_by_code(dil_kodu: str) -> dict[str, Any] | None:
    """Look up a language row by ISO code (`tr`, `en`, `de`, ...)."""
    return query_one(
        "SELECT dil_id, dil_kodu FROM dbo.Diller WHERE LOWER(dil_kodu) = LOWER(?)",
        (dil_kodu,),
    )


def get_language_by_id(dil_id: int, ui_dil_id: int = 1) -> dict[str, Any] | None:
    """Look up a single language with localized name."""
    sql = """
        SELECT
            d.dil_id,
            d.dil_kodu,
            COALESCE(dc_ui.dil_adi, dc_self.dil_adi, UPPER(d.dil_kodu)) AS dil_adi
        FROM dbo.Diller d
        LEFT JOIN dbo.DilCevirileri dc_ui
            ON dc_ui.dil_id = d.dil_id AND dc_ui.hedef_dil_id = ?
        LEFT JOIN dbo.DilCevirileri dc_self
            ON dc_self.dil_id = d.dil_id AND dc_self.hedef_dil_id = d.dil_id
        WHERE d.dil_id = ?
    """
    return query_one(sql, (ui_dil_id, dil_id))


def get_parts_of_speech(ui_dil_id: int = 1) -> list[dict[str, Any]]:
    """Return all parts of speech (`SozcukTurleri`) localized for `ui_dil_id`."""
    sql = """
        SELECT
            st.tur_id,
            st.tur_kodu,
            COALESCE(stc_ui.tur_adi, stc_tr.tur_adi, st.tur_kodu) AS tur_adi
        FROM dbo.SozcukTurleri st
        LEFT JOIN dbo.SozcukTuruCevirileri stc_ui
            ON stc_ui.tur_id = st.tur_id AND stc_ui.dil_id = ?
        LEFT JOIN dbo.SozcukTuruCevirileri stc_tr
            ON stc_tr.tur_id = st.tur_id AND stc_tr.dil_id = 1
        ORDER BY st.tur_id ASC
    """
    return query_all(sql, (ui_dil_id,))


def get_categories(ui_dil_id: int = 1) -> list[dict[str, Any]]:
    """Return all categories (`Kategoriler`) with localized name, description, and sense counts."""
    sql = """
        SELECT
            k.kategori_id,
            k.kategori_kodu,
            COALESCE(kc_ui.kategori_adi, kc_tr.kategori_adi, k.kategori_kodu) AS kategori_adi,
            COALESCE(kc_ui.aciklama, kc_tr.aciklama, N'') AS aciklama,
            COUNT(DISTINCT ak.anlam_id) AS anlam_sayisi,
            COUNT(DISTINCT a.kelime_id) AS kelime_sayisi
        FROM dbo.Kategoriler k
        LEFT JOIN dbo.KategoriCevirileri kc_ui
            ON kc_ui.kategori_id = k.kategori_id AND kc_ui.dil_id = ?
        LEFT JOIN dbo.KategoriCevirileri kc_tr
            ON kc_tr.kategori_id = k.kategori_id AND kc_tr.dil_id = 1
        LEFT JOIN dbo.AnlamKategorileri ak
            ON ak.kategori_id = k.kategori_id
        LEFT JOIN dbo.Anlamlar a
            ON a.anlam_id = ak.anlam_id
        GROUP BY
            k.kategori_id,
            k.kategori_kodu,
            COALESCE(kc_ui.kategori_adi, kc_tr.kategori_adi, k.kategori_kodu),
            COALESCE(kc_ui.aciklama, kc_tr.aciklama, N'')
        ORDER BY k.kategori_id ASC
    """
    return query_all(sql, (ui_dil_id,))


def get_category_by_code(kategori_kodu: str, ui_dil_id: int = 1) -> dict[str, Any] | None:
    """Look up a single category by `kategori_kodu` with localized metadata."""
    sql = """
        SELECT
            k.kategori_id,
            k.kategori_kodu,
            COALESCE(kc_ui.kategori_adi, kc_tr.kategori_adi, k.kategori_kodu) AS kategori_adi,
            COALESCE(kc_ui.aciklama, kc_tr.aciklama, N'') AS aciklama
        FROM dbo.Kategoriler k
        LEFT JOIN dbo.KategoriCevirileri kc_ui
            ON kc_ui.kategori_id = k.kategori_id AND kc_ui.dil_id = ?
        LEFT JOIN dbo.KategoriCevirileri kc_tr
            ON kc_tr.kategori_id = k.kategori_id AND kc_tr.dil_id = 1
        WHERE UPPER(k.kategori_kodu) = UPPER(?)
    """
    return query_one(sql, (ui_dil_id, kategori_kodu))


def get_site_stats() -> dict[str, int]:
    """Aggregate live statistics across core dictionary tables."""
    return {
        "diller": int(query_scalar("SELECT COUNT(*) FROM dbo.Diller") or 0),
        "kelimeler": int(query_scalar("SELECT COUNT(*) FROM dbo.Kelimeler") or 0),
        "anlamlar": int(query_scalar("SELECT COUNT(*) FROM dbo.Anlamlar") or 0),
        "cumleler": int(query_scalar("SELECT COUNT(*) FROM dbo.OrnekCumleler") or 0),
    }
