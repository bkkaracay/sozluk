"""Comprehensive verification suite for schema.sql, seed.sql, repositories, SRS, RBAC, and routes."""

from __future__ import annotations

import re
import sqlite3
import unittest
from collections import deque
from pathlib import Path

from app import create_app
from scripts.init_db import split_tsql_batches

ROOT_DIR = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT_DIR / "db" / "schema.sql"
SEED_PATH = ROOT_DIR / "db" / "seed.sql"

EXPECTED_25_TABLES = {
    # Module 1 (7)
    "Diller",
    "DilCevirileri",
    "SozcukTurleri",
    "SozcukTuruCevirileri",
    "Kelimeler",
    "KelimeKokenCevirileri",
    "YazimBicimleri",
    # Module 2 (6)
    "Anlamlar",
    "AnlamCevirileri",
    "Kategoriler",
    "KategoriCevirileri",
    "AnlamKategorileri",
    "AnlamIliskileri",
    # Module 3 (4)
    "Gorseller",
    "GorselCevirileri",
    "OrnekCumleler",
    "CumleCevirileri",
    # Module 4 (8)
    "Kullanicilar",
    "KelimeOnerileri",
    "Favoriler",
    "KelimeDefterleri",
    "DefterIcerikleri",
    "FlashcardIlerlemesi",
    "GununKelimesi",
    "GununKelimesiCevirileri",
}


class TSqlCompatibilityCursor:
    """Translates pyodbc T-SQL surface tokens onto an in-memory SQLite engine
    so every repository SQL statement and Flask route can be verified offline."""

    def __init__(self, raw_cursor: sqlite3.Cursor) -> None:
        self._cur = raw_cursor

    @property
    def description(self):
        return self._cur.description

    @property
    def rowcount(self) -> int:
        return self._cur.rowcount

    @staticmethod
    def translate_tsql(sql: str) -> str:
        s = sql
        s = re.sub(r"\bdbo\.", "", s)
        s = re.sub(r"\bN'", "'", s)
        s = re.sub(r"CAST\(SYSUTCDATETIME\(\)\s+AS\s+DATE\)", "DATE('now')", s, flags=re.IGNORECASE)
        s = re.sub(r"SYSUTCDATETIME\(\)", "CURRENT_TIMESTAMP", s, flags=re.IGNORECASE)

        # OUTPUT INSERTED.<col> VALUES (...) -> VALUES (...) RETURNING <col>
        m = re.search(r"\bOUTPUT\s+INSERTED\.([A-Za-z0-9_]+)\s+(VALUES\s*\([^;]+\))", s, flags=re.IGNORECASE | re.DOTALL)
        if m:
            col_name = m.group(1)
            values_clause = m.group(2)
            s = s[: m.start()] + f"{values_clause} RETURNING {col_name}" + s[m.end() :]

        # SELECT TOP (N) <expr> -> SELECT <expr> LIMIT N (respecting nested parentheses)
        while True:
            top_m = re.search(r"\bSELECT\s+TOP\s*\(\s*(\d+)\s*\)\s+", s, flags=re.IGNORECASE)
            if not top_m:
                break
            limit_n = top_m.group(1)
            start_idx = top_m.start()
            after_top = top_m.end()
            depth = 0
            end_idx = len(s)
            for pos in range(after_top, len(s)):
                ch = s[pos]
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    if depth == 0:
                        end_idx = pos
                        break
                    depth -= 1
                elif ch == ";" and depth == 0:
                    end_idx = pos
                    break
            inner_query = s[after_top:end_idx].rstrip()
            s = s[:start_idx] + f"SELECT {inner_query} LIMIT {limit_n}" + s[end_idx:]

        # OFFSET 0 ROWS FETCH NEXT ? ROWS ONLY -> LIMIT ?
        s = re.sub(
            r"OFFSET\s+0\s+ROWS\s+FETCH\s+NEXT\s+(\?|\d+)\s+ROWS\s+ONLY",
            r"LIMIT \1",
            s,
            flags=re.IGNORECASE,
        )
        return s

    def execute(self, sql: str, params=()):
        translated = self.translate_tsql(sql)
        normalized_params = tuple(
            p.strftime("%Y-%m-%d %H:%M:%S") if hasattr(p, "strftime") else p
            for p in params
        )
        return self._cur.execute(translated, normalized_params)

    def fetchall(self):
        return self._cur.fetchall()

    def fetchone(self):
        return self._cur.fetchone()

    def close(self):
        self._cur.close()


class TSqlCompatibilityConnection:
    """Wraps a shared SQLite connection with pyodbc-compatible cursor/commit/rollback methods."""

    def __init__(self, raw_conn: sqlite3.Connection) -> None:
        self._conn = raw_conn

    def cursor(self) -> TSqlCompatibilityCursor:
        return TSqlCompatibilityCursor(self._conn.cursor())

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()

    def close(self) -> None:
        # Keep in-memory shared DB alive across requests during a test case
        pass


def build_in_memory_db_from_tsql_scripts() -> sqlite3.Connection:
    """Convert db/schema.sql + db/seed.sql DDL/DML into an in-memory DB with foreign_keys=ON."""
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA foreign_keys = ON;")

    schema_text = SCHEMA_PATH.read_text(encoding="utf-8")
    for batch in split_tsql_batches(schema_text):
        if not re.search(r"CREATE\s+TABLE", batch, flags=re.IGNORECASE):
            continue
        ddl = batch
        ddl = re.sub(r"\bdbo\.", "", ddl)
        ddl = re.sub(r"\bN'", "'", ddl)
        ddl = re.sub(
            r"(\w+)\s+INT\s+IDENTITY\s*\(\s*1\s*,\s*1\s*\)\s+NOT\s+NULL",
            r"\1 INTEGER PRIMARY KEY AUTOINCREMENT",
            ddl,
            flags=re.IGNORECASE,
        )
        # Remove separate CONSTRAINT PK_... PRIMARY KEY (single_col) when AUTOINCREMENT already declared it
        if "AUTOINCREMENT" in ddl:
            ddl = re.sub(
                r",\s*CONSTRAINT\s+PK_\w+\s+PRIMARY\s+KEY\s*\(\s*\w+\s*\)",
                "",
                ddl,
                flags=re.IGNORECASE,
            )
        ddl = re.sub(r"NVARCHAR\s*\(\s*MAX\s*\)", "TEXT", ddl, flags=re.IGNORECASE)
        ddl = re.sub(r"NVARCHAR\s*\(\s*\d+\s*\)", "TEXT", ddl, flags=re.IGNORECASE)
        ddl = re.sub(r"\bDATETIME2\b", "TEXT", ddl, flags=re.IGNORECASE)
        ddl = re.sub(r"SYSUTCDATETIME\(\)", "CURRENT_TIMESTAMP", ddl, flags=re.IGNORECASE)
        conn.executescript(ddl)

    # Execute seed.sql INSERT statements
    seed_text = SEED_PATH.read_text(encoding="utf-8")
    seed_clean = re.sub(r"SET\s+NOCOUNT\s+ON;", "", seed_text, flags=re.IGNORECASE)
    seed_clean = re.sub(r"SET\s+XACT_ABORT\s+ON;", "", seed_clean, flags=re.IGNORECASE)
    seed_clean = re.sub(r"^\s*GO\s*$", "", seed_clean, flags=re.IGNORECASE | re.MULTILINE)
    seed_clean = re.sub(r"SET\s+IDENTITY_INSERT\s+dbo\.\w+\s+(?:ON|OFF);", "", seed_clean, flags=re.IGNORECASE)
    seed_clean = re.sub(r"BEGIN\s+TRANSACTION;", "", seed_clean, flags=re.IGNORECASE)
    seed_clean = re.sub(r"COMMIT\s+TRANSACTION;", "", seed_clean, flags=re.IGNORECASE)
    # Unwrap T-SQL IF ... BEGIN ... END blocks in seed.sql
    seed_clean = re.sub(r"IF\s+CAST\(SYSUTCDATETIME\(\)[^\n]+\nBEGIN", "", seed_clean, flags=re.IGNORECASE)
    seed_clean = re.sub(r"IF\s+EXISTS\s*\([^\n]+\nBEGIN", "", seed_clean, flags=re.IGNORECASE)
    seed_clean = re.sub(r"^\s*END\s*$", "", seed_clean, flags=re.MULTILINE)
    seed_clean = re.sub(r"\bdbo\.", "", seed_clean)
    seed_clean = re.sub(r"\bN'", "'", seed_clean)
    seed_clean = re.sub(r"CAST\(SYSUTCDATETIME\(\)\s+AS\s+DATE\)", "DATE('now')", seed_clean, flags=re.IGNORECASE)
    conn.executescript(seed_clean)
    conn.commit()
    return conn


class TestMssqlSchemaAndCascadeGraph(unittest.TestCase):
    """Static verification of db/schema.sql and db/seed.sql for MSSQL compliance."""

    def test_exact_25_tables_and_unicode_types(self):
        schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
        found_tables = set(
            re.findall(r"CREATE\s+TABLE\s+dbo\.([A-Za-z0-9_]+)", schema_sql, flags=re.IGNORECASE)
        )
        self.assertEqual(found_tables, EXPECTED_25_TABLES)
        self.assertEqual(len(found_tables), 25)

        # Ensure no non-Unicode VARCHAR or legacy TEXT/TIMESTAMP types exist
        code_only = re.sub(r"/\*.*?\*/", "", schema_sql, flags=re.DOTALL)
        code_only = re.sub(r"--.*$", "", code_only, flags=re.MULTILINE)
        self.assertIsNone(re.search(r"\bVARCHAR\b", code_only, flags=re.IGNORECASE))
        self.assertIsNone(re.search(r"\bTEXT\b", code_only, flags=re.IGNORECASE))
        self.assertIsNone(re.search(r"\bTIMESTAMP\b", code_only, flags=re.IGNORECASE))
        self.assertIn("SYSUTCDATETIME()", code_only)

        # Verify Section 5 AnlamIliskileri improvements
        self.assertIn("UNIQUE (kaynak_anlam_id, hedef_anlam_id, iliski_turu)", code_only)
        self.assertIn("CHECK (kaynak_anlam_id <> hedef_anlam_id)", code_only)

    def test_no_mssql_error_1785_multiple_cascade_paths(self):
        """Mathematically verify SQL Server Error 1785 never triggers on db/schema.sql.

        In SQL Server, Error 1785 occurs if for any ancestor table P and descendant
        table C, there are >= 2 distinct FK paths from P to C where at least one
        path cascades on DELETE/UPDATE (including 1 CASCADE + 1 NO ACTION from the
        same ancestor when P directly cascades or reaches C through multiple paths).
        """
        schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
        edges: list[tuple[str, str, str]] = []  # (parent, child, on_delete_action)

        for block in re.findall(
            r"CREATE\s+TABLE\s+dbo\.([A-Za-z0-9_]+)\s*\((.*?)\);",
            schema_sql,
            flags=re.IGNORECASE | re.DOTALL,
        ):
            child_table, body = block
            for fk in re.finditer(
                r"FOREIGN\s+KEY\s*\([^)]+\)\s*REFERENCES\s+dbo\.([A-Za-z0-9_]+)\s*\([^)]+\)\s*ON\s+DELETE\s+(CASCADE|NO\s+ACTION)",
                body,
                flags=re.IGNORECASE,
            ):
                parent_table = fk.group(1)
                action = re.sub(r"\s+", "_", fk.group(2).upper())
                edges.append((parent_table, child_table, action))

        # For every root table R where a DELETE starts, trace all paths triggered by R:
        # First-hop outgoing edges from R include BOTH CASCADE and NO_ACTION checks,
        # while subsequent hops ONLY propagate out of tables reached via CASCADE!
        children_of: dict[str, list[tuple[str, str]]] = {t: [] for t in EXPECTED_25_TABLES}
        for parent, child, action in edges:
            children_of[parent].append((child, action))

        for root in EXPECTED_25_TABLES:
            # Count how many cascade-reaching paths and total active FK checks hit each table
            cascade_hits: dict[str, int] = {t: 0 for t in EXPECTED_25_TABLES}
            no_action_hits: dict[str, int] = {t: 0 for t in EXPECTED_25_TABLES}

            # Queue holds tables from which rows are actually being deleted
            q = deque([root])
            while q:
                deleting_table = q.popleft()
                for child, action in children_of[deleting_table]:
                    if action == "CASCADE":
                        cascade_hits[child] += 1
                        q.append(child)
                    else:
                        no_action_hits[child] += 1

            for target in EXPECTED_25_TABLES:
                if cascade_hits[target] > 0:
                    total_hits = cascade_hits[target] + no_action_hits[target]
                    self.assertEqual(
                        total_hits,
                        1,
                        f"MSSQL Error 1785 multiple cascade path detected: {root} -> {target} "
                        f"(cascade={cascade_hits[target]}, no_action={no_action_hits[target]})",
                    )

    def test_seed_populates_all_25_tables(self):
        seed_sql = SEED_PATH.read_text(encoding="utf-8")
        seeded_tables = set(
            re.findall(r"INSERT\s+INTO\s+dbo\.([A-Za-z0-9_]+)", seed_sql, flags=re.IGNORECASE)
        )
        self.assertEqual(seeded_tables, EXPECTED_25_TABLES)


class TestFullStackApplication(unittest.TestCase):
    """End-to-end integration tests across all routes, templates, auth, SRS, and CRUD."""

    def setUp(self):
        self.raw_conn = build_in_memory_db_from_tsql_scripts()
        self.compat_conn = TSqlCompatibilityConnection(self.raw_conn)
        self.app = create_app(
            config_override={"TESTING": True, "SECRET_KEY": "test-secret"},
            db_connection_factory=lambda: self.compat_conn,
        )
        self.client = self.app.test_client()

    def tearDown(self):
        self.raw_conn.close()

    def _extract_csrf(self, html_bytes: bytes) -> str:
        html = html_bytes.decode("utf-8")
        m = re.search(r'<meta name="csrf-token" content="([^"]+)">', html)
        self.assertIsNotNone(m, "CSRF meta tag missing from rendered HTML")
        return m.group(1)

    def _login(self, identifier: str, password: str):
        res_get = self.client.get("/giris")
        csrf = self._extract_csrf(res_get.data)
        return self.client.post(
            "/giris",
            data={"csrf_token": csrf, "identifier": identifier, "password": password},
            follow_redirects=True,
        )

    def test_public_discovery_smart_search_word_detail_and_multilingual_switch(self):
        # 1. Home page renders Word of the Day, Categories, Featured Words
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        body = res.data.decode("utf-8")
        self.assertIn("Günün Kelimesi", body)
        self.assertIn("bank", body)
        self.assertIn("Finans", body)

        # 2. Smart Search: searching British spelling "colour" finds American "color" (kelime_id=102)
        res_search = self.client.get("/ara?q=colour")
        self.assertEqual(res_search.status_code, 200)
        s_body = res_search.data.decode("utf-8")
        self.assertIn("color", s_body)
        self.assertIn("colour", s_body)

        # 3. Autocomplete JSON API returns matched alternative spelling
        res_ac = self.client.get("/api/search/autocomplete?q=colour")
        self.assertEqual(res_ac.status_code, 200)
        ac_json = res_ac.get_json()
        self.assertTrue(ac_json["ok"])
        self.assertEqual(ac_json["items"][0]["kelime_metni"], "color")
        self.assertEqual(ac_json["items"][0]["eslesen_yazim"], "colour")

        # 4. Word Detail view for polysemous "bank" (101) shows both Finance & Geography senses
        res_bank = self.client.get("/kelime/101")
        self.assertEqual(res_bank.status_code, 200)
        b_body = res_bank.data.decode("utf-8")
        self.assertIn("/bæŋk/", b_body)
        self.assertIn("banca", b_body)
        self.assertIn("banka (tr)", b_body)
        self.assertIn("kıyı (tr)", b_body)
        self.assertIn("shore (en)", b_body)
        self.assertIn("She went to the bank to deposit her paycheck.", b_body)

        # 5. Switch UI language to English (en) and verify dynamic DB translations update
        res_lang = self.client.get("/dil/en?next=/kelime/101", follow_redirects=True)
        self.assertEqual(res_lang.status_code, 200)
        en_body = res_lang.data.decode("utf-8")
        self.assertIn("Multilingual Dictionary", en_body)
        self.assertIn("Derived from Old Italian", en_body)
        self.assertIn("Finance", en_body)
        self.assertIn("Geography", en_body)

        # 6. Switch UI language to German (de)
        res_de = self.client.get("/dil/de?next=/", follow_redirects=True)
        self.assertEqual(res_de.status_code, 200)
        de_body = res_de.data.decode("utf-8")
        self.assertIn("Mehrsprachiges Wörterbuch", de_body)
        self.assertIn("Finanzen", de_body)

    def test_member_auth_workspace_notebooks_flashcards_srs_and_suggestions(self):
        # Login as seeded member ahmet_yilmaz
        res_login = self._login("ahmet_yilmaz", "Sifre123!")
        self.assertEqual(res_login.status_code, 200)
        self.assertIn("ahmet_yilmaz", res_login.data.decode("utf-8"))

        # Member cannot access /editor (403 Forbidden)
        res_forbidden = self.client.get("/editor")
        self.assertEqual(res_forbidden.status_code, 403)

        # Workspace loads Favorites, Notebooks, Flashcards, Suggestions
        res_ws = self.client.get("/calisma-alanim")
        self.assertEqual(res_ws.status_code, 200)
        csrf = self._extract_csrf(res_ws.data)

        # Toggle Favorite via JSON API
        res_fav = self.client.post(
            "/api/favorites/toggle",
            json={"kelime_id": 108},
            headers={"X-CSRF-Token": csrf},
        )
        self.assertEqual(res_fav.status_code, 200)
        self.assertTrue(res_fav.get_json()["is_favorite"])

        # Create Notebook & add word
        res_nb = self.client.post(
            "/calisma-alanim/defter/olustur",
            data={"csrf_token": csrf, "defter_adi": "Almanca Temel", "aciklama": "A1 kelimeleri", "kelime_id": 115},
            follow_redirects=True,
        )
        self.assertEqual(res_nb.status_code, 200)
        self.assertIn("Ufer", res_nb.data.decode("utf-8"))

        # Flashcard Study Deck & Spaced Repetition Review API
        res_fc_page = self.client.get("/calisma-kartlari?mode=all")
        self.assertEqual(res_fc_page.status_code, 200)

        # Word 102 ('color') starts at ust_uste_dogru=0 in seed.sql:
        # 1st correct -> streak=1 (+1 day), 2nd correct -> streak=2 (+3 days), 3rd correct -> streak=3 (+7 days)
        for expected_streak, expected_days in [(1, 1), (2, 3), (3, 7)]:
            r_ok = self.client.post(
                "/api/flashcards/review",
                json={"kelime_id": 102, "is_correct": True},
                headers={"X-CSRF-Token": csrf},
            ).get_json()
            self.assertTrue(r_ok["ok"])
            self.assertEqual(r_ok["review"]["ust_uste_dogru"], expected_streak)
            self.assertEqual(r_ok["review"]["interval_days"], expected_days)

        # Wrong answer resets ust_uste_dogru to 0 and interval to +1 day
        r_wrong = self.client.post(
            "/api/flashcards/review",
            json={"kelime_id": 102, "is_correct": False},
            headers={"X-CSRF-Token": csrf},
        ).get_json()
        self.assertEqual(r_wrong["review"]["ust_uste_dogru"], 0)
        self.assertEqual(r_wrong["review"]["interval_days"], 1)

        # Submit a new Word Suggestion
        res_sug = self.client.post(
            "/calisma-alanim/oneri-gonder",
            data={
                "csrf_token": csrf,
                "dil_id": 2,
                "onerilen_kelime": "resilience",
                "onerilen_anlam": "Zorluklar karşısında esneklik ve dayanıklılık",
            },
            follow_redirects=True,
        )
        self.assertEqual(res_sug.status_code, 200)
        self.assertIn("resilience", res_sug.data.decode("utf-8"))

    def test_editor_moderation_crud_and_cascade_safe_deletes(self):
        # Login as seeded editor_mehmet
        res_login = self._login("editor_mehmet", "Editor123!")
        self.assertEqual(res_login.status_code, 200)

        res_ed = self.client.get("/editor")
        self.assertEqual(res_ed.status_code, 200)
        csrf = self._extract_csrf(res_ed.data)
        self.assertIn("latency", res_ed.data.decode("utf-8"))

        # Approve & Publish pending suggestion #2 ('latency') directly into dictionary
        res_pub = self.client.post(
            "/editor/oneri/2/yayinla",
            data={
                "csrf_token": csrf,
                "dil_id": 2,
                "kelime_metni": "latency",
                "okunus_ipa": "/ˈleɪ.tən.si/",
                "tur_id": 1,
                "kullanim_sikligi_kodu": "YAYGIN",
                "tanim_dil_id": 1,
                "tanim_metni": "Veri iletimindeki gecikme süresi.",
                "kategori_ids": ["4"],
            },
            follow_redirects=True,
        )
        self.assertEqual(res_pub.status_code, 200)
        self.assertIn("latency", res_pub.data.decode("utf-8"))

        # Verify published word appears in public search
        res_find = self.client.get("/ara?q=latency")
        self.assertIn("latency", res_find.data.decode("utf-8"))

        # Verify Word Studio, Taxonomy, and Word of the Day pages render cleanly
        self.assertEqual(self.client.get("/editor/kelimeler").status_code, 200)
        self.assertEqual(self.client.get("/editor/kelime/101").status_code, 200)
        self.assertEqual(self.client.get("/editor/taksonomi").status_code, 200)
        self.assertEqual(self.client.get("/editor/gunun-kelimesi").status_code, 200)

        # Verify cascade-safe deletion of a word that has AnlamIliskileri links (e.g., kelime_id=109 'rapid')
        res_del = self.client.post(
            "/editor/kelime/109/sil",
            data={"csrf_token": csrf},
            follow_redirects=True,
        )
        self.assertEqual(res_del.status_code, 200)
        self.assertEqual(self.client.get("/kelime/109").status_code, 404)

        # Verify Word Studio CRUD across spellings, etymology, senses, relations, sentences, images
        self.assertEqual(
            self.client.post(
                "/editor/kelime/101/yazim-ekle",
                data={"csrf_token": csrf, "alternatif_yazim": "banque", "yazim_bolge_kodu": "Hist"},
                follow_redirects=True,
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.post(
                "/editor/kelime/101/koken-kaydet",
                data={"csrf_token": csrf, "dil_id": 1, "koken_bilgisi": "Güncellenmiş köken bilgisi."},
                follow_redirects=True,
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.post(
                "/editor/kelime/101/anlam/1001/cumle-ekle",
                data={
                    "csrf_token": csrf,
                    "cumle_metni": "The central bank lowered interest rates.",
                    "hedef_dil_id": 1,
                    "ceviri_metni": "Merkez bankası faiz oranlarını düşürdü.",
                },
                follow_redirects=True,
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.post(
                "/editor/kelime/101/anlam/1001/gorsel-ekle",
                data={
                    "csrf_token": csrf,
                    "gorsel_url": "/static/img/senses/bank_building.svg",
                    "dil_id": 1,
                    "alt_metin": "Merkez bankası görseli",
                },
                follow_redirects=True,
            ).status_code,
            200,
        )

        # Verify adding & deleting a dynamic new language ('fr') without schema change
        res_lang_add = self.client.post(
            "/editor/taksonomi/dil-ekle",
            data={"csrf_token": csrf, "dil_kodu": "fr", "hedef_dil_id": 1, "dil_adi": "Fransızca"},
            follow_redirects=True,
        )
        self.assertEqual(res_lang_add.status_code, 200)
        self.assertIn("Fransızca", res_lang_add.data.decode("utf-8"))

        # Verify Word of the Day creation
        res_wotd = self.client.post(
            "/editor/gunun-kelimesi/ekle",
            data={
                "csrf_token": csrf,
                "tarih": "2026-12-31",
                "kelime_id": 108,
                "dil_id": 1,
                "editor_notu": "Yılın son gününün kelimesi: fast.",
            },
            follow_redirects=True,
        )
        self.assertEqual(res_wotd.status_code, 200)
        self.assertIn("Yılın son gününün kelimesi", res_wotd.data.decode("utf-8"))

    def test_registration_profile_and_categories(self):
        # Category pages
        self.assertEqual(self.client.get("/kategoriler").status_code, 200)
        res_fin = self.client.get("/kategori/FINANS")
        self.assertEqual(res_fin.status_code, 200)
        self.assertIn("bank", res_fin.data.decode("utf-8"))

        # New user registration (no preferred language field)
        res_reg_page = self.client.get("/kayit")
        reg_html = res_reg_page.data.decode("utf-8")
        self.assertNotIn("tercih_edilen_dil_id", reg_html)
        self.assertNotIn('class="adw-card"', reg_html)
        csrf = self._extract_csrf(res_reg_page.data)
        res_reg = self.client.post(
            "/kayit",
            data={
                "csrf_token": csrf,
                "kullanici_adi": "yeni_ogrenci",
                "eposta": "yeni@ogrenci.edu.tr",
                "sifre": "YeniSifre123!",
                "sifre_tekrar": "YeniSifre123!",
            },
            follow_redirects=True,
        )
        self.assertEqual(res_reg.status_code, 200)
        self.assertIn("yeni_ogrenci", res_reg.data.decode("utf-8"))

        # Profile update (AdwEntryRow without summary list or save buttons)
        res_prof = self.client.get("/profil")
        self.assertEqual(res_prof.status_code, 200)
        prof_html = res_prof.data.decode("utf-8")
        self.assertIn("adw-entry-row", prof_html)
        self.assertIn("adw-entry-apply-btn", prof_html)
        self.assertNotIn("Değişiklikleri Kaydet", prof_html)
        self.assertNotIn("Şifreyi Güncelle", prof_html)
        self.assertNotIn("Favorilerim", prof_html)
        res_prof_upd = self.client.post(
            "/profil",
            data={
                "csrf_token": csrf,
                "form_action": "profile",
                "kullanici_adi": "yeni_ogrenci_2",
                "eposta": "yeni@ogrenci.edu.tr",
            },
            follow_redirects=True,
        )
        self.assertEqual(res_prof_upd.status_code, 200)
        self.assertIn("yeni_ogrenci_2", res_prof_upd.data.decode("utf-8"))

    def test_gnome_hig_refinements_and_a_to_b_language_search(self):
        # 1. Home page: no stats-strip, no date at end of WOTD subtitle, no İncele on WOTD, no search badges, no autocomplete, no Çalışma Alanım when logged out
        home_html = self.client.get("/").data.decode("utf-8")
        self.assertNotIn("stats-strip", home_html)
        self.assertNotRegex(home_html, r"Editör seçkisiyle her gün öne çıkan çok dilli kelimeler\s*\(\d{4}-\d{2}-\d{2}\)")
        self.assertIn("adw-boxed-list", home_html)
        self.assertNotIn("data-autocomplete-box", home_html)
        self.assertNotIn("colour (UK", home_html)
        self.assertNotIn("Tüm Diller", home_html)
        self.assertNotIn('href="/calisma-alanim"', home_html)

        # 2. /ara: no filter card at top
        search_html = self.client.get("/ara?q=bank&dil_id=2&hedef_dil_id=3").data.decode("utf-8")
        self.assertIn("Ein Kreditinstitut", search_html)
        self.assertIn("Ufer", search_html)
        self.assertIn("adw-boxed-list", search_html)
        self.assertNotIn('name="tur_id"', search_html)

        # 3. /kelime/101: no "(2 Anlam Bulundu)", no "İsim (Noun)", no sense-def-secondary
        word_html = self.client.get("/kelime/101?hedef_dil_id=1").data.decode("utf-8")
        self.assertNotIn("Anlam Bulundu)", word_html)
        self.assertNotIn("İsim (Noun)", word_html)
        self.assertIn("<span>İsim</span>", word_html)
        self.assertNotIn("sense-def-secondary", word_html)
        # Word 101 is English (2), target is Turkish (1) -> Turkish example translation IS shown
        self.assertIn("Maaş çekini yatırmak için bankaya gitti.", word_html)

        # Item 17: When word language == target language (101 is EN, target is EN=2), NO parenthetical example translation
        word_same_lang = self.client.get("/kelime/101?hedef_dil_id=2").data.decode("utf-8")
        self.assertNotIn("Maaş çekini yatırmak için bankaya gitti.", word_same_lang)
        self.assertNotIn("example-trans", word_same_lang)

        # Item 18: When example sentence has NO translation in target language (106 'face' only has TR translation for example 505, not DE=3)
        word_missing_ex_tr = self.client.get("/kelime/106?hedef_dil_id=3").data.decode("utf-8")
        self.assertIn("A warm smile lit up her face", word_missing_ex_tr)
        self.assertNotIn("Eski dostlarını görünce", word_missing_ex_tr)
        self.assertNotIn("example-trans", word_missing_ex_tr)

        # 4. /giris: no adw-card wrapper
        login_html = self.client.get("/giris").data.decode("utf-8")
        self.assertNotIn('class="adw-card"', login_html)
        self.assertIn("adw-entry-row", login_html)

        # 5. /kategori/FINANS: clean section-header, no top category buttons, no language filter inside card
        cat_html = self.client.get("/kategori/FINANS").data.decode("utf-8")
        self.assertIn('<div class="section-header">', cat_html)
        self.assertNotIn("COGRAFYA", cat_html)
        self.assertIn("adw-boxed-list", cat_html)

        # 6. Verify zero emojis and zero card-grid classes across all templates & JS
        emoji_re = re.compile(
            "["
            "\U0001F300-\U0001FAFF"
            "\U00002600-\U000027BF"
            "\U0000FE0F"
            "]"
        )
        for path in (ROOT_DIR / "app").rglob("*"):
            if path.suffix in {".html", ".js", ".py", ".css"}:
                content = path.read_text(encoding="utf-8")
                m = emoji_re.search(content)
                self.assertIsNone(
                    m,
                    f"Emoji character {m.group(0) if m else ''!r} found in {path.relative_to(ROOT_DIR)}",
                )
            if path.suffix == ".html":
                html_text = path.read_text(encoding="utf-8")
                self.assertNotIn('class="grid-2"', html_text, f"grid-2 still used in {path.name}")
                self.assertNotIn('class="grid-3"', html_text, f"grid-3 still used in {path.name}")


if __name__ == "__main__":
    unittest.main()
