"""Editor Panel CRUD repository managing dictionary content, moderation, and Word of the Day."""

from __future__ import annotations

from typing import Any

from app.db import (
    execute,
    insert_returning_id,
    query_all,
    query_one,
    query_scalar,
    transaction,
)


def get_editor_dashboard_stats() -> dict[str, int]:
    return {
        "bekleyen_oneriler": int(
            query_scalar("SELECT COUNT(*) FROM dbo.KelimeOnerileri WHERE durum = N'BEKLEMEDE'") or 0
        ),
        "toplam_kelime": int(query_scalar("SELECT COUNT(*) FROM dbo.Kelimeler") or 0),
        "toplam_anlam": int(query_scalar("SELECT COUNT(*) FROM dbo.Anlamlar") or 0),
        "toplam_kategori": int(query_scalar("SELECT COUNT(*) FROM dbo.Kategoriler") or 0),
        "toplam_dil": int(query_scalar("SELECT COUNT(*) FROM dbo.Diller") or 0),
        "toplam_kullanici": int(query_scalar("SELECT COUNT(*) FROM dbo.Kullanicilar") or 0),
        "toplam_gunun_kelimesi": int(query_scalar("SELECT COUNT(*) FROM dbo.GununKelimesi") or 0),
    }


# ============================================================================
# KELİME ÖNERİLERİ MODERASYONU (KelimeOnerileri)
# ============================================================================


def list_suggestions(
    durum_filter: str | None = None, ui_dil_id: int = 1
) -> list[dict[str, Any]]:
    params: list[Any] = [ui_dil_id]
    where_sql = ""
    if durum_filter in {"BEKLEMEDE", "ONAYLANDI", "REDDEDILDI"}:
        where_sql = "WHERE ko.durum = ?"
        params.append(durum_filter)

    sql = f"""
        SELECT
            ko.oneri_id,
            ko.kullanici_id,
            ko.dil_id,
            ko.onerilen_kelime,
            ko.onerilen_anlam,
            ko.durum,
            ko.oneri_tarihi,
            u.kullanici_adi,
            d.dil_kodu,
            COALESCE(dc_ui.dil_adi, UPPER(d.dil_kodu)) AS dil_adi
        FROM dbo.KelimeOnerileri ko
        INNER JOIN dbo.Kullanicilar u ON u.kullanici_id = ko.kullanici_id
        INNER JOIN dbo.Diller d ON d.dil_id = ko.dil_id
        LEFT JOIN dbo.DilCevirileri dc_ui
            ON dc_ui.dil_id = d.dil_id AND dc_ui.hedef_dil_id = ?
        {where_sql}
        ORDER BY
            CASE WHEN ko.durum = N'BEKLEMEDE' THEN 0 ELSE 1 END ASC,
            ko.oneri_tarihi DESC,
            ko.oneri_id DESC
    """
    return query_all(sql, params)


def get_suggestion_by_id(oneri_id: int) -> dict[str, Any] | None:
    return query_one(
        """
        SELECT ko.*, u.kullanici_adi, d.dil_kodu
        FROM dbo.KelimeOnerileri ko
        INNER JOIN dbo.Kullanicilar u ON u.kullanici_id = ko.kullanici_id
        INNER JOIN dbo.Diller d ON d.dil_id = ko.dil_id
        WHERE ko.oneri_id = ?
        """,
        (oneri_id,),
    )


def update_suggestion_status(oneri_id: int, durum: str) -> None:
    if durum not in {"BEKLEMEDE", "ONAYLANDI", "REDDEDILDI"}:
        raise ValueError("Geçersiz öneri durumu.")
    execute(
        "UPDATE dbo.KelimeOnerileri SET durum = ? WHERE oneri_id = ?",
        (durum, oneri_id),
    )


def approve_and_publish_suggestion(
    oneri_id: int,
    dil_id: int,
    kelime_metni: str,
    okunus_ipa: str | None,
    tur_id: int,
    kullanim_sikligi_kodu: str | None,
    tanim_dil_id: int,
    tanim_metni: str,
    yaygin_kullanim: str | None,
    kategori_ids: list[int] | None = None,
) -> int:
    """Approve a suggestion and atomically create/enrich the dictionary entry."""
    with transaction():
        existing_word = query_one(
            "SELECT kelime_id FROM dbo.Kelimeler WHERE dil_id = ? AND LOWER(kelime_metni) = LOWER(?)",
            (dil_id, kelime_metni.strip()),
        )
        if existing_word:
            kelime_id = int(existing_word["kelime_id"])
            if okunus_ipa and okunus_ipa.strip():
                execute(
                    "UPDATE dbo.Kelimeler SET okunus_ipa = COALESCE(okunus_ipa, ?) WHERE kelime_id = ?",
                    (okunus_ipa.strip(), kelime_id),
                    commit=False,
                )
        else:
            kelime_id = insert_returning_id(
                """
                INSERT INTO dbo.Kelimeler (dil_id, kelime_metni, okunus_ipa)
                OUTPUT INSERTED.kelime_id
                VALUES (?, ?, ?)
                """,
                (dil_id, kelime_metni.strip(), (okunus_ipa or "").strip() or None),
                commit=False,
            )

        anlam_id = insert_returning_id(
            """
            INSERT INTO dbo.Anlamlar (kelime_id, tur_id, kullanim_sikligi_kodu)
            OUTPUT INSERTED.anlam_id
            VALUES (?, ?, ?)
            """,
            (kelime_id, tur_id, (kullanim_sikligi_kodu or "").strip() or None),
            commit=False,
        )

        execute(
            """
            INSERT INTO dbo.AnlamCevirileri (anlam_id, dil_id, tanim_metni, yaygin_kullanim)
            VALUES (?, ?, ?, ?)
            """,
            (anlam_id, tanim_dil_id, tanim_metni.strip(), (yaygin_kullanim or "").strip() or None),
            commit=False,
        )

        for kat_id in set(kategori_ids or []):
            execute(
                "INSERT INTO dbo.AnlamKategorileri (anlam_id, kategori_id) VALUES (?, ?)",
                (anlam_id, int(kat_id)),
                commit=False,
            )

        execute(
            "UPDATE dbo.KelimeOnerileri SET durum = N'ONAYLANDI' WHERE oneri_id = ?",
            (oneri_id,),
            commit=False,
        )

    return kelime_id


# ============================================================================
# KELİMELER, KÖKENLER VE YAZIM BİÇİMLERİ
# ============================================================================


def list_words_admin(
    q: str = "", dil_id: int | None = None, ui_dil_id: int = 1, limit: int = 100
) -> list[dict[str, Any]]:
    params: list[Any] = [ui_dil_id]
    where_parts: list[str] = []
    if q.strip():
        where_parts.append("LOWER(k.kelime_metni) LIKE LOWER(?)")
        params.append(f"%{q.strip()}%")
    if dil_id:
        where_parts.append("k.dil_id = ?")
        params.append(dil_id)

    where_sql = ("WHERE " + " AND ".join(where_parts)) if where_parts else ""
    params.append(int(limit))

    sql = f"""
        SELECT
            k.kelime_id,
            k.dil_id,
            k.kelime_metni,
            k.okunus_ipa,
            k.olusturma_tarihi,
            d.dil_kodu,
            COALESCE(dc_ui.dil_adi, UPPER(d.dil_kodu)) AS dil_adi,
            (SELECT COUNT(*) FROM dbo.Anlamlar a WHERE a.kelime_id = k.kelime_id) AS anlam_sayisi,
            (SELECT COUNT(*) FROM dbo.YazimBicimleri yb WHERE yb.kelime_id = k.kelime_id) AS yazim_sayisi
        FROM dbo.Kelimeler k
        INNER JOIN dbo.Diller d ON d.dil_id = k.dil_id
        LEFT JOIN dbo.DilCevirileri dc_ui
            ON dc_ui.dil_id = d.dil_id AND dc_ui.hedef_dil_id = ?
        {where_sql}
        ORDER BY k.kelime_id DESC
        OFFSET 0 ROWS FETCH NEXT ? ROWS ONLY
    """
    return query_all(sql, params)


def create_word(dil_id: int, kelime_metni: str, okunus_ipa: str | None) -> int:
    return insert_returning_id(
        """
        INSERT INTO dbo.Kelimeler (dil_id, kelime_metni, okunus_ipa)
        OUTPUT INSERTED.kelime_id
        VALUES (?, ?, ?)
        """,
        (dil_id, kelime_metni.strip(), (okunus_ipa or "").strip() or None),
    )


def update_word(
    kelime_id: int, dil_id: int, kelime_metni: str, okunus_ipa: str | None
) -> None:
    execute(
        """
        UPDATE dbo.Kelimeler
        SET dil_id = ?, kelime_metni = ?, okunus_ipa = ?
        WHERE kelime_id = ?
        """,
        (dil_id, kelime_metni.strip(), (okunus_ipa or "").strip() or None, kelime_id),
    )


def delete_word(kelime_id: int) -> None:
    """Safely delete a word by clearing `AnlamIliskileri` first (MSSQL Error 1785 NO ACTION resolution)."""
    with transaction():
        execute(
            """
            DELETE FROM dbo.AnlamIliskileri
            WHERE kaynak_anlam_id IN (SELECT anlam_id FROM dbo.Anlamlar WHERE kelime_id = ?)
               OR hedef_anlam_id IN (SELECT anlam_id FROM dbo.Anlamlar WHERE kelime_id = ?)
            """,
            (kelime_id, kelime_id),
            commit=False,
        )
        execute("DELETE FROM dbo.Kelimeler WHERE kelime_id = ?", (kelime_id,), commit=False)


def add_spelling(
    kelime_id: int, alternatif_yazim: str, yazim_bolge_kodu: str | None
) -> int:
    return insert_returning_id(
        """
        INSERT INTO dbo.YazimBicimleri (kelime_id, alternatif_yazim, yazim_bolge_kodu)
        OUTPUT INSERTED.yazim_id
        VALUES (?, ?, ?)
        """,
        (kelime_id, alternatif_yazim.strip(), (yazim_bolge_kodu or "").strip() or None),
    )


def delete_spelling(yazim_id: int) -> None:
    execute("DELETE FROM dbo.YazimBicimleri WHERE yazim_id = ?", (yazim_id,))


def upsert_etymology(kelime_id: int, dil_id: int, koken_bilgisi: str) -> None:
    exists = query_scalar(
        "SELECT 1 FROM dbo.KelimeKokenCevirileri WHERE kelime_id = ? AND dil_id = ?",
        (kelime_id, dil_id),
    )
    if exists:
        execute(
            "UPDATE dbo.KelimeKokenCevirileri SET koken_bilgisi = ? WHERE kelime_id = ? AND dil_id = ?",
            (koken_bilgisi.strip(), kelime_id, dil_id),
        )
    else:
        execute(
            "INSERT INTO dbo.KelimeKokenCevirileri (kelime_id, dil_id, koken_bilgisi) VALUES (?, ?, ?)",
            (kelime_id, dil_id, koken_bilgisi.strip()),
        )


def delete_etymology(kelime_id: int, dil_id: int) -> None:
    execute(
        "DELETE FROM dbo.KelimeKokenCevirileri WHERE kelime_id = ? AND dil_id = ?",
        (kelime_id, dil_id),
    )


# ============================================================================
# ANLAMLAR, TANIMLAR, KATEGORİ ATAMALARI VE ANLAMSAL İLİŞKİLER
# ============================================================================


def create_sense(
    kelime_id: int,
    tur_id: int,
    kullanim_sikligi_kodu: str | None,
    kategori_ids: list[int] | None = None,
) -> int:
    with transaction():
        anlam_id = insert_returning_id(
            """
            INSERT INTO dbo.Anlamlar (kelime_id, tur_id, kullanim_sikligi_kodu)
            OUTPUT INSERTED.anlam_id
            VALUES (?, ?, ?)
            """,
            (kelime_id, tur_id, (kullanim_sikligi_kodu or "").strip() or None),
            commit=False,
        )
        for kat_id in set(kategori_ids or []):
            execute(
                "INSERT INTO dbo.AnlamKategorileri (anlam_id, kategori_id) VALUES (?, ?)",
                (anlam_id, int(kat_id)),
                commit=False,
            )
    return anlam_id


def update_sense(
    anlam_id: int,
    tur_id: int,
    kullanim_sikligi_kodu: str | None,
    kategori_ids: list[int] | None = None,
) -> None:
    with transaction():
        execute(
            """
            UPDATE dbo.Anlamlar
            SET tur_id = ?, kullanim_sikligi_kodu = ?
            WHERE anlam_id = ?
            """,
            (tur_id, (kullanim_sikligi_kodu or "").strip() or None, anlam_id),
            commit=False,
        )
        if kategori_ids is not None:
            execute(
                "DELETE FROM dbo.AnlamKategorileri WHERE anlam_id = ?",
                (anlam_id,),
                commit=False,
            )
            for kat_id in set(kategori_ids):
                execute(
                    "INSERT INTO dbo.AnlamKategorileri (anlam_id, kategori_id) VALUES (?, ?)",
                    (anlam_id, int(kat_id)),
                    commit=False,
                )


def delete_sense(anlam_id: int) -> None:
    """Safely delete a sense by clearing `AnlamIliskileri` first (MSSQL Error 1785 NO ACTION resolution)."""
    with transaction():
        execute(
            "DELETE FROM dbo.AnlamIliskileri WHERE kaynak_anlam_id = ? OR hedef_anlam_id = ?",
            (anlam_id, anlam_id),
            commit=False,
        )
        execute("DELETE FROM dbo.Anlamlar WHERE anlam_id = ?", (anlam_id,), commit=False)


def upsert_sense_translation(
    anlam_id: int, dil_id: int, tanim_metni: str, yaygin_kullanim: str | None
) -> None:
    exists = query_scalar(
        "SELECT 1 FROM dbo.AnlamCevirileri WHERE anlam_id = ? AND dil_id = ?",
        (anlam_id, dil_id),
    )
    yk = (yaygin_kullanim or "").strip() or None
    if exists:
        execute(
            """
            UPDATE dbo.AnlamCevirileri
            SET tanim_metni = ?, yaygin_kullanim = ?
            WHERE anlam_id = ? AND dil_id = ?
            """,
            (tanim_metni.strip(), yk, anlam_id, dil_id),
        )
    else:
        execute(
            """
            INSERT INTO dbo.AnlamCevirileri (anlam_id, dil_id, tanim_metni, yaygin_kullanim)
            VALUES (?, ?, ?, ?)
            """,
            (anlam_id, dil_id, tanim_metni.strip(), yk),
        )


def delete_sense_translation(anlam_id: int, dil_id: int) -> None:
    execute(
        "DELETE FROM dbo.AnlamCevirileri WHERE anlam_id = ? AND dil_id = ?",
        (anlam_id, dil_id),
    )


def list_all_senses_for_picker(ui_dil_id: int = 1) -> list[dict[str, Any]]:
    """Return a compact list of all senses across the dictionary for semantic relation linking."""
    sql = """
        SELECT
            a.anlam_id,
            k.kelime_id,
            k.kelime_metni,
            d.dil_kodu,
            st.tur_kodu,
            COALESCE(ac_ui.tanim_metni, ac_tr.tanim_metni, ac_en.tanim_metni, N'') AS kisa_tanim
        FROM dbo.Anlamlar a
        INNER JOIN dbo.Kelimeler k ON k.kelime_id = a.kelime_id
        INNER JOIN dbo.Diller d ON d.dil_id = k.dil_id
        INNER JOIN dbo.SozcukTurleri st ON st.tur_id = a.tur_id
        LEFT JOIN dbo.AnlamCevirileri ac_ui
            ON ac_ui.anlam_id = a.anlam_id AND ac_ui.dil_id = ?
        LEFT JOIN dbo.AnlamCevirileri ac_tr
            ON ac_tr.anlam_id = a.anlam_id AND ac_tr.dil_id = 1
        LEFT JOIN dbo.AnlamCevirileri ac_en
            ON ac_en.anlam_id = a.anlam_id AND ac_en.dil_id = 2
        ORDER BY k.kelime_metni ASC, a.anlam_id ASC
    """
    return query_all(sql, (ui_dil_id,))


def add_sense_relation(
    kaynak_anlam_id: int, hedef_anlam_id: int, iliski_turu: str
) -> int:
    if kaynak_anlam_id == hedef_anlam_id:
        raise ValueError("Bir anlam kendisiyle ilişkilendirilemez.")
    if iliski_turu not in {"CEVIRI", "ES_ANLAM", "ZIT_ANLAM"}:
        raise ValueError("Geçersiz ilişki türü.")

    dup = query_scalar(
        """
        SELECT 1 FROM dbo.AnlamIliskileri
        WHERE ((kaynak_anlam_id = ? AND hedef_anlam_id = ?)
            OR (kaynak_anlam_id = ? AND hedef_anlam_id = ?))
          AND iliski_turu = ?
        """,
        (kaynak_anlam_id, hedef_anlam_id, hedef_anlam_id, kaynak_anlam_id, iliski_turu),
    )
    if dup:
        raise ValueError("Bu iki anlam arasında aynı türde ilişki zaten kayıtlı.")

    return insert_returning_id(
        """
        INSERT INTO dbo.AnlamIliskileri (kaynak_anlam_id, hedef_anlam_id, iliski_turu)
        OUTPUT INSERTED.iliski_id
        VALUES (?, ?, ?)
        """,
        (kaynak_anlam_id, hedef_anlam_id, iliski_turu),
    )


def delete_sense_relation(iliski_id: int) -> None:
    execute("DELETE FROM dbo.AnlamIliskileri WHERE iliski_id = ?", (iliski_id,))


# ============================================================================
# ÖRNEK CÜMLELER VE GÖRSELLER (Modül 3)
# ============================================================================


def add_example_sentence(anlam_id: int, cumle_metni: str) -> int:
    return insert_returning_id(
        """
        INSERT INTO dbo.OrnekCumleler (anlam_id, cumle_metni)
        OUTPUT INSERTED.cumle_id
        VALUES (?, ?)
        """,
        (anlam_id, cumle_metni.strip()),
    )


def delete_example_sentence(cumle_id: int) -> None:
    execute("DELETE FROM dbo.OrnekCumleler WHERE cumle_id = ?", (cumle_id,))


def upsert_example_translation(
    cumle_id: int, hedef_dil_id: int, ceviri_metni: str
) -> None:
    exists = query_scalar(
        "SELECT 1 FROM dbo.CumleCevirileri WHERE cumle_id = ? AND hedef_dil_id = ?",
        (cumle_id, hedef_dil_id),
    )
    if exists:
        execute(
            "UPDATE dbo.CumleCevirileri SET ceviri_metni = ? WHERE cumle_id = ? AND hedef_dil_id = ?",
            (ceviri_metni.strip(), cumle_id, hedef_dil_id),
        )
    else:
        execute(
            "INSERT INTO dbo.CumleCevirileri (cumle_id, hedef_dil_id, ceviri_metni) VALUES (?, ?, ?)",
            (cumle_id, hedef_dil_id, ceviri_metni.strip()),
        )


def delete_example_translation(cumle_id: int, hedef_dil_id: int) -> None:
    execute(
        "DELETE FROM dbo.CumleCevirileri WHERE cumle_id = ? AND hedef_dil_id = ?",
        (cumle_id, hedef_dil_id),
    )


def add_sense_image(
    anlam_id: int,
    gorsel_url: str,
    initial_dil_id: int | None = None,
    initial_alt_metin: str | None = None,
) -> int:
    with transaction():
        gorsel_id = insert_returning_id(
            """
            INSERT INTO dbo.Gorseller (anlam_id, gorsel_url)
            OUTPUT INSERTED.gorsel_id
            VALUES (?, ?)
            """,
            (anlam_id, gorsel_url.strip()),
            commit=False,
        )
        if initial_dil_id and initial_alt_metin and initial_alt_metin.strip():
            execute(
                "INSERT INTO dbo.GorselCevirileri (gorsel_id, dil_id, alt_metin) VALUES (?, ?, ?)",
                (gorsel_id, initial_dil_id, initial_alt_metin.strip()),
                commit=False,
            )
    return gorsel_id


def delete_sense_image(gorsel_id: int) -> None:
    execute("DELETE FROM dbo.Gorseller WHERE gorsel_id = ?", (gorsel_id,))


def upsert_image_translation(gorsel_id: int, dil_id: int, alt_metin: str) -> None:
    exists = query_scalar(
        "SELECT 1 FROM dbo.GorselCevirileri WHERE gorsel_id = ? AND dil_id = ?",
        (gorsel_id, dil_id),
    )
    if exists:
        execute(
            "UPDATE dbo.GorselCevirileri SET alt_metin = ? WHERE gorsel_id = ? AND dil_id = ?",
            (alt_metin.strip(), gorsel_id, dil_id),
        )
    else:
        execute(
            "INSERT INTO dbo.GorselCevirileri (gorsel_id, dil_id, alt_metin) VALUES (?, ?, ?)",
            (gorsel_id, dil_id, alt_metin.strip()),
        )


def get_images_with_translations(anlam_ids: list[int]) -> dict[int, list[dict[str, Any]]]:
    if not anlam_ids:
        return {}
    ph = ",".join("?" for _ in anlam_ids)
    imgs = query_all(
        f"SELECT gorsel_id, anlam_id, gorsel_url FROM dbo.Gorseller WHERE anlam_id IN ({ph}) ORDER BY gorsel_id ASC",
        anlam_ids,
    )
    gids = [i["gorsel_id"] for i in imgs]
    trs_by_gid: dict[int, list[dict[str, Any]]] = {}
    if gids:
        gph = ",".join("?" for _ in gids)
        trs = query_all(
            f"""
            SELECT gc.gorsel_id, gc.dil_id, d.dil_kodu, gc.alt_metin
            FROM dbo.GorselCevirileri gc
            INNER JOIN dbo.Diller d ON d.dil_id = gc.dil_id
            WHERE gc.gorsel_id IN ({gph})
            ORDER BY gc.dil_id ASC
            """,
            gids,
        )
        for t in trs:
            trs_by_gid.setdefault(t["gorsel_id"], []).append(t)

    result: dict[int, list[dict[str, Any]]] = {}
    for img in imgs:
        img["ceviriler"] = trs_by_gid.get(img["gorsel_id"], [])
        result.setdefault(img["anlam_id"], []).append(img)
    return result


# ============================================================================
# KATEGORİLER, DİLLER VE SÖZCÜK TÜRLERİ YÖNETİMİ
# ============================================================================


def list_categories_admin() -> list[dict[str, Any]]:
    cats = query_all(
        """
        SELECT
            k.kategori_id,
            k.kategori_kodu,
            (SELECT COUNT(*) FROM dbo.AnlamKategorileri ak WHERE ak.kategori_id = k.kategori_id) AS anlam_sayisi
        FROM dbo.Kategoriler k
        ORDER BY k.kategori_id ASC
        """
    )
    trs = query_all(
        """
        SELECT kc.kategori_id, kc.dil_id, d.dil_kodu, kc.kategori_adi, kc.aciklama
        FROM dbo.KategoriCevirileri kc
        INNER JOIN dbo.Diller d ON d.dil_id = kc.dil_id
        ORDER BY kc.dil_id ASC
        """
    )
    by_cat: dict[int, list[dict[str, Any]]] = {}
    for t in trs:
        by_cat.setdefault(t["kategori_id"], []).append(t)
    for c in cats:
        c["ceviriler"] = by_cat.get(c["kategori_id"], [])
    return cats


def create_category(kategori_kodu: str) -> int:
    return insert_returning_id(
        "INSERT INTO dbo.Kategoriler (kategori_kodu) OUTPUT INSERTED.kategori_id VALUES (UPPER(?))",
        (kategori_kodu.strip(),),
    )


def delete_category(kategori_id: int) -> None:
    execute("DELETE FROM dbo.Kategoriler WHERE kategori_id = ?", (kategori_id,))


def upsert_category_translation(
    kategori_id: int, dil_id: int, kategori_adi: str, aciklama: str | None
) -> None:
    exists = query_scalar(
        "SELECT 1 FROM dbo.KategoriCevirileri WHERE kategori_id = ? AND dil_id = ?",
        (kategori_id, dil_id),
    )
    ac = (aciklama or "").strip() or None
    if exists:
        execute(
            "UPDATE dbo.KategoriCevirileri SET kategori_adi = ?, aciklama = ? WHERE kategori_id = ? AND dil_id = ?",
            (kategori_adi.strip(), ac, kategori_id, dil_id),
        )
    else:
        execute(
            "INSERT INTO dbo.KategoriCevirileri (kategori_id, dil_id, kategori_adi, aciklama) VALUES (?, ?, ?, ?)",
            (kategori_id, dil_id, kategori_adi.strip(), ac),
        )


def list_languages_admin() -> list[dict[str, Any]]:
    langs = query_all(
        """
        SELECT
            d.dil_id,
            d.dil_kodu,
            (SELECT COUNT(*) FROM dbo.Kelimeler k WHERE k.dil_id = d.dil_id) AS kelime_sayisi
        FROM dbo.Diller d
        ORDER BY d.dil_id ASC
        """
    )
    trs = query_all(
        """
        SELECT dc.dil_id, dc.hedef_dil_id, hd.dil_kodu AS hedef_dil_kodu, dc.dil_adi
        FROM dbo.DilCevirileri dc
        INNER JOIN dbo.Diller hd ON hd.dil_id = dc.hedef_dil_id
        ORDER BY dc.hedef_dil_id ASC
        """
    )
    by_lang: dict[int, list[dict[str, Any]]] = {}
    for t in trs:
        by_lang.setdefault(t["dil_id"], []).append(t)
    for l_row in langs:
        l_row["ceviriler"] = by_lang.get(l_row["dil_id"], [])
    return langs


def create_language(dil_kodu: str) -> int:
    return insert_returning_id(
        "INSERT INTO dbo.Diller (dil_kodu) OUTPUT INSERTED.dil_id VALUES (LOWER(?))",
        (dil_kodu.strip(),),
    )


def upsert_language_translation(dil_id: int, hedef_dil_id: int, dil_adi: str) -> None:
    exists = query_scalar(
        "SELECT 1 FROM dbo.DilCevirileri WHERE dil_id = ? AND hedef_dil_id = ?",
        (dil_id, hedef_dil_id),
    )
    if exists:
        execute(
            "UPDATE dbo.DilCevirileri SET dil_adi = ? WHERE dil_id = ? AND hedef_dil_id = ?",
            (dil_adi.strip(), dil_id, hedef_dil_id),
        )
    else:
        execute(
            "INSERT INTO dbo.DilCevirileri (dil_id, hedef_dil_id, dil_adi) VALUES (?, ?, ?)",
            (dil_id, hedef_dil_id, dil_adi.strip()),
        )


def delete_language(dil_id: int) -> None:
    """Safely delete an unused language, respecting RESTRICT rules and cleaning *Cevirileri."""
    in_use = (
        query_scalar("SELECT TOP (1) 1 FROM dbo.Kelimeler WHERE dil_id = ?", (dil_id,))
        or query_scalar("SELECT TOP (1) 1 FROM dbo.Kullanicilar WHERE tercih_edilen_dil_id = ?", (dil_id,))
        or query_scalar("SELECT TOP (1) 1 FROM dbo.KelimeOnerileri WHERE dil_id = ?", (dil_id,))
    )
    if in_use:
        raise ValueError("Bu dile bağlı kelime, kullanıcı veya öneri kaydı bulunduğu için dil silinemez.")

    with transaction():
        execute("DELETE FROM dbo.GununKelimesiCevirileri WHERE dil_id = ?", (dil_id,), commit=False)
        execute("DELETE FROM dbo.CumleCevirileri WHERE hedef_dil_id = ?", (dil_id,), commit=False)
        execute("DELETE FROM dbo.GorselCevirileri WHERE dil_id = ?", (dil_id,), commit=False)
        execute("DELETE FROM dbo.KategoriCevirileri WHERE dil_id = ?", (dil_id,), commit=False)
        execute("DELETE FROM dbo.AnlamCevirileri WHERE dil_id = ?", (dil_id,), commit=False)
        execute("DELETE FROM dbo.KelimeKokenCevirileri WHERE dil_id = ?", (dil_id,), commit=False)
        execute("DELETE FROM dbo.SozcukTuruCevirileri WHERE dil_id = ?", (dil_id,), commit=False)
        execute("DELETE FROM dbo.DilCevirileri WHERE dil_id = ? OR hedef_dil_id = ?", (dil_id, dil_id), commit=False)
        execute("DELETE FROM dbo.Diller WHERE dil_id = ?", (dil_id,), commit=False)


def list_pos_admin() -> list[dict[str, Any]]:
    pos_list = query_all(
        """
        SELECT
            st.tur_id,
            st.tur_kodu,
            (SELECT COUNT(*) FROM dbo.Anlamlar a WHERE a.tur_id = st.tur_id) AS anlam_sayisi
        FROM dbo.SozcukTurleri st
        ORDER BY st.tur_id ASC
        """
    )
    trs = query_all(
        """
        SELECT stc.tur_id, stc.dil_id, d.dil_kodu, stc.tur_adi
        FROM dbo.SozcukTuruCevirileri stc
        INNER JOIN dbo.Diller d ON d.dil_id = stc.dil_id
        ORDER BY stc.dil_id ASC
        """
    )
    by_pos: dict[int, list[dict[str, Any]]] = {}
    for t in trs:
        by_pos.setdefault(t["tur_id"], []).append(t)
    for p in pos_list:
        p["ceviriler"] = by_pos.get(p["tur_id"], [])
    return pos_list


def create_pos(tur_kodu: str) -> int:
    return insert_returning_id(
        "INSERT INTO dbo.SozcukTurleri (tur_kodu) OUTPUT INSERTED.tur_id VALUES (UPPER(?))",
        (tur_kodu.strip(),),
    )


def upsert_pos_translation(tur_id: int, dil_id: int, tur_adi: str) -> None:
    exists = query_scalar(
        "SELECT 1 FROM dbo.SozcukTuruCevirileri WHERE tur_id = ? AND dil_id = ?",
        (tur_id, dil_id),
    )
    if exists:
        execute(
            "UPDATE dbo.SozcukTuruCevirileri SET tur_adi = ? WHERE tur_id = ? AND dil_id = ?",
            (tur_adi.strip(), tur_id, dil_id),
        )
    else:
        execute(
            "INSERT INTO dbo.SozcukTuruCevirileri (tur_id, dil_id, tur_adi) VALUES (?, ?, ?)",
            (tur_id, dil_id, tur_adi.strip()),
        )


def delete_pos(tur_id: int) -> None:
    in_use = query_scalar("SELECT TOP (1) 1 FROM dbo.Anlamlar WHERE tur_id = ?", (tur_id,))
    if in_use:
        raise ValueError("Bu sözcük türüne bağlı anlam kayıtları bulunduğu için silinemez.")
    execute("DELETE FROM dbo.SozcukTurleri WHERE tur_id = ?", (tur_id,))


# ============================================================================
# GÜNÜN KELİMESİ YÖNETİMİ (GununKelimesi & GununKelimesiCevirileri)
# ============================================================================


def list_wotd_admin() -> list[dict[str, Any]]:
    items = query_all(
        """
        SELECT
            gk.gunun_kelimesi_id,
            gk.tarih,
            gk.kelime_id,
            k.kelime_metni,
            d.dil_kodu
        FROM dbo.GununKelimesi gk
        INNER JOIN dbo.Kelimeler k ON k.kelime_id = gk.kelime_id
        INNER JOIN dbo.Diller d ON d.dil_id = k.dil_id
        ORDER BY gk.tarih DESC, gk.gunun_kelimesi_id DESC
        """
    )
    trs = query_all(
        """
        SELECT gkc.gunun_kelimesi_id, gkc.dil_id, d.dil_kodu, gkc.editor_notu
        FROM dbo.GununKelimesiCevirileri gkc
        INNER JOIN dbo.Diller d ON d.dil_id = gkc.dil_id
        ORDER BY gkc.dil_id ASC
        """
    )
    by_id: dict[int, list[dict[str, Any]]] = {}
    for t in trs:
        by_id.setdefault(t["gunun_kelimesi_id"], []).append(t)
    for item in items:
        item["ceviriler"] = by_id.get(item["gunun_kelimesi_id"], [])
    return items


def create_wotd(
    tarih: str, kelime_id: int, initial_dil_id: int | None = None, editor_notu: str | None = None
) -> int:
    dup = query_scalar(
        "SELECT 1 FROM dbo.GununKelimesi WHERE tarih = ? AND kelime_id = ?",
        (tarih.strip(), kelime_id),
    )
    if dup:
        raise ValueError("Seçilen tarihte bu kelime zaten Günün Kelimesi olarak tanımlanmış.")

    with transaction():
        gk_id = insert_returning_id(
            """
            INSERT INTO dbo.GununKelimesi (tarih, kelime_id)
            OUTPUT INSERTED.gunun_kelimesi_id
            VALUES (?, ?)
            """,
            (tarih.strip(), kelime_id),
            commit=False,
        )
        if initial_dil_id and editor_notu and editor_notu.strip():
            execute(
                """
                INSERT INTO dbo.GununKelimesiCevirileri (gunun_kelimesi_id, dil_id, editor_notu)
                VALUES (?, ?, ?)
                """,
                (gk_id, initial_dil_id, editor_notu.strip()),
                commit=False,
            )
    return gk_id


def upsert_wotd_translation(
    gunun_kelimesi_id: int, dil_id: int, editor_notu: str
) -> None:
    exists = query_scalar(
        "SELECT 1 FROM dbo.GununKelimesiCevirileri WHERE gunun_kelimesi_id = ? AND dil_id = ?",
        (gunun_kelimesi_id, dil_id),
    )
    if exists:
        execute(
            """
            UPDATE dbo.GununKelimesiCevirileri
            SET editor_notu = ?
            WHERE gunun_kelimesi_id = ? AND dil_id = ?
            """,
            (editor_notu.strip(), gunun_kelimesi_id, dil_id),
        )
    else:
        execute(
            """
            INSERT INTO dbo.GununKelimesiCevirileri (gunun_kelimesi_id, dil_id, editor_notu)
            VALUES (?, ?, ?)
            """,
            (gunun_kelimesi_id, dil_id, editor_notu.strip()),
        )


def delete_wotd(gunun_kelimesi_id: int) -> None:
    execute("DELETE FROM dbo.GununKelimesi WHERE gunun_kelimesi_id = ?", (gunun_kelimesi_id,))
