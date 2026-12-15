/* ============================================================================
   Çok Dilli ve Etkileşimli Dijital Sözlük Sistemi
   Microsoft SQL Server (T-SQL) Veritabanı Şeması (25 Normalize Tablo)
   ============================================================================
   Not: SSMS / sqlcmd üzerinde doğrudan çalıştırılabilir veya scripts/init_db.py
   ile otomatik olarak hedef veritabanına uygulanabilir.
   ============================================================================ */

SET NOCOUNT ON;
SET XACT_ABORT ON;
GO

/* İdempotent kurulum için mevcut saklı yordamları ve tabloları ters bağımlılık
   sırasıyla temizle */
IF OBJECT_ID(N'dbo.sp_KelimeSil', N'P') IS NOT NULL DROP PROCEDURE dbo.sp_KelimeSil;
IF OBJECT_ID(N'dbo.sp_AnlamSil', N'P') IS NOT NULL DROP PROCEDURE dbo.sp_AnlamSil;
IF OBJECT_ID(N'dbo.sp_DilSil', N'P') IS NOT NULL DROP PROCEDURE dbo.sp_DilSil;
GO

IF OBJECT_ID(N'dbo.GununKelimesiCevirileri', N'U') IS NOT NULL DROP TABLE dbo.GununKelimesiCevirileri;
IF OBJECT_ID(N'dbo.GununKelimesi', N'U') IS NOT NULL DROP TABLE dbo.GununKelimesi;
IF OBJECT_ID(N'dbo.FlashcardIlerlemesi', N'U') IS NOT NULL DROP TABLE dbo.FlashcardIlerlemesi;
IF OBJECT_ID(N'dbo.DefterIcerikleri', N'U') IS NOT NULL DROP TABLE dbo.DefterIcerikleri;
IF OBJECT_ID(N'dbo.KelimeDefterleri', N'U') IS NOT NULL DROP TABLE dbo.KelimeDefterleri;
IF OBJECT_ID(N'dbo.Favoriler', N'U') IS NOT NULL DROP TABLE dbo.Favoriler;
IF OBJECT_ID(N'dbo.KelimeOnerileri', N'U') IS NOT NULL DROP TABLE dbo.KelimeOnerileri;
IF OBJECT_ID(N'dbo.Kullanicilar', N'U') IS NOT NULL DROP TABLE dbo.Kullanicilar;

IF OBJECT_ID(N'dbo.CumleCevirileri', N'U') IS NOT NULL DROP TABLE dbo.CumleCevirileri;
IF OBJECT_ID(N'dbo.OrnekCumleler', N'U') IS NOT NULL DROP TABLE dbo.OrnekCumleler;
IF OBJECT_ID(N'dbo.GorselCevirileri', N'U') IS NOT NULL DROP TABLE dbo.GorselCevirileri;
IF OBJECT_ID(N'dbo.Gorseller', N'U') IS NOT NULL DROP TABLE dbo.Gorseller;

IF OBJECT_ID(N'dbo.AnlamIliskileri', N'U') IS NOT NULL DROP TABLE dbo.AnlamIliskileri;
IF OBJECT_ID(N'dbo.AnlamKategorileri', N'U') IS NOT NULL DROP TABLE dbo.AnlamKategorileri;
IF OBJECT_ID(N'dbo.KategoriCevirileri', N'U') IS NOT NULL DROP TABLE dbo.KategoriCevirileri;
IF OBJECT_ID(N'dbo.Kategoriler', N'U') IS NOT NULL DROP TABLE dbo.Kategoriler;
IF OBJECT_ID(N'dbo.AnlamCevirileri', N'U') IS NOT NULL DROP TABLE dbo.AnlamCevirileri;
IF OBJECT_ID(N'dbo.Anlamlar', N'U') IS NOT NULL DROP TABLE dbo.Anlamlar;

IF OBJECT_ID(N'dbo.YazimBicimleri', N'U') IS NOT NULL DROP TABLE dbo.YazimBicimleri;
IF OBJECT_ID(N'dbo.KelimeKokenCevirileri', N'U') IS NOT NULL DROP TABLE dbo.KelimeKokenCevirileri;
IF OBJECT_ID(N'dbo.Kelimeler', N'U') IS NOT NULL DROP TABLE dbo.Kelimeler;
IF OBJECT_ID(N'dbo.SozcukTuruCevirileri', N'U') IS NOT NULL DROP TABLE dbo.SozcukTuruCevirileri;
IF OBJECT_ID(N'dbo.SozcukTurleri', N'U') IS NOT NULL DROP TABLE dbo.SozcukTurleri;
IF OBJECT_ID(N'dbo.DilCevirileri', N'U') IS NOT NULL DROP TABLE dbo.DilCevirileri;
IF OBJECT_ID(N'dbo.Diller', N'U') IS NOT NULL DROP TABLE dbo.Diller;
GO

/* ============================================================================
   MODÜL 1: DİL VE SÖZLÜK ÇEKİRDEK MODÜLÜ (7 TABLO)
   ============================================================================ */

-- 1. Diller
CREATE TABLE dbo.Diller (
    dil_id INT IDENTITY(1,1) NOT NULL,
    dil_kodu NVARCHAR(10) NOT NULL,
    CONSTRAINT PK_Diller PRIMARY KEY (dil_id),
    CONSTRAINT UQ_Diller_DilKodu UNIQUE (dil_kodu)
);
GO

-- 2. DilCevirileri
-- MSSQL Error 1785 Çözümü: Aynı ebeveyn tabloya (Diller) iki FK bağlandığı için
-- ON DELETE NO ACTION kullanılır; dil silme işlemi sp_DilSil / uygulama katmanında yönetilir.
CREATE TABLE dbo.DilCevirileri (
    dil_id INT NOT NULL,
    hedef_dil_id INT NOT NULL,
    dil_adi NVARCHAR(50) NOT NULL,
    CONSTRAINT PK_DilCevirileri PRIMARY KEY (dil_id, hedef_dil_id),
    CONSTRAINT FK_DilCevirileri_Dil FOREIGN KEY (dil_id)
        REFERENCES dbo.Diller(dil_id) ON DELETE NO ACTION,
    CONSTRAINT FK_DilCevirileri_HedefDil FOREIGN KEY (hedef_dil_id)
        REFERENCES dbo.Diller(dil_id) ON DELETE NO ACTION
);
GO

-- 3. SozcukTurleri
CREATE TABLE dbo.SozcukTurleri (
    tur_id INT IDENTITY(1,1) NOT NULL,
    tur_kodu NVARCHAR(20) NOT NULL,
    CONSTRAINT PK_SozcukTurleri PRIMARY KEY (tur_id),
    CONSTRAINT UQ_SozcukTurleri_TurKodu UNIQUE (tur_kodu)
);
GO

-- 4. SozcukTuruCevirileri
CREATE TABLE dbo.SozcukTuruCevirileri (
    tur_id INT NOT NULL,
    dil_id INT NOT NULL,
    tur_adi NVARCHAR(50) NOT NULL,
    CONSTRAINT PK_SozcukTuruCevirileri PRIMARY KEY (tur_id, dil_id),
    CONSTRAINT FK_SozcukTuruCevirileri_Tur FOREIGN KEY (tur_id)
        REFERENCES dbo.SozcukTurleri(tur_id) ON DELETE CASCADE,
    CONSTRAINT FK_SozcukTuruCevirileri_Dil FOREIGN KEY (dil_id)
        REFERENCES dbo.Diller(dil_id) ON DELETE NO ACTION
);
GO

-- 5. Kelimeler
CREATE TABLE dbo.Kelimeler (
    kelime_id INT IDENTITY(1,1) NOT NULL,
    dil_id INT NOT NULL,
    kelime_metni NVARCHAR(100) NOT NULL,
    okunus_ipa NVARCHAR(100) NULL,
    olusturma_tarihi DATETIME2 NOT NULL
        CONSTRAINT DF_Kelimeler_OlusturmaTarihi DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_Kelimeler PRIMARY KEY (kelime_id),
    CONSTRAINT FK_Kelimeler_Dil FOREIGN KEY (dil_id)
        REFERENCES dbo.Diller(dil_id) ON DELETE NO ACTION
);
GO

-- 6. KelimeKokenCevirileri
-- MSSQL Error 1785 Çözümü: Diller -> Kelimeler -> KelimeKokenCevirileri elmas yolunu
-- önlemek için dil_id üzerinde ON DELETE NO ACTION kullanılır.
CREATE TABLE dbo.KelimeKokenCevirileri (
    kelime_id INT NOT NULL,
    dil_id INT NOT NULL,
    koken_bilgisi NVARCHAR(MAX) NOT NULL,
    CONSTRAINT PK_KelimeKokenCevirileri PRIMARY KEY (kelime_id, dil_id),
    CONSTRAINT FK_KelimeKokenCevirileri_Kelime FOREIGN KEY (kelime_id)
        REFERENCES dbo.Kelimeler(kelime_id) ON DELETE CASCADE,
    CONSTRAINT FK_KelimeKokenCevirileri_Dil FOREIGN KEY (dil_id)
        REFERENCES dbo.Diller(dil_id) ON DELETE NO ACTION
);
GO

-- 7. YazimBicimleri
CREATE TABLE dbo.YazimBicimleri (
    yazim_id INT IDENTITY(1,1) NOT NULL,
    kelime_id INT NOT NULL,
    alternatif_yazim NVARCHAR(100) NOT NULL,
    yazim_bolge_kodu NVARCHAR(20) NULL,
    CONSTRAINT PK_YazimBicimleri PRIMARY KEY (yazim_id),
    CONSTRAINT FK_YazimBicimleri_Kelime FOREIGN KEY (kelime_id)
        REFERENCES dbo.Kelimeler(kelime_id) ON DELETE CASCADE
);
GO

/* ============================================================================
   MODÜL 2: ANLAM, KATEGORİ VE ANLAMSAL İLİŞKİ MODÜLÜ (6 TABLO)
   ============================================================================ */

-- 8. Anlamlar
CREATE TABLE dbo.Anlamlar (
    anlam_id INT IDENTITY(1,1) NOT NULL,
    kelime_id INT NOT NULL,
    tur_id INT NOT NULL,
    kullanim_sikligi_kodu NVARCHAR(20) NULL,
    CONSTRAINT PK_Anlamlar PRIMARY KEY (anlam_id),
    CONSTRAINT FK_Anlamlar_Kelime FOREIGN KEY (kelime_id)
        REFERENCES dbo.Kelimeler(kelime_id) ON DELETE CASCADE,
    CONSTRAINT FK_Anlamlar_SozcukTuru FOREIGN KEY (tur_id)
        REFERENCES dbo.SozcukTurleri(tur_id) ON DELETE NO ACTION
);
GO

-- 9. AnlamCevirileri
CREATE TABLE dbo.AnlamCevirileri (
    anlam_id INT NOT NULL,
    dil_id INT NOT NULL,
    tanim_metni NVARCHAR(MAX) NOT NULL,
    yaygin_kullanim NVARCHAR(MAX) NULL,
    CONSTRAINT PK_AnlamCevirileri PRIMARY KEY (anlam_id, dil_id),
    CONSTRAINT FK_AnlamCevirileri_Anlam FOREIGN KEY (anlam_id)
        REFERENCES dbo.Anlamlar(anlam_id) ON DELETE CASCADE,
    CONSTRAINT FK_AnlamCevirileri_Dil FOREIGN KEY (dil_id)
        REFERENCES dbo.Diller(dil_id) ON DELETE NO ACTION
);
GO

-- 10. Kategoriler
CREATE TABLE dbo.Kategoriler (
    kategori_id INT IDENTITY(1,1) NOT NULL,
    kategori_kodu NVARCHAR(30) NOT NULL,
    CONSTRAINT PK_Kategoriler PRIMARY KEY (kategori_id),
    CONSTRAINT UQ_Kategoriler_KategoriKodu UNIQUE (kategori_kodu)
);
GO

-- 11. KategoriCevirileri
CREATE TABLE dbo.KategoriCevirileri (
    kategori_id INT NOT NULL,
    dil_id INT NOT NULL,
    kategori_adi NVARCHAR(60) NOT NULL,
    aciklama NVARCHAR(255) NULL,
    CONSTRAINT PK_KategoriCevirileri PRIMARY KEY (kategori_id, dil_id),
    CONSTRAINT FK_KategoriCevirileri_Kategori FOREIGN KEY (kategori_id)
        REFERENCES dbo.Kategoriler(kategori_id) ON DELETE CASCADE,
    CONSTRAINT FK_KategoriCevirileri_Dil FOREIGN KEY (dil_id)
        REFERENCES dbo.Diller(dil_id) ON DELETE NO ACTION
);
GO

-- 12. AnlamKategorileri
CREATE TABLE dbo.AnlamKategorileri (
    anlam_id INT NOT NULL,
    kategori_id INT NOT NULL,
    CONSTRAINT PK_AnlamKategorileri PRIMARY KEY (anlam_id, kategori_id),
    CONSTRAINT FK_AnlamKategorileri_Anlam FOREIGN KEY (anlam_id)
        REFERENCES dbo.Anlamlar(anlam_id) ON DELETE CASCADE,
    CONSTRAINT FK_AnlamKategorileri_Kategori FOREIGN KEY (kategori_id)
        REFERENCES dbo.Kategoriler(kategori_id) ON DELETE CASCADE
);
GO

-- 13. AnlamIliskileri
-- Rapor Bölüm 5 iyileştirmeleri: UNIQUE (kaynak_anlam_id, hedef_anlam_id, iliski_turu)
-- ve CHECK (kaynak_anlam_id <> hedef_anlam_id) eklendi.
-- MSSQL Error 1785 Çözümü: Anlamlar tablosuna çift FK referansı nedeniyle ON DELETE NO ACTION
-- kullanılır; anlam/kelime silinirken sp_AnlamSil / sp_KelimeSil ilişkileri güvenle temizler.
CREATE TABLE dbo.AnlamIliskileri (
    iliski_id INT IDENTITY(1,1) NOT NULL,
    kaynak_anlam_id INT NOT NULL,
    hedef_anlam_id INT NOT NULL,
    iliski_turu NVARCHAR(20) NOT NULL,
    CONSTRAINT PK_AnlamIliskileri PRIMARY KEY (iliski_id),
    CONSTRAINT UQ_AnlamIliskileri_Baglanti UNIQUE (kaynak_anlam_id, hedef_anlam_id, iliski_turu),
    CONSTRAINT CK_AnlamIliskileri_IliskiTuru CHECK (iliski_turu IN (N'ES_ANLAM', N'ZIT_ANLAM', N'CEVIRI')),
    CONSTRAINT CK_AnlamIliskileri_FarkliAnlam CHECK (kaynak_anlam_id <> hedef_anlam_id),
    CONSTRAINT FK_AnlamIliskileri_KaynakAnlam FOREIGN KEY (kaynak_anlam_id)
        REFERENCES dbo.Anlamlar(anlam_id) ON DELETE NO ACTION,
    CONSTRAINT FK_AnlamIliskileri_HedefAnlam FOREIGN KEY (hedef_anlam_id)
        REFERENCES dbo.Anlamlar(anlam_id) ON DELETE NO ACTION
);
GO

/* ============================================================================
   MODÜL 3: GÖRSEL VE ÖRNEK CÜMLE MODÜLÜ (4 TABLO)
   ============================================================================ */

-- 14. Gorseller
CREATE TABLE dbo.Gorseller (
    gorsel_id INT IDENTITY(1,1) NOT NULL,
    anlam_id INT NOT NULL,
    gorsel_url NVARCHAR(255) NOT NULL,
    CONSTRAINT PK_Gorseller PRIMARY KEY (gorsel_id),
    CONSTRAINT FK_Gorseller_Anlam FOREIGN KEY (anlam_id)
        REFERENCES dbo.Anlamlar(anlam_id) ON DELETE CASCADE
);
GO

-- 15. GorselCevirileri
CREATE TABLE dbo.GorselCevirileri (
    gorsel_id INT NOT NULL,
    dil_id INT NOT NULL,
    alt_metin NVARCHAR(150) NOT NULL,
    CONSTRAINT PK_GorselCevirileri PRIMARY KEY (gorsel_id, dil_id),
    CONSTRAINT FK_GorselCevirileri_Gorsel FOREIGN KEY (gorsel_id)
        REFERENCES dbo.Gorseller(gorsel_id) ON DELETE CASCADE,
    CONSTRAINT FK_GorselCevirileri_Dil FOREIGN KEY (dil_id)
        REFERENCES dbo.Diller(dil_id) ON DELETE NO ACTION
);
GO

-- 16. OrnekCumleler
CREATE TABLE dbo.OrnekCumleler (
    cumle_id INT IDENTITY(1,1) NOT NULL,
    anlam_id INT NOT NULL,
    cumle_metni NVARCHAR(MAX) NOT NULL,
    CONSTRAINT PK_OrnekCumleler PRIMARY KEY (cumle_id),
    CONSTRAINT FK_OrnekCumleler_Anlam FOREIGN KEY (anlam_id)
        REFERENCES dbo.Anlamlar(anlam_id) ON DELETE CASCADE
);
GO

-- 17. CumleCevirileri
CREATE TABLE dbo.CumleCevirileri (
    cumle_id INT NOT NULL,
    hedef_dil_id INT NOT NULL,
    ceviri_metni NVARCHAR(MAX) NOT NULL,
    CONSTRAINT PK_CumleCevirileri PRIMARY KEY (cumle_id, hedef_dil_id),
    CONSTRAINT FK_CumleCevirileri_Cumle FOREIGN KEY (cumle_id)
        REFERENCES dbo.OrnekCumleler(cumle_id) ON DELETE CASCADE,
    CONSTRAINT FK_CumleCevirileri_HedefDil FOREIGN KEY (hedef_dil_id)
        REFERENCES dbo.Diller(dil_id) ON DELETE NO ACTION
);
GO

/* ============================================================================
   MODÜL 4: KULLANICI ETKİLEŞİMİ, DEFTERLER, FLASHCARD VE KEŞİF MODÜLÜ (8 TABLO)
   ============================================================================ */

-- 18. Kullanicilar
CREATE TABLE dbo.Kullanicilar (
    kullanici_id INT IDENTITY(1,1) NOT NULL,
    tercih_edilen_dil_id INT NOT NULL,
    kullanici_adi NVARCHAR(50) NOT NULL,
    eposta NVARCHAR(100) NOT NULL,
    sifre_hash NVARCHAR(255) NOT NULL,
    rol NVARCHAR(20) NOT NULL
        CONSTRAINT DF_Kullanicilar_Rol DEFAULT N'UYE',
    kayit_tarihi DATETIME2 NOT NULL
        CONSTRAINT DF_Kullanicilar_KayitTarihi DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_Kullanicilar PRIMARY KEY (kullanici_id),
    CONSTRAINT UQ_Kullanicilar_KullaniciAdi UNIQUE (kullanici_adi),
    CONSTRAINT UQ_Kullanicilar_Eposta UNIQUE (eposta),
    CONSTRAINT CK_Kullanicilar_Rol CHECK (rol IN (N'UYE', N'EDITOR')),
    CONSTRAINT FK_Kullanicilar_TercihDil FOREIGN KEY (tercih_edilen_dil_id)
        REFERENCES dbo.Diller(dil_id) ON DELETE NO ACTION
);
GO

-- 19. KelimeOnerileri
CREATE TABLE dbo.KelimeOnerileri (
    oneri_id INT IDENTITY(1,1) NOT NULL,
    kullanici_id INT NOT NULL,
    dil_id INT NOT NULL,
    onerilen_kelime NVARCHAR(100) NOT NULL,
    onerilen_anlam NVARCHAR(MAX) NOT NULL,
    durum NVARCHAR(20) NOT NULL
        CONSTRAINT DF_KelimeOnerileri_Durum DEFAULT N'BEKLEMEDE',
    oneri_tarihi DATETIME2 NOT NULL
        CONSTRAINT DF_KelimeOnerileri_OneriTarihi DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_KelimeOnerileri PRIMARY KEY (oneri_id),
    CONSTRAINT CK_KelimeOnerileri_Durum CHECK (durum IN (N'BEKLEMEDE', N'ONAYLANDI', N'REDDEDILDI')),
    CONSTRAINT FK_KelimeOnerileri_Kullanici FOREIGN KEY (kullanici_id)
        REFERENCES dbo.Kullanicilar(kullanici_id) ON DELETE CASCADE,
    CONSTRAINT FK_KelimeOnerileri_Dil FOREIGN KEY (dil_id)
        REFERENCES dbo.Diller(dil_id) ON DELETE NO ACTION
);
GO

-- 20. Favoriler
CREATE TABLE dbo.Favoriler (
    kullanici_id INT NOT NULL,
    kelime_id INT NOT NULL,
    eklenme_tarihi DATETIME2 NOT NULL
        CONSTRAINT DF_Favoriler_EklenmeTarihi DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_Favoriler PRIMARY KEY (kullanici_id, kelime_id),
    CONSTRAINT FK_Favoriler_Kullanici FOREIGN KEY (kullanici_id)
        REFERENCES dbo.Kullanicilar(kullanici_id) ON DELETE CASCADE,
    CONSTRAINT FK_Favoriler_Kelime FOREIGN KEY (kelime_id)
        REFERENCES dbo.Kelimeler(kelime_id) ON DELETE CASCADE
);
GO

-- 21. KelimeDefterleri
CREATE TABLE dbo.KelimeDefterleri (
    defter_id INT IDENTITY(1,1) NOT NULL,
    kullanici_id INT NOT NULL,
    defter_adi NVARCHAR(100) NOT NULL,
    aciklama NVARCHAR(255) NULL,
    olusturma_tarihi DATETIME2 NOT NULL
        CONSTRAINT DF_KelimeDefterleri_OlusturmaTarihi DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_KelimeDefterleri PRIMARY KEY (defter_id),
    CONSTRAINT FK_KelimeDefterleri_Kullanici FOREIGN KEY (kullanici_id)
        REFERENCES dbo.Kullanicilar(kullanici_id) ON DELETE CASCADE
);
GO

-- 22. DefterIcerikleri
CREATE TABLE dbo.DefterIcerikleri (
    defter_id INT NOT NULL,
    kelime_id INT NOT NULL,
    eklenme_tarihi DATETIME2 NOT NULL
        CONSTRAINT DF_DefterIcerikleri_EklenmeTarihi DEFAULT SYSUTCDATETIME(),
    CONSTRAINT PK_DefterIcerikleri PRIMARY KEY (defter_id, kelime_id),
    CONSTRAINT FK_DefterIcerikleri_Defter FOREIGN KEY (defter_id)
        REFERENCES dbo.KelimeDefterleri(defter_id) ON DELETE CASCADE,
    CONSTRAINT FK_DefterIcerikleri_Kelime FOREIGN KEY (kelime_id)
        REFERENCES dbo.Kelimeler(kelime_id) ON DELETE CASCADE
);
GO

-- 23. FlashcardIlerlemesi
CREATE TABLE dbo.FlashcardIlerlemesi (
    kullanici_id INT NOT NULL,
    kelime_id INT NOT NULL,
    dogru_sayisi INT NOT NULL
        CONSTRAINT DF_Flashcard_Dogru DEFAULT 0,
    yanlis_sayisi INT NOT NULL
        CONSTRAINT DF_Flashcard_Yanlis DEFAULT 0,
    ust_uste_dogru INT NOT NULL
        CONSTRAINT DF_Flashcard_Seri DEFAULT 0,
    son_calisma_tarihi DATETIME2 NULL,
    sonraki_tekrar_tarihi DATETIME2 NULL,
    CONSTRAINT PK_FlashcardIlerlemesi PRIMARY KEY (kullanici_id, kelime_id),
    CONSTRAINT FK_FlashcardIlerlemesi_Kullanici FOREIGN KEY (kullanici_id)
        REFERENCES dbo.Kullanicilar(kullanici_id) ON DELETE CASCADE,
    CONSTRAINT FK_FlashcardIlerlemesi_Kelime FOREIGN KEY (kelime_id)
        REFERENCES dbo.Kelimeler(kelime_id) ON DELETE CASCADE
);
GO

-- 24. GununKelimesi
CREATE TABLE dbo.GununKelimesi (
    gunun_kelimesi_id INT IDENTITY(1,1) NOT NULL,
    tarih DATE NOT NULL,
    kelime_id INT NOT NULL,
    CONSTRAINT PK_GununKelimesi PRIMARY KEY (gunun_kelimesi_id),
    CONSTRAINT UQ_GununKelimesi_TarihKelime UNIQUE (tarih, kelime_id),
    CONSTRAINT FK_GununKelimesi_Kelime FOREIGN KEY (kelime_id)
        REFERENCES dbo.Kelimeler(kelime_id) ON DELETE CASCADE
);
GO

-- 25. GununKelimesiCevirileri
CREATE TABLE dbo.GununKelimesiCevirileri (
    gunun_kelimesi_id INT NOT NULL,
    dil_id INT NOT NULL,
    editor_notu NVARCHAR(255) NOT NULL,
    CONSTRAINT PK_GununKelimesiCevirileri PRIMARY KEY (gunun_kelimesi_id, dil_id),
    CONSTRAINT FK_GununKelimesiCevirileri_GK FOREIGN KEY (gunun_kelimesi_id)
        REFERENCES dbo.GununKelimesi(gunun_kelimesi_id) ON DELETE CASCADE,
    CONSTRAINT FK_GununKelimesiCevirileri_Dil FOREIGN KEY (dil_id)
        REFERENCES dbo.Diller(dil_id) ON DELETE NO ACTION
);
GO

/* ============================================================================
   PERFORMANS İNDEKSLERİ
   ============================================================================ */
CREATE NONCLUSTERED INDEX IX_Kelimeler_KelimeMetni ON dbo.Kelimeler(kelime_metni);
CREATE NONCLUSTERED INDEX IX_Kelimeler_DilId ON dbo.Kelimeler(dil_id);
CREATE NONCLUSTERED INDEX IX_YazimBicimleri_AlternatifYazim ON dbo.YazimBicimleri(alternatif_yazim);
CREATE NONCLUSTERED INDEX IX_Anlamlar_KelimeId ON dbo.Anlamlar(kelime_id);
CREATE NONCLUSTERED INDEX IX_AnlamIliskileri_Kaynak ON dbo.AnlamIliskileri(kaynak_anlam_id);
CREATE NONCLUSTERED INDEX IX_AnlamIliskileri_Hedef ON dbo.AnlamIliskileri(hedef_anlam_id);
CREATE NONCLUSTERED INDEX IX_GununKelimesi_Tarih ON dbo.GununKelimesi(tarih DESC);
CREATE NONCLUSTERED INDEX IX_KelimeOnerileri_Durum ON dbo.KelimeOnerileri(durum);
CREATE NONCLUSTERED INDEX IX_FlashcardIlerlemesi_Tekrar ON dbo.FlashcardIlerlemesi(kullanici_id, sonraki_tekrar_tarihi);
GO

/* ============================================================================
   GÜVENLİ SİLME SAKLI YORDAMLARI (CASCADE HELPER PROCEDURES)
   MSSQL Error 1785 nedeniyle ON DELETE NO ACTION kullanılan çift/elmas FK
   yollarını tek bir transaction içinde temizleyerek referans bütünlüğünü korur.
   ============================================================================ */

CREATE PROCEDURE dbo.sp_AnlamSil
    @anlam_id INT
AS
BEGIN
    SET NOCOUNT ON;
    BEGIN TRANSACTION;
    BEGIN TRY
        DELETE FROM dbo.AnlamIliskileri
        WHERE kaynak_anlam_id = @anlam_id OR hedef_anlam_id = @anlam_id;

        DELETE FROM dbo.Anlamlar
        WHERE anlam_id = @anlam_id;

        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        THROW;
    END CATCH
END;
GO

CREATE PROCEDURE dbo.sp_KelimeSil
    @kelime_id INT
AS
BEGIN
    SET NOCOUNT ON;
    BEGIN TRANSACTION;
    BEGIN TRY
        DELETE FROM dbo.AnlamIliskileri
        WHERE kaynak_anlam_id IN (SELECT anlam_id FROM dbo.Anlamlar WHERE kelime_id = @kelime_id)
           OR hedef_anlam_id IN (SELECT anlam_id FROM dbo.Anlamlar WHERE kelime_id = @kelime_id);

        DELETE FROM dbo.Kelimeler
        WHERE kelime_id = @kelime_id;

        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        THROW;
    END CATCH
END;
GO

CREATE PROCEDURE dbo.sp_DilSil
    @dil_id INT
AS
BEGIN
    SET NOCOUNT ON;
    IF EXISTS (SELECT 1 FROM dbo.Kelimeler WHERE dil_id = @dil_id)
       OR EXISTS (SELECT 1 FROM dbo.Kullanicilar WHERE tercih_edilen_dil_id = @dil_id)
       OR EXISTS (SELECT 1 FROM dbo.KelimeOnerileri WHERE dil_id = @dil_id)
    BEGIN
        THROW 50001, N'Bu dile bağlı kelime, kullanıcı veya öneri kaydı bulunduğu için dil silinemez.', 1;
    END

    BEGIN TRANSACTION;
    BEGIN TRY
        DELETE FROM dbo.GununKelimesiCevirileri WHERE dil_id = @dil_id;
        DELETE FROM dbo.CumleCevirileri WHERE hedef_dil_id = @dil_id;
        DELETE FROM dbo.GorselCevirileri WHERE dil_id = @dil_id;
        DELETE FROM dbo.KategoriCevirileri WHERE dil_id = @dil_id;
        DELETE FROM dbo.AnlamCevirileri WHERE dil_id = @dil_id;
        DELETE FROM dbo.KelimeKokenCevirileri WHERE dil_id = @dil_id;
        DELETE FROM dbo.SozcukTuruCevirileri WHERE dil_id = @dil_id;
        DELETE FROM dbo.DilCevirileri WHERE dil_id = @dil_id OR hedef_dil_id = @dil_id;
        DELETE FROM dbo.Diller WHERE dil_id = @dil_id;

        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;
        THROW;
    END CATCH
END;
GO
