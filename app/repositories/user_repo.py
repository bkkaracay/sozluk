"""User accounts, Favorites, Notebooks, Spaced-Repetition Flashcards, and Word Suggestions."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from app.db import (
    execute,
    insert_returning_id,
    query_all,
    query_one,
    query_scalar,
    transaction,
)
from app.repositories.dictionary_repo import _attach_primary_definitions


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)


# ============================================================================
# KULLANICILAR (Authentication & Profile)
# ============================================================================


def get_user_by_id(kullanici_id: int) -> dict[str, Any] | None:
    sql = """
        SELECT
            u.kullanici_id,
            u.tercih_edilen_dil_id,
            u.kullanici_adi,
            u.eposta,
            u.sifre_hash,
            u.rol,
            u.kayit_tarihi,
            d.dil_kodu AS tercih_dil_kodu
        FROM dbo.Kullanicilar u
        INNER JOIN dbo.Diller d ON d.dil_id = u.tercih_edilen_dil_id
        WHERE u.kullanici_id = ?
    """
    return query_one(sql, (kullanici_id,))


def get_user_by_login(identifier: str) -> dict[str, Any] | None:
    ident = (identifier or "").strip()
    sql = """
        SELECT
            u.kullanici_id,
            u.tercih_edilen_dil_id,
            u.kullanici_adi,
            u.eposta,
            u.sifre_hash,
            u.rol,
            u.kayit_tarihi,
            d.dil_kodu AS tercih_dil_kodu
        FROM dbo.Kullanicilar u
        INNER JOIN dbo.Diller d ON d.dil_id = u.tercih_edilen_dil_id
        WHERE LOWER(u.kullanici_adi) = LOWER(?) OR LOWER(u.eposta) = LOWER(?)
    """
    return query_one(sql, (ident, ident))


def username_or_email_exists(
    kullanici_adi: str, eposta: str, exclude_user_id: int | None = None
) -> str | None:
    """Check uniqueness for `kullanici_adi` and `eposta`, returning the conflicting field name."""
    if exclude_user_id is None:
        u_hit = query_scalar(
            "SELECT 1 FROM dbo.Kullanicilar WHERE LOWER(kullanici_adi) = LOWER(?)",
            (kullanici_adi.strip(),),
        )
        if u_hit:
            return "kullanici_adi"
        e_hit = query_scalar(
            "SELECT 1 FROM dbo.Kullanicilar WHERE LOWER(eposta) = LOWER(?)",
            (eposta.strip(),),
        )
        if e_hit:
            return "eposta"
    else:
        u_hit = query_scalar(
            "SELECT 1 FROM dbo.Kullanicilar WHERE LOWER(kullanici_adi) = LOWER(?) AND kullanici_id <> ?",
            (kullanici_adi.strip(), exclude_user_id),
        )
        if u_hit:
            return "kullanici_adi"
        e_hit = query_scalar(
            "SELECT 1 FROM dbo.Kullanicilar WHERE LOWER(eposta) = LOWER(?) AND kullanici_id <> ?",
            (eposta.strip(), exclude_user_id),
        )
        if e_hit:
            return "eposta"
    return None


def create_user(
    kullanici_adi: str,
    eposta: str,
    sifre_hash: str,
    tercih_edilen_dil_id: int = 1,
    rol: str = "UYE",
) -> int:
    sql = """
        INSERT INTO dbo.Kullanicilar (tercih_edilen_dil_id, kullanici_adi, eposta, sifre_hash, rol)
        OUTPUT INSERTED.kullanici_id
        VALUES (?, ?, ?, ?, ?)
    """
    return insert_returning_id(
        sql, (tercih_edilen_dil_id, kullanici_adi.strip(), eposta.strip(), sifre_hash, rol)
    )


def update_user_profile(
    kullanici_id: int,
    kullanici_adi: str,
    eposta: str,
    tercih_edilen_dil_id: int,
) -> None:
    execute(
        """
        UPDATE dbo.Kullanicilar
        SET kullanici_adi = ?, eposta = ?, tercih_edilen_dil_id = ?
        WHERE kullanici_id = ?
        """,
        (kullanici_adi.strip(), eposta.strip(), tercih_edilen_dil_id, kullanici_id),
    )


def update_user_password(kullanici_id: int, sifre_hash: str) -> None:
    execute(
        "UPDATE dbo.Kullanicilar SET sifre_hash = ? WHERE kullanici_id = ?",
        (sifre_hash, kullanici_id),
    )


# ============================================================================
# FAVORİLER (Favoriler)
# ============================================================================


def get_user_favorites(kullanici_id: int, ui_dil_id: int = 1) -> list[dict[str, Any]]:
    sql = """
        SELECT
            f.eklenme_tarihi,
            k.kelime_id,
            k.kelime_metni,
            k.okunus_ipa,
            d.dil_kodu,
            COALESCE(dc_ui.dil_adi, UPPER(d.dil_kodu)) AS dil_adi
        FROM dbo.Favoriler f
        INNER JOIN dbo.Kelimeler k ON k.kelime_id = f.kelime_id
        INNER JOIN dbo.Diller d ON d.dil_id = k.dil_id
        LEFT JOIN dbo.DilCevirileri dc_ui
            ON dc_ui.dil_id = d.dil_id AND dc_ui.hedef_dil_id = ?
        WHERE f.kullanici_id = ?
        ORDER BY f.eklenme_tarihi DESC
    """
    rows = query_all(sql, (ui_dil_id, kullanici_id))
    return _attach_primary_definitions(rows, ui_dil_id)


def toggle_favorite(kullanici_id: int, kelime_id: int) -> bool:
    """Toggle a word in `Favoriler`. Returns True if now favorited, False if removed."""
    exists = query_scalar(
        "SELECT 1 FROM dbo.Favoriler WHERE kullanici_id = ? AND kelime_id = ?",
        (kullanici_id, kelime_id),
    )
    if exists:
        execute(
            "DELETE FROM dbo.Favoriler WHERE kullanici_id = ? AND kelime_id = ?",
            (kullanici_id, kelime_id),
        )
        return False
    execute(
        "INSERT INTO dbo.Favoriler (kullanici_id, kelime_id) VALUES (?, ?)",
        (kullanici_id, kelime_id),
    )
    return True


# ============================================================================
# KELİME DEFTERLERİ VE DEFTER İÇERİKLERİ (KelimeDefterleri & DefterIcerikleri)
# ============================================================================


def get_user_notebooks(kullanici_id: int) -> list[dict[str, Any]]:
    sql = """
        SELECT
            kd.defter_id,
            kd.kullanici_id,
            kd.defter_adi,
            kd.aciklama,
            kd.olusturma_tarihi,
            COUNT(di.kelime_id) AS kelime_sayisi
        FROM dbo.KelimeDefterleri kd
        LEFT JOIN dbo.DefterIcerikleri di ON di.defter_id = kd.defter_id
        WHERE kd.kullanici_id = ?
        GROUP BY kd.defter_id, kd.kullanici_id, kd.defter_adi, kd.aciklama, kd.olusturma_tarihi
        ORDER BY kd.olusturma_tarihi DESC, kd.defter_id DESC
    """
    return query_all(sql, (kullanici_id,))


def get_notebook_detail(
    defter_id: int, kullanici_id: int, ui_dil_id: int = 1
) -> dict[str, Any] | None:
    nb = query_one(
        """
        SELECT defter_id, kullanici_id, defter_adi, aciklama, olusturma_tarihi
        FROM dbo.KelimeDefterleri
        WHERE defter_id = ? AND kullanici_id = ?
        """,
        (defter_id, kullanici_id),
    )
    if nb is None:
        return None

    words_sql = """
        SELECT
            di.eklenme_tarihi,
            k.kelime_id,
            k.kelime_metni,
            k.okunus_ipa,
            d.dil_kodu,
            COALESCE(dc_ui.dil_adi, UPPER(d.dil_kodu)) AS dil_adi
        FROM dbo.DefterIcerikleri di
        INNER JOIN dbo.Kelimeler k ON k.kelime_id = di.kelime_id
        INNER JOIN dbo.Diller d ON d.dil_id = k.dil_id
        LEFT JOIN dbo.DilCevirileri dc_ui
            ON dc_ui.dil_id = d.dil_id AND dc_ui.hedef_dil_id = ?
        WHERE di.defter_id = ?
        ORDER BY di.eklenme_tarihi DESC
    """
    words = query_all(words_sql, (ui_dil_id, defter_id))
    nb["kelimeler"] = _attach_primary_definitions(words, ui_dil_id)
    return nb


def create_notebook(kullanici_id: int, defter_adi: str, aciklama: str | None) -> int:
    sql = """
        INSERT INTO dbo.KelimeDefterleri (kullanici_id, defter_adi, aciklama)
        OUTPUT INSERTED.defter_id
        VALUES (?, ?, ?)
    """
    return insert_returning_id(
        sql, (kullanici_id, defter_adi.strip(), (aciklama or "").strip() or None)
    )


def update_notebook(
    defter_id: int, kullanici_id: int, defter_adi: str, aciklama: str | None
) -> bool:
    affected = execute(
        """
        UPDATE dbo.KelimeDefterleri
        SET defter_adi = ?, aciklama = ?
        WHERE defter_id = ? AND kullanici_id = ?
        """,
        (defter_adi.strip(), (aciklama or "").strip() or None, defter_id, kullanici_id),
    )
    return affected > 0


def delete_notebook(defter_id: int, kullanici_id: int) -> bool:
    affected = execute(
        "DELETE FROM dbo.KelimeDefterleri WHERE defter_id = ? AND kullanici_id = ?",
        (defter_id, kullanici_id),
    )
    return affected > 0


def toggle_word_in_notebook(defter_id: int, kullanici_id: int, kelime_id: int) -> bool:
    """Add or remove a word in a user's notebook. Returns True if present after toggle."""
    owner = query_scalar(
        "SELECT 1 FROM dbo.KelimeDefterleri WHERE defter_id = ? AND kullanici_id = ?",
        (defter_id, kullanici_id),
    )
    if not owner:
        raise PermissionError("Bu kelime defterine erişim izniniz yok.")

    exists = query_scalar(
        "SELECT 1 FROM dbo.DefterIcerikleri WHERE defter_id = ? AND kelime_id = ?",
        (defter_id, kelime_id),
    )
    if exists:
        execute(
            "DELETE FROM dbo.DefterIcerikleri WHERE defter_id = ? AND kelime_id = ?",
            (defter_id, kelime_id),
        )
        return False
    execute(
        "INSERT INTO dbo.DefterIcerikleri (defter_id, kelime_id) VALUES (?, ?)",
        (defter_id, kelime_id),
    )
    return True


def remove_word_from_notebook(defter_id: int, kullanici_id: int, kelime_id: int) -> bool:
    owner = query_scalar(
        "SELECT 1 FROM dbo.KelimeDefterleri WHERE defter_id = ? AND kullanici_id = ?",
        (defter_id, kullanici_id),
    )
    if not owner:
        return False
    affected = execute(
        "DELETE FROM dbo.DefterIcerikleri WHERE defter_id = ? AND kelime_id = ?",
        (defter_id, kelime_id),
    )
    return affected > 0


# ============================================================================
# FLASHCARD İLERLEMESİ (FlashcardIlerlemesi - Spaced Repetition)
# ============================================================================

SRS_INTERVAL_DAYS: dict[int, int] = {
    0: 1,   # Wrong answer -> reset streak to 0, repeat tomorrow (+1 day)
    1: 1,   # 1st consecutive correct -> +1 day
    2: 3,   # 2nd consecutive correct -> +3 days
    3: 7,   # 3rd consecutive correct -> +7 days (matches proje_raporu.pdf Section 3.1/3.2!)
    4: 14,  # 4th consecutive correct -> +14 days
}
SRS_MAX_INTERVAL_DAYS = 30


def calculate_next_interval_days(ust_uste_dogru: int) -> int:
    if ust_uste_dogru <= 0:
        return 1
    return SRS_INTERVAL_DAYS.get(ust_uste_dogru, SRS_MAX_INTERVAL_DAYS)


def ensure_flashcard(kullanici_id: int, kelime_id: int) -> bool:
    """Add `kelime_id` to user's flashcard deck if not present. Returns True if newly added."""
    exists = query_scalar(
        "SELECT 1 FROM dbo.FlashcardIlerlemesi WHERE kullanici_id = ? AND kelime_id = ?",
        (kullanici_id, kelime_id),
    )
    if exists:
        return False
    execute(
        """
        INSERT INTO dbo.FlashcardIlerlemesi
            (kullanici_id, kelime_id, dogru_sayisi, yanlis_sayisi, ust_uste_dogru, son_calisma_tarihi, sonraki_tekrar_tarihi)
        VALUES (?, ?, 0, 0, 0, NULL, NULL)
        """,
        (kullanici_id, kelime_id),
    )
    return True


def remove_flashcard(kullanici_id: int, kelime_id: int) -> bool:
    affected = execute(
        "DELETE FROM dbo.FlashcardIlerlemesi WHERE kullanici_id = ? AND kelime_id = ?",
        (kullanici_id, kelime_id),
    )
    return affected > 0


def get_user_flashcard_stats(kullanici_id: int) -> dict[str, int]:
    now = _utc_now()
    row = query_one(
        """
        SELECT
            COUNT(*) AS toplam_kart,
            SUM(CASE WHEN sonraki_tekrar_tarihi IS NULL OR sonraki_tekrar_tarihi <= ? THEN 1 ELSE 0 END) AS tekrari_gelen,
            COALESCE(SUM(dogru_sayisi), 0) AS toplam_dogru,
            COALESCE(SUM(yanlis_sayisi), 0) AS toplam_yanlis,
            COALESCE(MAX(ust_uste_dogru), 0) AS en_yuksek_seri
        FROM dbo.FlashcardIlerlemesi
        WHERE kullanici_id = ?
        """,
        (now, kullanici_id),
    )
    if not row:
        return {
            "toplam_kart": 0,
            "tekrari_gelen": 0,
            "toplam_dogru": 0,
            "toplam_yanlis": 0,
            "en_yuksek_seri": 0,
        }
    return {
        "toplam_kart": int(row["toplam_kart"] or 0),
        "tekrari_gelen": int(row["tekrari_gelen"] or 0),
        "toplam_dogru": int(row["toplam_dogru"] or 0),
        "toplam_yanlis": int(row["toplam_yanlis"] or 0),
        "en_yuksek_seri": int(row["en_yuksek_seri"] or 0),
    }


def get_user_flashcards_list(kullanici_id: int, ui_dil_id: int = 1) -> list[dict[str, Any]]:
    now = _utc_now()
    sql = """
        SELECT
            fi.kelime_id,
            fi.dogru_sayisi,
            fi.yanlis_sayisi,
            fi.ust_uste_dogru,
            fi.son_calisma_tarihi,
            fi.sonraki_tekrar_tarihi,
            CASE
                WHEN fi.sonraki_tekrar_tarihi IS NULL OR fi.sonraki_tekrar_tarihi <= ? THEN 1
                ELSE 0
            END AS is_due,
            k.kelime_metni,
            k.okunus_ipa,
            d.dil_kodu,
            COALESCE(dc_ui.dil_adi, UPPER(d.dil_kodu)) AS dil_adi
        FROM dbo.FlashcardIlerlemesi fi
        INNER JOIN dbo.Kelimeler k ON k.kelime_id = fi.kelime_id
        INNER JOIN dbo.Diller d ON d.dil_id = k.dil_id
        LEFT JOIN dbo.DilCevirileri dc_ui
            ON dc_ui.dil_id = d.dil_id AND dc_ui.hedef_dil_id = ?
        WHERE fi.kullanici_id = ?
        ORDER BY
            CASE WHEN fi.sonraki_tekrar_tarihi IS NULL THEN 0 ELSE 1 END ASC,
            fi.sonraki_tekrar_tarihi ASC,
            k.kelime_metni ASC
    """
    rows = query_all(sql, (now, ui_dil_id, kullanici_id))
    return _attach_primary_definitions(rows, ui_dil_id)


def get_flashcard_study_deck(
    kullanici_id: int,
    ui_dil_id: int = 1,
    mode: str = "due",
    defter_id: int | None = None,
) -> list[dict[str, Any]]:
    """Build an interactive flashcard study deck with senses, translations, and examples."""
    if defter_id is not None:
        nb = get_notebook_detail(defter_id, kullanici_id, ui_dil_id)
        if nb is None:
            return []
        with transaction():
            for w in nb["kelimeler"]:
                exists = query_scalar(
                    "SELECT 1 FROM dbo.FlashcardIlerlemesi WHERE kullanici_id = ? AND kelime_id = ?",
                    (kullanici_id, w["kelime_id"]),
                )
                if not exists:
                    execute(
                        """
                        INSERT INTO dbo.FlashcardIlerlemesi
                            (kullanici_id, kelime_id, dogru_sayisi, yanlis_sayisi, ust_uste_dogru)
                        VALUES (?, ?, 0, 0, 0)
                        """,
                        (kullanici_id, w["kelime_id"]),
                        commit=False,
                    )
        all_cards = get_user_flashcards_list(kullanici_id, ui_dil_id)
        nb_word_ids = {w["kelime_id"] for w in nb["kelimeler"]}
        cards = [c for c in all_cards if c["kelime_id"] in nb_word_ids]
    else:
        all_cards = get_user_flashcards_list(kullanici_id, ui_dil_id)
        if mode == "due":
            cards = [c for c in all_cards if c["is_due"]]
        else:
            cards = all_cards

    if not cards:
        return []

    word_ids = [c["kelime_id"] for c in cards]
    ph = ",".join("?" for _ in word_ids)

    # Fetch senses, translations, and one example sentence per sense for card backs
    senses_sql = f"""
        SELECT
            a.anlam_id,
            a.kelime_id,
            COALESCE(stc_ui.tur_adi, stc_tr.tur_adi, st.tur_kodu) AS tur_adi,
            COALESCE(ac_ui.tanim_metni, ac_tr.tanim_metni, ac_en.tanim_metni, N'') AS tanim_metni,
            (
                SELECT TOP (1) oc.cumle_metni
                FROM dbo.OrnekCumleler oc
                WHERE oc.anlam_id = a.anlam_id
                ORDER BY oc.cumle_id ASC
            ) AS ornek_cumle
        FROM dbo.Anlamlar a
        INNER JOIN dbo.SozcukTurleri st ON st.tur_id = a.tur_id
        LEFT JOIN dbo.SozcukTuruCevirileri stc_ui
            ON stc_ui.tur_id = st.tur_id AND stc_ui.dil_id = ?
        LEFT JOIN dbo.SozcukTuruCevirileri stc_tr
            ON stc_tr.tur_id = st.tur_id AND stc_tr.dil_id = 1
        LEFT JOIN dbo.AnlamCevirileri ac_ui
            ON ac_ui.anlam_id = a.anlam_id AND ac_ui.dil_id = ?
        LEFT JOIN dbo.AnlamCevirileri ac_tr
            ON ac_tr.anlam_id = a.anlam_id AND ac_tr.dil_id = 1
        LEFT JOIN dbo.AnlamCevirileri ac_en
            ON ac_en.anlam_id = a.anlam_id AND ac_en.dil_id = 2
        WHERE a.kelime_id IN ({ph})
        ORDER BY a.anlam_id ASC
    """
    senses = query_all(senses_sql, [ui_dil_id, ui_dil_id, *word_ids])
    sense_ids = [s["anlam_id"] for s in senses]

    trans_by_sense: dict[int, list[str]] = {}
    if sense_ids:
        sph = ",".join("?" for _ in sense_ids)
        rels = query_all(
            f"""
            SELECT
                CASE
                    WHEN ai.kaynak_anlam_id IN ({sph}) THEN ai.kaynak_anlam_id
                    ELSE ai.hedef_anlam_id
                END AS yerel_anlam_id,
                k_other.kelime_metni,
                d_other.dil_kodu
            FROM dbo.AnlamIliskileri ai
            INNER JOIN dbo.Anlamlar a_other
                ON a_other.anlam_id = CASE
                    WHEN ai.kaynak_anlam_id IN ({sph}) THEN ai.hedef_anlam_id
                    ELSE ai.kaynak_anlam_id
                END
            INNER JOIN dbo.Kelimeler k_other ON k_other.kelime_id = a_other.kelime_id
            INNER JOIN dbo.Diller d_other ON d_other.dil_id = k_other.dil_id
            WHERE (ai.kaynak_anlam_id IN ({sph}) OR ai.hedef_anlam_id IN ({sph}))
              AND ai.iliski_turu = N'CEVIRI'
            """,
            [*sense_ids, *sense_ids, *sense_ids, *sense_ids],
        )
        for r in rels:
            label = f"{r['kelime_metni']} ({r['dil_kodu']})"
            bucket = trans_by_sense.setdefault(r["yerel_anlam_id"], [])
            if label not in bucket:
                bucket.append(label)

    senses_by_word: dict[int, list[dict[str, Any]]] = {}
    for s in senses:
        s["ceviriler"] = trans_by_sense.get(s["anlam_id"], [])
        senses_by_word.setdefault(s["kelime_id"], []).append(s)

    for c in cards:
        c["anlam_detaylari"] = senses_by_word.get(c["kelime_id"], [])

    return cards


def record_flashcard_review(
    kullanici_id: int, kelime_id: int, is_correct: bool
) -> dict[str, Any]:
    """Update `FlashcardIlerlemesi` using spaced-repetition intervals."""
    ensure_flashcard(kullanici_id, kelime_id)
    current = query_one(
        """
        SELECT dogru_sayisi, yanlis_sayisi, ust_uste_dogru
        FROM dbo.FlashcardIlerlemesi
        WHERE kullanici_id = ? AND kelime_id = ?
        """,
        (kullanici_id, kelime_id),
    )
    assert current is not None

    dogru = int(current["dogru_sayisi"] or 0)
    yanlis = int(current["yanlis_sayisi"] or 0)
    seri = int(current["ust_uste_dogru"] or 0)

    if is_correct:
        dogru += 1
        seri += 1
    else:
        yanlis += 1
        seri = 0

    interval_days = calculate_next_interval_days(seri)
    now = _utc_now()
    next_review = now + timedelta(days=interval_days)

    execute(
        """
        UPDATE dbo.FlashcardIlerlemesi
        SET dogru_sayisi = ?,
            yanlis_sayisi = ?,
            ust_uste_dogru = ?,
            son_calisma_tarihi = ?,
            sonraki_tekrar_tarihi = ?
        WHERE kullanici_id = ? AND kelime_id = ?
        """,
        (dogru, yanlis, seri, now, next_review, kullanici_id, kelime_id),
    )

    return {
        "kelime_id": kelime_id,
        "dogru_sayisi": dogru,
        "yanlis_sayisi": yanlis,
        "ust_uste_dogru": seri,
        "interval_days": interval_days,
        "son_calisma_tarihi": now.strftime("%Y-%m-%d %H:%M"),
        "sonraki_tekrar_tarihi": next_review.strftime("%Y-%m-%d %H:%M"),
    }


# ============================================================================
# KELİME ÖNERİLERİ (KelimeOnerileri)
# ============================================================================


def create_suggestion(
    kullanici_id: int, dil_id: int, onerilen_kelime: str, onerilen_anlam: str
) -> int:
    sql = """
        INSERT INTO dbo.KelimeOnerileri (kullanici_id, dil_id, onerilen_kelime, onerilen_anlam, durum)
        OUTPUT INSERTED.oneri_id
        VALUES (?, ?, ?, ?, N'BEKLEMEDE')
    """
    return insert_returning_id(
        sql, (kullanici_id, dil_id, onerilen_kelime.strip(), onerilen_anlam.strip())
    )


def get_user_suggestions(kullanici_id: int, ui_dil_id: int = 1) -> list[dict[str, Any]]:
    sql = """
        SELECT
            ko.oneri_id,
            ko.dil_id,
            ko.onerilen_kelime,
            ko.onerilen_anlam,
            ko.durum,
            ko.oneri_tarihi,
            d.dil_kodu,
            COALESCE(dc_ui.dil_adi, UPPER(d.dil_kodu)) AS dil_adi
        FROM dbo.KelimeOnerileri ko
        INNER JOIN dbo.Diller d ON d.dil_id = ko.dil_id
        LEFT JOIN dbo.DilCevirileri dc_ui
            ON dc_ui.dil_id = d.dil_id AND dc_ui.hedef_dil_id = ?
        WHERE ko.kullanici_id = ?
        ORDER BY ko.oneri_tarihi DESC, ko.oneri_id DESC
    """
    return query_all(sql, (ui_dil_id, kullanici_id))
