"""Dictionary search, Word of the Day, category browsing, and rich word detail queries."""

from __future__ import annotations

from typing import Any

from app.db import query_all, query_one, query_scalar


def _attach_primary_definitions(
    words: list[dict[str, Any]],
    ui_dil_id: int,
    target_dil_id: int | None = None,
) -> list[dict[str, Any]]:
    """Enrich word summary rows with sense count, primary definition in `target_dil_id`,
    and direct `CEVIRI` equivalents in `target_dil_id`."""
    if not words:
        return words

    eff_target_dil_id = target_dil_id or ui_dil_id
    word_ids = [w["kelime_id"] for w in words]
    placeholders = ",".join("?" for _ in word_ids)

    sense_sql = f"""
        SELECT
            a.anlam_id,
            a.kelime_id,
            a.kullanim_sikligi_kodu,
            COALESCE(stc_ui.tur_adi, stc_tr.tur_adi, st.tur_kodu) AS tur_adi,
            COALESCE(
                ac_target.tanim_metni,
                ac_ui.tanim_metni,
                ac_tr.tanim_metni,
                ac_en.tanim_metni,
                N''
            ) AS tanim_metni
        FROM dbo.Anlamlar a
        INNER JOIN dbo.SozcukTurleri st ON st.tur_id = a.tur_id
        LEFT JOIN dbo.SozcukTuruCevirileri stc_ui
            ON stc_ui.tur_id = st.tur_id AND stc_ui.dil_id = ?
        LEFT JOIN dbo.SozcukTuruCevirileri stc_tr
            ON stc_tr.tur_id = st.tur_id AND stc_tr.dil_id = 1
        LEFT JOIN dbo.AnlamCevirileri ac_target
            ON ac_target.anlam_id = a.anlam_id AND ac_target.dil_id = ?
        LEFT JOIN dbo.AnlamCevirileri ac_ui
            ON ac_ui.anlam_id = a.anlam_id AND ac_ui.dil_id = ?
        LEFT JOIN dbo.AnlamCevirileri ac_tr
            ON ac_tr.anlam_id = a.anlam_id AND ac_tr.dil_id = 1
        LEFT JOIN dbo.AnlamCevirileri ac_en
            ON ac_en.anlam_id = a.anlam_id AND ac_en.dil_id = 2
        WHERE a.kelime_id IN ({placeholders})
        ORDER BY a.anlam_id ASC
    """
    sense_rows = query_all(
        sense_sql, [ui_dil_id, eff_target_dil_id, ui_dil_id, *word_ids]
    )

    by_word: dict[int, list[dict[str, Any]]] = {}
    sense_to_word: dict[int, int] = {}
    all_sense_ids: list[int] = []
    for row in sense_rows:
        by_word.setdefault(row["kelime_id"], []).append(row)
        sense_to_word[row["anlam_id"]] = row["kelime_id"]
        all_sense_ids.append(row["anlam_id"])

    # Fetch direct CEVIRI words in `eff_target_dil_id` when target language is selected
    translations_by_word: dict[int, list[str]] = {}
    if all_sense_ids:
        sph = ",".join("?" for _ in all_sense_ids)
        tr_sql = f"""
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
              AND k_other.dil_id = ?
            ORDER BY ai.iliski_id ASC
        """
        tr_rows = query_all(
            tr_sql,
            [*all_sense_ids, *all_sense_ids, *all_sense_ids, *all_sense_ids, eff_target_dil_id],
        )
        for tr_r in tr_rows:
            wid = sense_to_word.get(tr_r["yerel_anlam_id"])
            if wid is not None:
                bucket = translations_by_word.setdefault(wid, [])
                if tr_r["kelime_metni"] not in bucket:
                    bucket.append(tr_r["kelime_metni"])

    alt_sql = f"""
        SELECT kelime_id, alternatif_yazim, yazim_bolge_kodu
        FROM dbo.YazimBicimleri
        WHERE kelime_id IN ({placeholders})
        ORDER BY yazim_id ASC
    """
    alt_rows = query_all(alt_sql, word_ids)
    alts_by_word: dict[int, list[dict[str, Any]]] = {}
    for row in alt_rows:
        alts_by_word.setdefault(row["kelime_id"], []).append(row)

    for w in words:
        senses = by_word.get(w["kelime_id"], [])
        w["anlam_sayisi"] = len(senses)
        w["ilk_anlam"] = senses[0]["tanim_metni"] if senses else ""
        w["ilk_tur_adi"] = senses[0]["tur_adi"] if senses else ""
        w["yazim_bicimleri"] = alts_by_word.get(w["kelime_id"], [])
        w["hedef_ceviriler"] = translations_by_word.get(w["kelime_id"], [])

    return words


def search_words(
    q: str = "",
    ui_dil_id: int = 1,
    source_dil_id: int | None = None,
    target_dil_id: int | None = None,
    tur_id: int | None = None,
    kategori_id: int | None = None,
    limit: int = 40,
) -> list[dict[str, Any]]:
    """Smart search matching `Kelimeler.kelime_metni` AND `YazimBicimleri.alternatif_yazim`."""
    q_clean = (q or "").strip()
    params: list[Any] = [ui_dil_id]

    matched_alt_expr = "NULL"
    matched_region_expr = "NULL"
    if q_clean:
        like_any = f"%{q_clean}%"
        matched_alt_expr = (
            "(SELECT TOP (1) yb_m.alternatif_yazim FROM dbo.YazimBicimleri yb_m "
            "WHERE yb_m.kelime_id = k.kelime_id AND LOWER(yb_m.alternatif_yazim) LIKE LOWER(?) "
            "AND LOWER(yb_m.alternatif_yazim) <> LOWER(k.kelime_metni) ORDER BY yb_m.yazim_id ASC)"
        )
        matched_region_expr = (
            "(SELECT TOP (1) yb_m.yazim_bolge_kodu FROM dbo.YazimBicimleri yb_m "
            "WHERE yb_m.kelime_id = k.kelime_id AND LOWER(yb_m.alternatif_yazim) LIKE LOWER(?) "
            "AND LOWER(yb_m.alternatif_yazim) <> LOWER(k.kelime_metni) ORDER BY yb_m.yazim_id ASC)"
        )
        params.extend([like_any, like_any])

    where_clauses: list[str] = []
    if q_clean:
        like_any = f"%{q_clean}%"
        where_clauses.append(
            """(
                LOWER(k.kelime_metni) LIKE LOWER(?)
                OR EXISTS (
                    SELECT 1 FROM dbo.YazimBicimleri yb
                    WHERE yb.kelime_id = k.kelime_id
                      AND LOWER(yb.alternatif_yazim) LIKE LOWER(?)
                )
            )"""
        )
        params.extend([like_any, like_any])

    if source_dil_id:
        where_clauses.append("k.dil_id = ?")
        params.append(source_dil_id)

    if tur_id:
        where_clauses.append(
            "EXISTS (SELECT 1 FROM dbo.Anlamlar a_t WHERE a_t.kelime_id = k.kelime_id AND a_t.tur_id = ?)"
        )
        params.append(tur_id)

    if kategori_id:
        where_clauses.append(
            """EXISTS (
                SELECT 1
                FROM dbo.Anlamlar a_k
                INNER JOIN dbo.AnlamKategorileri ak ON ak.anlam_id = a_k.anlam_id
                WHERE a_k.kelime_id = k.kelime_id AND ak.kategori_id = ?
            )"""
        )
        params.append(kategori_id)

    where_sql = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

    if q_clean:
        like_prefix = f"{q_clean}%"
        order_sql = """
            ORDER BY
                CASE
                    WHEN LOWER(k.kelime_metni) = LOWER(?) THEN 0
                    WHEN EXISTS (
                        SELECT 1 FROM dbo.YazimBicimleri yb_e
                        WHERE yb_e.kelime_id = k.kelime_id AND LOWER(yb_e.alternatif_yazim) = LOWER(?)
                    ) THEN 1
                    WHEN LOWER(k.kelime_metni) LIKE LOWER(?) THEN 2
                    ELSE 3
                END ASC,
                k.kelime_metni ASC
        """
        params.extend([q_clean, q_clean, like_prefix])
    else:
        order_sql = "ORDER BY k.kelime_metni ASC"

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
            {matched_alt_expr} AS eslesen_yazim,
            {matched_region_expr} AS eslesen_bolge
        FROM dbo.Kelimeler k
        INNER JOIN dbo.Diller d ON d.dil_id = k.dil_id
        LEFT JOIN dbo.DilCevirileri dc_ui
            ON dc_ui.dil_id = d.dil_id AND dc_ui.hedef_dil_id = ?
        {where_sql}
        {order_sql}
        OFFSET 0 ROWS FETCH NEXT ? ROWS ONLY
    """
    # Note: dc_ui parameter `?` appears AFTER matched_alt_expr/matched_region_expr in SQL text!
    # Re-align parameter order accurately to match SQL `?` order:
    ordered_params: list[Any] = []
    if q_clean:
        like_any = f"%{q_clean}%"
        ordered_params.extend([like_any, like_any])
    ordered_params.append(ui_dil_id)
    if q_clean:
        like_any = f"%{q_clean}%"
        ordered_params.extend([like_any, like_any])
    if source_dil_id:
        ordered_params.append(source_dil_id)
    if tur_id:
        ordered_params.append(tur_id)
    if kategori_id:
        ordered_params.append(kategori_id)
    if q_clean:
        ordered_params.extend([q_clean, q_clean, f"{q_clean}%"])
    ordered_params.append(int(limit))

    words = query_all(sql, ordered_params)
    return _attach_primary_definitions(words, ui_dil_id, target_dil_id=target_dil_id)


def autocomplete_words(
    q: str,
    ui_dil_id: int = 1,
    source_dil_id: int | None = None,
    target_dil_id: int | None = None,
    limit: int = 8,
) -> list[dict[str, Any]]:
    """Fast autocomplete endpoint results including regional/alternative spellings."""
    q_clean = (q or "").strip()
    if not q_clean:
        return []
    rows = search_words(
        q=q_clean,
        ui_dil_id=ui_dil_id,
        source_dil_id=source_dil_id,
        target_dil_id=target_dil_id,
        limit=limit,
    )
    return [
        {
            "kelime_id": r["kelime_id"],
            "kelime_metni": r["kelime_metni"],
            "okunus_ipa": r["okunus_ipa"] or "",
            "dil_kodu": r["dil_kodu"],
            "dil_adi": r["dil_adi"],
            "eslesen_yazim": r.get("eslesen_yazim") or "",
            "eslesen_bolge": r.get("eslesen_bolge") or "",
            "ilk_tur_adi": r.get("ilk_tur_adi") or "",
            "ilk_anlam": r.get("ilk_anlam") or "",
            "hedef_ceviriler": r.get("hedef_ceviriler") or [],
        }
        for r in rows
    ]


def get_words_of_the_day(ui_dil_id: int = 1) -> list[dict[str, Any]]:
    """Fetch Word of the Day records (`GununKelimesi` + `GununKelimesiCevirileri`)."""
    latest_date = query_scalar(
        "SELECT MAX(tarih) FROM dbo.GununKelimesi WHERE tarih <= CAST(SYSUTCDATETIME() AS DATE)"
    )
    if latest_date is None:
        latest_date = query_scalar("SELECT MAX(tarih) FROM dbo.GununKelimesi")
    if latest_date is None:
        return []

    sql = """
        SELECT
            gk.gunun_kelimesi_id,
            gk.tarih,
            k.kelime_id,
            k.kelime_metni,
            k.okunus_ipa,
            d.dil_kodu,
            COALESCE(dc_ui.dil_adi, UPPER(d.dil_kodu)) AS dil_adi,
            COALESCE(gkc_ui.editor_notu, gkc_tr.editor_notu, gkc_en.editor_notu, N'') AS editor_notu
        FROM dbo.GununKelimesi gk
        INNER JOIN dbo.Kelimeler k ON k.kelime_id = gk.kelime_id
        INNER JOIN dbo.Diller d ON d.dil_id = k.dil_id
        LEFT JOIN dbo.DilCevirileri dc_ui
            ON dc_ui.dil_id = d.dil_id AND dc_ui.hedef_dil_id = ?
        LEFT JOIN dbo.GununKelimesiCevirileri gkc_ui
            ON gkc_ui.gunun_kelimesi_id = gk.gunun_kelimesi_id AND gkc_ui.dil_id = ?
        LEFT JOIN dbo.GununKelimesiCevirileri gkc_tr
            ON gkc_tr.gunun_kelimesi_id = gk.gunun_kelimesi_id AND gkc_tr.dil_id = 1
        LEFT JOIN dbo.GununKelimesiCevirileri gkc_en
            ON gkc_en.gunun_kelimesi_id = gk.gunun_kelimesi_id AND gkc_en.dil_id = 2
        WHERE gk.tarih = ?
        ORDER BY gk.gunun_kelimesi_id ASC
    """
    rows = query_all(sql, (ui_dil_id, ui_dil_id, latest_date))
    return _attach_primary_definitions(rows, ui_dil_id)


def get_featured_words(ui_dil_id: int = 1, limit: int = 8) -> list[dict[str, Any]]:
    """Fetch featured words for the discovery homepage."""
    return search_words(q="", ui_dil_id=ui_dil_id, limit=limit)


def get_word_detail(
    kelime_id: int,
    ui_dil_id: int = 1,
    user_id: int | None = None,
    target_dil_id: int | None = None,
) -> dict[str, Any] | None:
    """Assemble the complete word detail view across all related normalized tables."""
    eff_target_dil_id = target_dil_id or ui_dil_id
    word_sql = """
        SELECT
            k.kelime_id,
            k.dil_id,
            k.kelime_metni,
            k.okunus_ipa,
            k.olusturma_tarihi,
            d.dil_kodu,
            COALESCE(dc_ui.dil_adi, UPPER(d.dil_kodu)) AS dil_adi
        FROM dbo.Kelimeler k
        INNER JOIN dbo.Diller d ON d.dil_id = k.dil_id
        LEFT JOIN dbo.DilCevirileri dc_ui
            ON dc_ui.dil_id = d.dil_id AND dc_ui.hedef_dil_id = ?
        WHERE k.kelime_id = ?
    """
    word = query_one(word_sql, (ui_dil_id, kelime_id))
    if word is None:
        return None

    # Alternative spellings (YazimBicimleri)
    word["yazim_bicimleri"] = query_all(
        """
        SELECT yazim_id, alternatif_yazim, yazim_bolge_kodu
        FROM dbo.YazimBicimleri
        WHERE kelime_id = ?
        ORDER BY yazim_id ASC
        """,
        (kelime_id,),
    )

    # Localized etymology (KelimeKokenCevirileri)
    etymologies = query_all(
        """
        SELECT
            kkc.dil_id,
            d.dil_kodu,
            COALESCE(dc_ui.dil_adi, UPPER(d.dil_kodu)) AS dil_adi,
            kkc.koken_bilgisi
        FROM dbo.KelimeKokenCevirileri kkc
        INNER JOIN dbo.Diller d ON d.dil_id = kkc.dil_id
        LEFT JOIN dbo.DilCevirileri dc_ui
            ON dc_ui.dil_id = d.dil_id AND dc_ui.hedef_dil_id = ?
        WHERE kkc.kelime_id = ?
        ORDER BY
            CASE
                WHEN kkc.dil_id = ? THEN 0
                WHEN kkc.dil_id = ? THEN 1
                WHEN kkc.dil_id = 1 THEN 2
                ELSE 3
            END,
            kkc.dil_id ASC
        """,
        (ui_dil_id, kelime_id, eff_target_dil_id, ui_dil_id),
    )
    word["kokenler"] = etymologies
    word["secili_koken"] = etymologies[0]["koken_bilgisi"] if etymologies else None

    # Meanings (Anlamlar + SozcukTurleri + SozcukTuruCevirileri)
    senses = query_all(
        """
        SELECT
            a.anlam_id,
            a.kelime_id,
            a.tur_id,
            a.kullanim_sikligi_kodu,
            st.tur_kodu,
            COALESCE(stc_ui.tur_adi, stc_tr.tur_adi, st.tur_kodu) AS tur_adi
        FROM dbo.Anlamlar a
        INNER JOIN dbo.SozcukTurleri st ON st.tur_id = a.tur_id
        LEFT JOIN dbo.SozcukTuruCevirileri stc_ui
            ON stc_ui.tur_id = st.tur_id AND stc_ui.dil_id = ?
        LEFT JOIN dbo.SozcukTuruCevirileri stc_tr
            ON stc_tr.tur_id = st.tur_id AND stc_tr.dil_id = 1
        WHERE a.kelime_id = ?
        ORDER BY a.anlam_id ASC
        """,
        (ui_dil_id, kelime_id),
    )

    sense_ids = [s["anlam_id"] for s in senses]
    all_synonyms: list[dict[str, Any]] = []
    all_antonyms: list[dict[str, Any]] = []
    seen_syn_ids: set[int] = set()
    seen_ant_ids: set[int] = set()

    if sense_ids:
        ph = ",".join("?" for _ in sense_ids)

        # AnlamCevirileri (prioritizing selected target language B, then UI language)
        defs = query_all(
            f"""
            SELECT
                ac.anlam_id,
                ac.dil_id,
                d.dil_kodu,
                COALESCE(dc_ui.dil_adi, UPPER(d.dil_kodu)) AS dil_adi,
                ac.tanim_metni,
                ac.yaygin_kullanim
            FROM dbo.AnlamCevirileri ac
            INNER JOIN dbo.Diller d ON d.dil_id = ac.dil_id
            LEFT JOIN dbo.DilCevirileri dc_ui
                ON dc_ui.dil_id = d.dil_id AND dc_ui.hedef_dil_id = ?
            WHERE ac.anlam_id IN ({ph})
            ORDER BY
                CASE
                    WHEN ac.dil_id = ? THEN 0
                    WHEN ac.dil_id = ? THEN 1
                    WHEN ac.dil_id = 1 THEN 2
                    ELSE 3
                END,
                ac.dil_id ASC
            """,
            [ui_dil_id, *sense_ids, eff_target_dil_id, ui_dil_id],
        )
        defs_by_sense: dict[int, list[dict[str, Any]]] = {}
        for d_row in defs:
            defs_by_sense.setdefault(d_row["anlam_id"], []).append(d_row)

        # AnlamKategorileri + Kategoriler + KategoriCevirileri
        cats = query_all(
            f"""
            SELECT
                ak.anlam_id,
                kat.kategori_id,
                kat.kategori_kodu,
                COALESCE(kc_ui.kategori_adi, kc_tr.kategori_adi, kat.kategori_kodu) AS kategori_adi
            FROM dbo.AnlamKategorileri ak
            INNER JOIN dbo.Kategoriler kat ON kat.kategori_id = ak.kategori_id
            LEFT JOIN dbo.KategoriCevirileri kc_ui
                ON kc_ui.kategori_id = kat.kategori_id AND kc_ui.dil_id = ?
            LEFT JOIN dbo.KategoriCevirileri kc_tr
                ON kc_tr.kategori_id = kat.kategori_id AND kc_tr.dil_id = 1
            WHERE ak.anlam_id IN ({ph})
            ORDER BY kat.kategori_id ASC
            """,
            [ui_dil_id, *sense_ids],
        )
        cats_by_sense: dict[int, list[dict[str, Any]]] = {}
        for c_row in cats:
            cats_by_sense.setdefault(c_row["anlam_id"], []).append(c_row)

        # AnlamIliskileri (bidirectional resolution, prioritizing target language B for CEVIRI)
        rels = query_all(
            f"""
            SELECT
                ai.iliski_id,
                ai.kaynak_anlam_id,
                ai.hedef_anlam_id,
                ai.iliski_turu,
                a_other.anlam_id AS bagli_anlam_id,
                k_other.kelime_id AS bagli_kelime_id,
                k_other.kelime_metni AS bagli_kelime_metni,
                k_other.dil_id AS bagli_dil_id,
                d_other.dil_kodu AS bagli_dil_kodu,
                CASE
                    WHEN ai.kaynak_anlam_id IN ({ph}) THEN ai.kaynak_anlam_id
                    ELSE ai.hedef_anlam_id
                END AS yerel_anlam_id
            FROM dbo.AnlamIliskileri ai
            INNER JOIN dbo.Anlamlar a_other
                ON a_other.anlam_id = CASE
                    WHEN ai.kaynak_anlam_id IN ({ph}) THEN ai.hedef_anlam_id
                    ELSE ai.kaynak_anlam_id
                END
            INNER JOIN dbo.Kelimeler k_other ON k_other.kelime_id = a_other.kelime_id
            INNER JOIN dbo.Diller d_other ON d_other.dil_id = k_other.dil_id
            WHERE ai.kaynak_anlam_id IN ({ph}) OR ai.hedef_anlam_id IN ({ph})
            ORDER BY
                CASE WHEN k_other.dil_id = ? THEN 0 ELSE 1 END ASC,
                ai.iliski_id ASC
            """,
            [*sense_ids, *sense_ids, *sense_ids, *sense_ids, eff_target_dil_id],
        )
        rels_by_sense: dict[int, dict[str, list[dict[str, Any]]]] = {}
        for r_row in rels:
            sid = r_row["yerel_anlam_id"]
            bucket = rels_by_sense.setdefault(
                sid, {"CEVIRI": [], "ES_ANLAM": [], "ZIT_ANLAM": []}
            )
            turu = r_row["iliski_turu"]
            existing_ids = {x["bagli_anlam_id"] for x in bucket.get(turu, [])}
            if r_row["bagli_anlam_id"] not in existing_ids:
                bucket.setdefault(turu, []).append(r_row)

            if turu == "ES_ANLAM" and r_row["bagli_kelime_id"] not in seen_syn_ids:
                seen_syn_ids.add(r_row["bagli_kelime_id"])
                all_synonyms.append(r_row)
            elif turu == "ZIT_ANLAM" and r_row["bagli_kelime_id"] not in seen_ant_ids:
                seen_ant_ids.add(r_row["bagli_kelime_id"])
                all_antonyms.append(r_row)

        # OrnekCumleler + CumleCevirileri
        examples = query_all(
            f"""
            SELECT
                oc.cumle_id,
                oc.anlam_id,
                oc.cumle_metni
            FROM dbo.OrnekCumleler oc
            WHERE oc.anlam_id IN ({ph})
            ORDER BY oc.cumle_id ASC
            """,
            sense_ids,
        )
        example_ids = [e["cumle_id"] for e in examples]
        ex_trans_by_id: dict[int, list[dict[str, Any]]] = {}
        if example_ids:
            eph = ",".join("?" for _ in example_ids)
            ex_trans = query_all(
                f"""
                SELECT
                    cc.cumle_id,
                    cc.hedef_dil_id,
                    d.dil_kodu,
                    COALESCE(dc_ui.dil_adi, UPPER(d.dil_kodu)) AS dil_adi,
                    cc.ceviri_metni
                FROM dbo.CumleCevirileri cc
                INNER JOIN dbo.Diller d ON d.dil_id = cc.hedef_dil_id
                LEFT JOIN dbo.DilCevirileri dc_ui
                    ON dc_ui.dil_id = d.dil_id AND dc_ui.hedef_dil_id = ?
                WHERE cc.cumle_id IN ({eph})
                ORDER BY
                    CASE
                        WHEN cc.hedef_dil_id = ? THEN 0
                        WHEN cc.hedef_dil_id = ? THEN 1
                        WHEN cc.hedef_dil_id = 1 THEN 2
                        ELSE 3
                    END,
                    cc.hedef_dil_id ASC
                """,
                [ui_dil_id, *example_ids, eff_target_dil_id, ui_dil_id],
            )
            for tr_row in ex_trans:
                ex_trans_by_id.setdefault(tr_row["cumle_id"], []).append(tr_row)

        examples_by_sense: dict[int, list[dict[str, Any]]] = {}
        for ex in examples:
            trs = ex_trans_by_id.get(ex["cumle_id"], [])
            ex["ceviriler"] = trs
            if int(word["dil_id"]) == int(eff_target_dil_id):
                ex["secili_ceviri"] = None
            else:
                matched_tr = next(
                    (t["ceviri_metni"] for t in trs if int(t["hedef_dil_id"]) == int(eff_target_dil_id)),
                    None,
                )
                ex["secili_ceviri"] = matched_tr
            examples_by_sense.setdefault(ex["anlam_id"], []).append(ex)

        # Gorseller + GorselCevirileri
        images = query_all(
            f"""
            SELECT
                g.gorsel_id,
                g.anlam_id,
                g.gorsel_url,
                COALESCE(gc_ui.alt_metin, gc_tr.alt_metin, gc_en.alt_metin, k.kelime_metni) AS alt_metin
            FROM dbo.Gorseller g
            INNER JOIN dbo.Anlamlar a ON a.anlam_id = g.anlam_id
            INNER JOIN dbo.Kelimeler k ON k.kelime_id = a.kelime_id
            LEFT JOIN dbo.GorselCevirileri gc_ui
                ON gc_ui.gorsel_id = g.gorsel_id AND gc_ui.dil_id = ?
            LEFT JOIN dbo.GorselCevirileri gc_tr
                ON gc_tr.gorsel_id = g.gorsel_id AND gc_tr.dil_id = 1
            LEFT JOIN dbo.GorselCevirileri gc_en
                ON gc_en.gorsel_id = g.gorsel_id AND gc_en.dil_id = 2
            WHERE g.anlam_id IN ({ph})
            ORDER BY g.gorsel_id ASC
            """,
            [ui_dil_id, *sense_ids],
        )
        images_by_sense: dict[int, list[dict[str, Any]]] = {}
        for img in images:
            images_by_sense.setdefault(img["anlam_id"], []).append(img)

        for idx, s in enumerate(senses, start=1):
            sid = s["anlam_id"]
            s["sira"] = idx
            s_defs = defs_by_sense.get(sid, [])
            s["tanimlar"] = s_defs
            s["ana_tanim"] = s_defs[0] if s_defs else None
            s["ek_tanimlar"] = s_defs[1:] if len(s_defs) > 1 else []
            s["kategoriler"] = cats_by_sense.get(sid, [])
            s["iliskiler"] = rels_by_sense.get(
                sid, {"CEVIRI": [], "ES_ANLAM": [], "ZIT_ANLAM": []}
            )
            s["ornek_cumleler"] = examples_by_sense.get(sid, [])
            s["gorseller"] = images_by_sense.get(sid, [])

    word["anlamlar"] = senses
    word["tum_es_anlamlar"] = all_synonyms
    word["tum_zit_anlamlar"] = all_antonyms

    # User-specific state (Favoriler, DefterIcerikleri, FlashcardIlerlemesi)
    word["is_favorite"] = False
    word["user_notebook_ids"] = []
    word["flashcard"] = None
    if user_id is not None:
        fav = query_scalar(
            "SELECT 1 FROM dbo.Favoriler WHERE kullanici_id = ? AND kelime_id = ?",
            (user_id, kelime_id),
        )
        word["is_favorite"] = bool(fav)

        nb_rows = query_all(
            """
            SELECT di.defter_id
            FROM dbo.DefterIcerikleri di
            INNER JOIN dbo.KelimeDefterleri kd ON kd.defter_id = di.defter_id
            WHERE kd.kullanici_id = ? AND di.kelime_id = ?
            """,
            (user_id, kelime_id),
        )
        word["user_notebook_ids"] = [r["defter_id"] for r in nb_rows]

        word["flashcard"] = query_one(
            """
            SELECT dogru_sayisi, yanlis_sayisi, ust_uste_dogru, son_calisma_tarihi, sonraki_tekrar_tarihi
            FROM dbo.FlashcardIlerlemesi
            WHERE kullanici_id = ? AND kelime_id = ?
            """,
            (user_id, kelime_id),
        )

    return word
