/* ============================================================================
   Çok Dilli ve Etkileşimli Dijital Sözlük Sistemi
   Microsoft SQL Server (T-SQL) Örnek Veri Betiği (25 Tablo Tamamı)
   ============================================================================
   proje_raporu.pdf içerisindeki tüm örnek kayıtları birebir kimlik numaralarıyla
   (101..106, 1001..1006, 501..502, 10..11 vb.) içerir ve arama, eş/zıt anlam,
   Almanca arayüz ve çalışma kartı testleri için ek çok dilli kayıtlarla zenginleştirir.

   Demo Kullanıcı Giriş Bilgileri:
   - ahmet_yilmaz   (UYE, TR arayüz)    -> Şifre: Sifre123!
   - zeynep_kaya    (UYE, EN arayüz)    -> Şifre: Sifre123!
   - editor_mehmet  (EDITOR, TR arayüz) -> Şifre: Editor123!
   ============================================================================ */

SET NOCOUNT ON;
SET XACT_ABORT ON;
GO

BEGIN TRANSACTION;

/* İdempotent çalışma için mevcut verileri ters bağımlılık sırasıyla temizle */
DELETE FROM dbo.GununKelimesiCevirileri;
DELETE FROM dbo.GununKelimesi;
DELETE FROM dbo.FlashcardIlerlemesi;
DELETE FROM dbo.DefterIcerikleri;
DELETE FROM dbo.KelimeDefterleri;
DELETE FROM dbo.Favoriler;
DELETE FROM dbo.KelimeOnerileri;
DELETE FROM dbo.Kullanicilar;

DELETE FROM dbo.CumleCevirileri;
DELETE FROM dbo.OrnekCumleler;
DELETE FROM dbo.GorselCevirileri;
DELETE FROM dbo.Gorseller;

DELETE FROM dbo.AnlamIliskileri;
DELETE FROM dbo.AnlamKategorileri;
DELETE FROM dbo.KategoriCevirileri;
DELETE FROM dbo.Kategoriler;
DELETE FROM dbo.AnlamCevirileri;
DELETE FROM dbo.Anlamlar;

DELETE FROM dbo.YazimBicimleri;
DELETE FROM dbo.KelimeKokenCevirileri;
DELETE FROM dbo.Kelimeler;
DELETE FROM dbo.SozcukTuruCevirileri;
DELETE FROM dbo.SozcukTurleri;
DELETE FROM dbo.DilCevirileri;
DELETE FROM dbo.Diller;

/* ============================================================================
   MODÜL 1: DİL VE SÖZLÜK ÇEKİRDEK MODÜLÜ
   ============================================================================ */

-- 1. Diller
SET IDENTITY_INSERT dbo.Diller ON;
INSERT INTO dbo.Diller (dil_id, dil_kodu) VALUES
(1, N'tr'),
(2, N'en'),
(3, N'de');
SET IDENTITY_INSERT dbo.Diller OFF;

-- 2. DilCevirileri (TR, EN ve DE arayüzleri için tüm dil adları)
INSERT INTO dbo.DilCevirileri (dil_id, hedef_dil_id, dil_adi) VALUES
(1, 1, N'Türkçe'),
(1, 2, N'Turkish'),
(1, 3, N'Türkisch'),
(2, 1, N'İngilizce'),
(2, 2, N'English'),
(2, 3, N'Englisch'),
(3, 1, N'Almanca'),
(3, 2, N'German'),
(3, 3, N'Deutsch');

-- 3. SozcukTurleri
SET IDENTITY_INSERT dbo.SozcukTurleri ON;
INSERT INTO dbo.SozcukTurleri (tur_id, tur_kodu) VALUES
(1, N'NOUN'),
(2, N'VERB'),
(3, N'ADJ');
SET IDENTITY_INSERT dbo.SozcukTurleri OFF;

-- 4. SozcukTuruCevirileri
INSERT INTO dbo.SozcukTuruCevirileri (tur_id, dil_id, tur_adi) VALUES
(1, 1, N'İsim'),
(1, 2, N'Noun'),
(1, 3, N'Substantiv'),
(2, 1, N'Fiil'),
(2, 2, N'Verb'),
(2, 3, N'Verb'),
(3, 1, N'Sıfat'),
(3, 2, N'Adjective'),
(3, 3, N'Adjektiv');

-- 5. Kelimeler (101-106 rapor kayıtları + 107-118 zengin çok dilli test kayıtları)
SET IDENTITY_INSERT dbo.Kelimeler ON;
INSERT INTO dbo.Kelimeler (kelime_id, dil_id, kelime_metni, okunus_ipa, olusturma_tarihi) VALUES
(101, 2, N'bank',      N'/bæŋk/',             '2026-11-10T10:00:00'),
(102, 2, N'color',     N'/ˈkʌl.ɚ/',           '2026-11-10T10:05:00'),
(103, 1, N'banka',     N'/baŋka/',            '2026-11-10T10:10:00'),
(104, 1, N'kıyı',      N'/kɯjɯ/',             '2026-11-10T10:12:00'),
(105, 1, N'yüz',       N'/jyz/',              '2026-11-10T10:15:00'),
(106, 2, N'face',      N'/feɪs/',             '2026-11-10T10:18:00'),
(107, 2, N'shore',     N'/ʃɔːr/',             '2026-11-11T09:00:00'),
(108, 2, N'fast',      N'/fæst/',             '2026-11-11T09:15:00'),
(109, 2, N'rapid',     N'/ˈræp.ɪd/',          '2026-11-11T09:20:00'),
(110, 2, N'slow',      N'/sloʊ/',             '2026-11-11T09:25:00'),
(111, 1, N'hızlı',     N'/hɯzlɯ/',            '2026-11-11T09:30:00'),
(112, 1, N'yavaş',     N'/javaʃ/',            '2026-11-11T09:35:00'),
(113, 2, N'algorithm', N'/ˈæl.ɡə.rɪ.ðəm/',   '2026-11-12T16:30:00'),
(114, 1, N'algoritma', N'/alɡoɾitma/',        '2026-11-12T16:35:00'),
(115, 3, N'Ufer',      N'/ˈuː.fɐ/',           '2026-11-13T11:00:00'),
(116, 3, N'Farbe',     N'/ˈfaʁ.bə/',          '2026-11-13T11:10:00'),
(117, 3, N'Gesicht',   N'/ɡəˈzɪçt/',          '2026-11-13T11:20:00'),
(118, 1, N'renk',      N'/ɾeɲc/',             '2026-11-13T11:30:00');
SET IDENTITY_INSERT dbo.Kelimeler OFF;

-- 6. KelimeKokenCevirileri
INSERT INTO dbo.KelimeKokenCevirileri (kelime_id, dil_id, koken_bilgisi) VALUES
(101, 1, N'Eski İtalyanca ''banca'' (sarraf tezgahı) kelimesinden türemiştir.'),
(101, 2, N'Derived from Old Italian ''banca'', meaning money-changer''s table.'),
(101, 3, N'Abgeleitet vom altitalienischen ''banca'' (Tisch des Geldwechslers).'),
(102, 1, N'Latince ''color'' (renk, dış görünüş) kökünden gelmektedir.'),
(102, 2, N'From Old French ''colour'', from Latin ''color'' (hue, appearance).'),
(102, 3, N'Vom lateinischen ''color'' (Farbton, äußere Erscheinung).'),
(103, 1, N'İtalyanca ''banca'' sözcüğünden Osmanlı Türkçesine geçmiştir.'),
(103, 2, N'Borrowed into Turkish from Italian ''banca''.'),
(104, 1, N'Eski Türkçe ''kıdığ'' (kenar, sınır, sahil) kökünden evrilmiştir.'),
(105, 1, N'Eski Türkçe ''yüz'' (çehre; ayrıca sayı ve yüzmek eylemiyle eş sesli) kökenlidir.'),
(105, 2, N'Inherited from Old Turkic ''yüz'', demonstrating classic Turkish homonymy.'),
(106, 1, N'Latince ''facies'' (görünüş, biçim, çehre) sözcüğünden Fransızca yoluyla geçmiştir.'),
(106, 2, N'From Anglo-Norman ''face'', from Latin ''facies'' (form, appearance).'),
(108, 1, N'Eski İngilizce ''fæst'' (sıkı, sağlam, süratli) kökünden gelir.'),
(108, 2, N'From Old English ''fæst'' (firmly fixed, rapid).'),
(113, 1, N' Hârizmî''nin (Al-Khwarizmi) Latinceleştirilmiş adı ''Algoritmi''den türemiştir.'),
(113, 2, N'Named after the Persian mathematician Al-Khwarizmi (Latinized as Algoritmi).'),
(116, 1, N'Eski Yüksek Almanca ''farawa'' (görünüm, renk) sözcüğünden gelir.'),
(116, 3, N'Aus dem Althochdeutschen ''farawa'' (Aussehen, Gestalt, Farbe).');

-- 7. YazimBicimleri
SET IDENTITY_INSERT dbo.YazimBicimleri ON;
INSERT INTO dbo.YazimBicimleri (yazim_id, kelime_id, alternatif_yazim, yazim_bolge_kodu) VALUES
(1, 102, N'colour',    N'UK'),
(2, 102, N'color',     N'US'),
(3, 113, N'algorism',  N'Archaic'),
(4, 104, N'sahil',     N'TR-Eş'),
(5, 115, N'Flussufer', N'DE');
SET IDENTITY_INSERT dbo.YazimBicimleri OFF;

/* ============================================================================
   MODÜL 2: ANLAM, KATEGORİ VE ANLAMSAL İLİŞKİ MODÜLÜ
   ============================================================================ */

-- 8. Anlamlar (1001-1006 rapor kayıtları + 1007-1020 ek anlamlar)
SET IDENTITY_INSERT dbo.Anlamlar ON;
INSERT INTO dbo.Anlamlar (anlam_id, kelime_id, tur_id, kullanim_sikligi_kodu) VALUES
(1001, 101, 1, N'YAYGIN'), -- bank (finance, noun)
(1002, 101, 1, N'ORTA'),   -- bank (river, noun)
(1003, 103, 1, N'YAYGIN'), -- banka (finance, noun)
(1004, 104, 1, N'YAYGIN'), -- kıyı (geography, noun)
(1005, 105, 1, N'YAYGIN'), -- yüz (anatomy, noun)
(1006, 106, 1, N'YAYGIN'), -- face (anatomy, noun)
(1007, 102, 1, N'YAYGIN'), -- color (noun)
(1008, 107, 1, N'YAYGIN'), -- shore (geography, noun)
(1009, 108, 3, N'YAYGIN'), -- fast (adj)
(1010, 109, 3, N'ORTA'),   -- rapid (adj)
(1011, 110, 3, N'YAYGIN'), -- slow (adj)
(1012, 111, 3, N'YAYGIN'), -- hızlı (adj)
(1013, 112, 3, N'YAYGIN'), -- yavaş (adj)
(1014, 113, 1, N'YAYGIN'), -- algorithm (noun)
(1015, 114, 1, N'YAYGIN'), -- algoritma (noun)
(1016, 105, 2, N'ORTA'),   -- yüz / yüzmek emir/kök (verb sense of homonym yüz)
(1017, 115, 1, N'YAYGIN'), -- Ufer (de, geography)
(1018, 116, 1, N'YAYGIN'), -- Farbe (de, color)
(1019, 117, 1, N'YAYGIN'), -- Gesicht (de, anatomy)
(1020, 118, 1, N'YAYGIN'); -- renk (tr, color)
SET IDENTITY_INSERT dbo.Anlamlar OFF;

-- 9. AnlamCevirileri (Rapor tanımları korunarak TR, EN, DE karşılıklarla tamamlandı)
INSERT INTO dbo.AnlamCevirileri (anlam_id, dil_id, tanim_metni, yaygin_kullanim) VALUES
(1001, 1, N'Para ve kredi işlemleri yapan finans kuruluşu.', N'Ekonomi ve günlük konuşma'),
(1001, 2, N'A financial institution licensed to receive deposits and make loans.', N'Finance and daily speech'),
(1001, 3, N'Ein Kreditinstitut für Einlagen, Zahlungsverkehr und Kredite.', N'Finanzwesen und Alltag'),

(1002, 1, N'Akarsu veya nehir kenarındaki eğimli kara parçası.', N'Coğrafya ve doğa betimlemeleri'),
(1002, 2, N'The sloping land alongside a river, stream, or lake.', N'Geography and nature descriptions'),
(1002, 3, N'Der ansteigende Landstreifen entlang eines Flusses oder Sees.', N'Geografie und Natur'),

(1003, 1, N'Mevduat kabul eden, kredi veren ve finansal aracılık yapan kurum.', N'Ekonomi ve bankacılık'),
(1003, 2, N'An institution providing deposit, credit, and financial services.', N'Banking and economy'),

(1004, 1, N'Deniz, göl veya akarsuyun karayla birleştiği kenar şeridi.', N'Coğrafya ve günlük dil'),
(1004, 2, N'The land along the edge of a sea, lake, or river.', N'Geography'),

(1005, 1, N'Başın ön bölümü, çehre, surat.', N'Günlük dil ve anatomi'),
(1005, 2, N'The front part of a person''s head from the forehead to the chin.', N'Daily speech and anatomy'),
(1005, 3, N'Der vordere Teil des menschlichen Kopfes.', N'Anatomie und Alltag'),

(1006, 1, N'İnsan başının alın, göz, burun ve ağızı barındıran ön kısmı.', N'Anatomi ve günlük iletişim'),
(1006, 2, N'The front part of the head featuring the eyes, nose, and mouth.', N'Anatomy and daily speech'),

(1007, 1, N'Işığın göz retinasında oluşturduğu görsel algı niteliği, renk.', N'Sanat, tasarım ve günlük dil'),
(1007, 2, N'The property possessed by an object of producing different sensations on the eye as a result of the way it reflects light.', N'Art, design, and everyday speech'),
(1007, 3, N'Durch Lichtwellenlängen hervorgerufener visueller Eindruck.', N'Kunst und Alltag'),

(1008, 1, N'Deniz, göl veya büyük akarsu kıyısı, sahil.', N'Coğrafya'),
(1008, 2, N'The land along the edge of a large body of water.', N'Geography'),

(1009, 1, N'Yüksek hızla hareket eden veya kısa sürede gerçekleşen.', N'Günlük konuşma ve fizik'),
(1009, 2, N'Moving or capable of moving at high speed.', N'Everyday speech'),

(1010, 1, N'Çok kısa bir zaman diliminde gerçekleşen, çabuk, seri.', N'Akademik ve yazılı dil'),
(1010, 2, N'Happening in a short time or at a fast pace.', N'Formal and academic usage'),

(1011, 1, N'Düşük hızla ilerleyen, acele etmeyen, ağır.', N'Günlük dil'),
(1011, 2, N'Moving or operating at a low speed; not quick or fast.', N'Everyday speech'),

(1012, 1, N'Süratli, çabuk hareket eden.', N'Günlük konuşma'),
(1012, 2, N'Quick, speedy, moving with high velocity.', N'Daily usage'),

(1013, 1, N'Hızı az olan, ağır ilerleyen.', N'Günlük konuşma'),
(1013, 2, N'Not fast; moving at a gentle or low pace.', N'Daily usage'),

(1014, 1, N'Bir problemi çözmek için izlenen sonlu ve iyi tanımlanmış adımlar dizisi.', N'Bilgisayar bilimi ve matematik'),
(1014, 2, N'A finite sequence of rigorous instructions used to solve a class of problems or perform a computation.', N'Computer science and mathematics'),
(1014, 3, N'Eindeutige Handlungsvorschrift zur Lösung eines Problems.', N'Informatik und Mathematik'),

(1015, 1, N'Belirli bir hesaplama veya sorunu çözmek için tasarlanmış sıralı işlem basamakları.', N'Yazılım ve matematik'),
(1015, 2, N'Step-by-step computational procedure for solving a problem.', N'Software engineering'),

(1016, 1, N'Kol ve bacak hareketleriyle su yüzeyinde veya su içinde ilerlemek.', N'Spor ve günlük dil'),
(1016, 2, N'To propel the body through water using limbs.', N'Sports and daily usage'),

(1017, 1, N'Nehir, göl veya deniz kenarındaki kara şeridi.', N'Coğrafya'),
(1017, 2, N'Bank or shore of a river or lake.', N'Geography'),
(1017, 3, N'Begrenzungsfläche eines Gewässers zum Land hin.', N'Geografie'),

(1018, 1, N'Cisimlerin ışığı yansıtma biçimine göre algılanan renk niteliği.', N'Sanat ve günlük dil'),
(1018, 2, N'Visual perception of hue and pigment.', N'Art and daily speech'),
(1018, 3, N'Visuelle Eigenschaft von Oberflächen und Licht.', N'Kunst und Alltag'),

(1019, 1, N'Başın ön tarafı, yüz, çehre.', N'Anatomi'),
(1019, 2, N'Human face, countenance.', N'Anatomy'),
(1019, 3, N'Vorderseite des menschlichen Kopfes, Antlitz.', N'Anatomie'),

(1020, 1, N'Işığın kendi öz yapısına ve nesnelerce yansıtılmasına bağlı olarak gözde oluşturduğu duyum.', N'Sanat ve günlük dil'),
(1020, 2, N'Hue, tint, or visual sensation produced by light rays.', N'Art and daily speech');

-- 10. Kategoriler (1-3 rapor kategorileri + 4-5 ek kategoriler)
SET IDENTITY_INSERT dbo.Kategoriler ON;
INSERT INTO dbo.Kategoriler (kategori_id, kategori_kodu) VALUES
(1, N'FINANS'),
(2, N'COGRAFYA'),
(3, N'ANATOMI'),
(4, N'BILISIM'),
(5, N'GUNLUK_DIL');
SET IDENTITY_INSERT dbo.Kategoriler OFF;

-- 11. KategoriCevirileri
INSERT INTO dbo.KategoriCevirileri (kategori_id, dil_id, kategori_adi, aciklama) VALUES
(1, 1, N'Finans',     N'Bankacılık, yatırım ve ekonomi terimleri.'),
(1, 2, N'Finance',    N'Banking, investment, and economic terms.'),
(1, 3, N'Finanzen',   N'Begriffe aus Bankwesen, Investition und Wirtschaft.'),

(2, 1, N'Coğrafya',   N'Yeryüzü şekilleri ve doğal çevre terimleri.'),
(2, 2, N'Geography',  N'Landforms, rivers, and natural environment terms.'),
(2, 3, N'Geografie',  N'Landformen und Begriffe der natürlichen Umwelt.'),

(3, 1, N'Anatomi',    N'İnsan vücudu, organlar ve biyolojik yapı terimleri.'),
(3, 2, N'Anatomy',    N'Human body parts and biological structure terms.'),
(3, 3, N'Anatomie',   N'Begriffe des menschlichen Körpers und der Biologie.'),

(4, 1, N'Bilişim',    N'Bilgisayar bilimi, yazılım ve algoritma kavramları.'),
(4, 2, N'Computing',  N'Computer science, software, and algorithmic concepts.'),
(4, 3, N'Informatik', N'Begriffe aus Informatik, Software und Algorithmen.'),

(5, 1, N'Günlük Dil', N'Günlük iletişimde sık kullanılan temel sözcükler.'),
(5, 2, N'Daily Life', N'Core vocabulary frequently used in everyday communication.'),
(5, 3, N'Alltag',     N'Grundwortschatz der täglichen Kommunikation.');

-- 12. AnlamKategorileri
INSERT INTO dbo.AnlamKategorileri (anlam_id, kategori_id) VALUES
(1001, 1),
(1002, 2),
(1003, 1),
(1004, 2),
(1005, 3),
(1006, 3),
(1007, 5),
(1008, 2),
(1009, 5),
(1010, 5),
(1011, 5),
(1012, 5),
(1013, 5),
(1014, 4),
(1015, 4),
(1016, 5),
(1017, 2),
(1018, 5),
(1019, 3),
(1020, 5);

-- 13. AnlamIliskileri (1-3 rapor CEVIRI bağlantıları + ES_ANLAM, ZIT_ANLAM ve çok dilli CEVIRI)
SET IDENTITY_INSERT dbo.AnlamIliskileri ON;
INSERT INTO dbo.AnlamIliskileri (iliski_id, kaynak_anlam_id, hedef_anlam_id, iliski_turu) VALUES
(1,  1001, 1003, N'CEVIRI'),    -- bank (finance) <-> banka
(2,  1002, 1004, N'CEVIRI'),    -- bank (river)   <-> kıyı
(3,  1005, 1006, N'CEVIRI'),    -- yüz (anatomy)  <-> face
(4,  1002, 1008, N'ES_ANLAM'),  -- bank (river)   <-> shore
(5,  1002, 1017, N'CEVIRI'),    -- bank (river)   <-> Ufer (de)
(6,  1004, 1017, N'CEVIRI'),    -- kıyı           <-> Ufer (de)
(7,  1007, 1020, N'CEVIRI'),    -- color          <-> renk
(8,  1007, 1018, N'CEVIRI'),    -- color          <-> Farbe (de)
(9,  1006, 1019, N'CEVIRI'),    -- face           <-> Gesicht (de)
(10, 1005, 1019, N'CEVIRI'),    -- yüz            <-> Gesicht (de)
(11, 1009, 1010, N'ES_ANLAM'),  -- fast           <-> rapid
(12, 1009, 1011, N'ZIT_ANLAM'), -- fast           <-> slow
(13, 1009, 1012, N'CEVIRI'),    -- fast           <-> hızlı
(14, 1011, 1013, N'CEVIRI'),    -- slow           <-> yavaş
(15, 1012, 1013, N'ZIT_ANLAM'), -- hızlı          <-> yavaş
(16, 1014, 1015, N'CEVIRI');    -- algorithm      <-> algoritma
SET IDENTITY_INSERT dbo.AnlamIliskileri OFF;

/* ============================================================================
   MODÜL 3: GÖRSEL VE ÖRNEK CÜMLE MODÜLÜ
   ============================================================================ */

-- 14. Gorseller (Yerel statik SVG illüstrasyonlar sayesinde çevrimdışı/çevrimiçi kusursuz görünür)
SET IDENTITY_INSERT dbo.Gorseller ON;
INSERT INTO dbo.Gorseller (gorsel_id, anlam_id, gorsel_url) VALUES
(1, 1001, N'/static/img/senses/bank_building.svg'),
(2, 1002, N'/static/img/senses/river_bank.svg'),
(3, 1007, N'/static/img/senses/color_palette.svg'),
(4, 1005, N'/static/img/senses/face_anatomy.svg'),
(5, 1014, N'/static/img/senses/algorithm_flow.svg');
SET IDENTITY_INSERT dbo.Gorseller OFF;

-- 15. GorselCevirileri
INSERT INTO dbo.GorselCevirileri (gorsel_id, dil_id, alt_metin) VALUES
(1, 1, N'Modern bir banka binası dış görünümü'),
(1, 2, N'Exterior view of a modern bank building'),
(1, 3, N'Außenansicht eines modernen Bankgebäudes'),
(2, 1, N'Yeşilliklerle kaplı nehir kıyısı'),
(2, 2, N'Grassy river bank surrounded by greenery'),
(2, 3, N'Grünes Flussufer in der Natur'),
(3, 1, N'Canlı renk paleti ve ışık tayfı'),
(3, 2, N'Vibrant color palette and light spectrum'),
(4, 1, N'İnsan yüzü oranları çizimi'),
(4, 2, N'Human face proportions illustration'),
(5, 1, N'Adım adım algoritma akış şeması'),
(5, 2, N'Step-by-step algorithm flowchart');

-- 16. OrnekCumleler (501-502 rapor kayıtları + 503-509 ek örnek cümleler)
SET IDENTITY_INSERT dbo.OrnekCumleler ON;
INSERT INTO dbo.OrnekCumleler (cumle_id, anlam_id, cumle_metni) VALUES
(501, 1001, N'She went to the bank to deposit her paycheck.'),
(502, 1002, N'We had a picnic on the grassy bank of the river.'),
(503, 1007, N'The autumn leaves changed color overnight.'),
(504, 1005, N'Soğuk rüzgâr yüzüne çarpınca atkısını sıkıca sardı.'),
(505, 1006, N'A warm smile lit up her face when she saw old friends.'),
(506, 1009, N'Modern fiber networks transmit data at remarkably fast speeds.'),
(507, 1014, N'A binary search algorithm reduces lookup complexity to logarithmic time.'),
(508, 1017, N'Wir spazierten am ruhigen Ufer des Flusses entlang.'),
(509, 1016, N'Yaz sabahları sakin koyda yarım saat yüz.'),
(510, 1003, N'Merkez şubedeki banka sabah dokuzda müşteri kabulüne başlıyor.');
SET IDENTITY_INSERT dbo.OrnekCumleler OFF;

-- 17. CumleCevirileri
INSERT INTO dbo.CumleCevirileri (cumle_id, hedef_dil_id, ceviri_metni) VALUES
(501, 1, N'Maaş çekini yatırmak için bankaya gitti.'),
(501, 3, N'Sie ging zur Bank, um ihren Gehaltsscheck einzuzahlen.'),
(502, 1, N'Nehrin çimenli kıyısında piknik yaptık.'),
(502, 3, N'Wir machten ein Picknick am grasbewachsenen Flussufer.'),
(503, 1, N'Sonbahar yaprakları bir gecede renk değiştirdi.'),
(503, 3, N'Die Herbstblätter wechselten über Nacht die Farbe.'),
(504, 2, N'When the cold wind hit his face, he wrapped his scarf tightly.'),
(505, 1, N'Eski dostlarını görünce yüzünü sıcak bir gülümseme aydınlattı.'),
(506, 1, N'Modern fiber ağlar verileri dikkat çekici derecede hızlı iletir.'),
(507, 1, N'İkili arama algoritması arama karmaşıklığını logaritmik zamana indirir.'),
(508, 1, N'Nehrin sakin kıyısı boyunca yürüyüş yaptık.'),
(508, 2, N'We walked along the calm bank of the river.'),
(509, 2, N'Swim for half an hour in the calm cove on summer mornings.'),
(510, 2, N'The bank at the main branch starts serving customers at nine in the morning.');

/* ============================================================================
   MODÜL 4: KULLANICI ETKİLEŞİMİ, DEFTERLER, FLASHCARD VE KEŞİF MODÜLÜ
   ============================================================================ */

-- 18. Kullanicilar (Gerçek Werkzeug PBKDF2-SHA256 özetleri ile)
-- ahmet_yilmaz  -> Sifre123!
-- zeynep_kaya   -> Sifre123!
-- editor_mehmet -> Editor123!
SET IDENTITY_INSERT dbo.Kullanicilar ON;
INSERT INTO dbo.Kullanicilar (kullanici_id, tercih_edilen_dil_id, kullanici_adi, eposta, sifre_hash, rol, kayit_tarihi) VALUES
(1, 1, N'ahmet_yilmaz',  N'ahmet@ogrenci.edu.tr', N'pbkdf2:sha256:1000000$aKvOlGwcJQnd477u$077628657662ac4de46de03afa022d41c41384943bef9e89af2f6a7566950957', N'UYE',    '2026-10-01T09:00:00'),
(2, 2, N'zeynep_kaya',   N'zeynep@ogrenci.edu.tr', N'pbkdf2:sha256:1000000$dvYLZNQY6JHGIlgQ$a9d6a680390d86291e37110983bcfff24272a0b3bbf63ef546ad00b1e65f0823', N'UYE',    '2026-10-03T14:20:00'),
(3, 1, N'editor_mehmet', N'mehmet@sozluk.edu.tr',  N'pbkdf2:sha256:1000000$wq5dKdbdhgDoB5jJ$debdb3478319b835bed375db59237546c3eaab6179c00a057c65a5049eabcb6e', N'EDITOR', '2026-09-15T11:00:00');
SET IDENTITY_INSERT dbo.Kullanicilar OFF;

-- 19. KelimeOnerileri
SET IDENTITY_INSERT dbo.KelimeOnerileri ON;
INSERT INTO dbo.KelimeOnerileri (oneri_id, kullanici_id, dil_id, onerilen_kelime, onerilen_anlam, durum, oneri_tarihi) VALUES
(1, 1, 2, N'algorithm',  N'Adım adım problem çözme yöntemi',                                     N'ONAYLANDI',  '2026-11-12T16:10:00'),
(2, 2, 2, N'latency',    N'Veri iletimindeki gecikme süresi',                                    N'BEKLEMEDE',  '2026-11-15T18:45:00'),
(3, 1, 3, N'Zeitgeist',  N'Bir dönemin baskın kültürel, entelektüel ve düşünsel ruhu',           N'BEKLEMEDE',  '2026-11-18T11:20:00'),
(4, 2, 1, N'yakamoz',    N'Ay ışığının veya dış bir ışığın uyarımıyla denizde oluşan parıltı',   N'BEKLEMEDE',  '2026-11-19T20:05:00');
SET IDENTITY_INSERT dbo.KelimeOnerileri OFF;

-- 20. Favoriler
INSERT INTO dbo.Favoriler (kullanici_id, kelime_id, eklenme_tarihi) VALUES
(1, 101, '2026-11-11T12:00:00'),
(1, 102, '2026-11-11T12:05:00'),
(1, 113, '2026-11-13T10:15:00'),
(2, 101, '2026-11-14T09:30:00'),
(2, 106, '2026-11-14T09:35:00');

-- 21. KelimeDefterleri
SET IDENTITY_INSERT dbo.KelimeDefterleri ON;
INSERT INTO dbo.KelimeDefterleri (defter_id, kullanici_id, defter_adi, aciklama, olusturma_tarihi) VALUES
(10, 1, N'İş İngilizcesi',    N'Finans ve kurumsal iletişim kelimeleri',    '2026-11-11T12:10:00'),
(11, 1, N'YDS Hazırlık',      N'Çok anlamlı akademik kelimeler',            '2026-11-12T14:00:00'),
(12, 2, N'Computer Science',  N'Core computing and algorithm terminology',  '2026-11-15T10:00:00');
SET IDENTITY_INSERT dbo.KelimeDefterleri OFF;

-- 22. DefterIcerikleri
INSERT INTO dbo.DefterIcerikleri (defter_id, kelime_id, eklenme_tarihi) VALUES
(10, 101, '2026-11-11T12:15:00'),
(11, 101, '2026-11-12T14:05:00'),
(11, 102, '2026-11-12T14:10:00'),
(11, 108, '2026-11-13T15:00:00'),
(11, 113, '2026-11-13T15:05:00'),
(12, 113, '2026-11-15T10:05:00');

-- 23. FlashcardIlerlemesi
INSERT INTO dbo.FlashcardIlerlemesi (kullanici_id, kelime_id, dogru_sayisi, yanlis_sayisi, ust_uste_dogru, son_calisma_tarihi, sonraki_tekrar_tarihi) VALUES
(1, 101, 5, 1, 3, '2026-11-18T20:00:00', '2026-11-25T20:00:00'),
(1, 102, 2, 2, 0, '2026-11-19T21:15:00', '2026-11-20T21:15:00'),
(1, 108, 1, 0, 1, '2026-11-19T21:20:00', '2026-11-20T21:20:00'),
(1, 113, 0, 0, 0, NULL,                  NULL),
(2, 101, 3, 0, 3, '2026-11-18T18:00:00', '2026-11-25T18:00:00');

-- 24. GununKelimesi (Rapordaki 2026-11-20 kayıtları + bugünün tarihi için canlı kayıtlar)
SET IDENTITY_INSERT dbo.GununKelimesi ON;
INSERT INTO dbo.GununKelimesi (gunun_kelimesi_id, tarih, kelime_id) VALUES
(1, '2026-11-20', 101),
(2, '2026-11-20', 105);
SET IDENTITY_INSERT dbo.GununKelimesi OFF;

IF CAST(SYSUTCDATETIME() AS DATE) <> CAST('2026-11-20' AS DATE)
BEGIN
    SET IDENTITY_INSERT dbo.GununKelimesi ON;
    INSERT INTO dbo.GununKelimesi (gunun_kelimesi_id, tarih, kelime_id) VALUES
    (3, CAST(SYSUTCDATETIME() AS DATE), 101),
    (4, CAST(SYSUTCDATETIME() AS DATE), 105),
    (5, CAST(SYSUTCDATETIME() AS DATE), 116);
    SET IDENTITY_INSERT dbo.GununKelimesi OFF;
END

-- 25. GununKelimesiCevirileri
INSERT INTO dbo.GununKelimesiCevirileri (gunun_kelimesi_id, dil_id, editor_notu) VALUES
(1, 1, N'Bugünün İngilizce kelimesi ''bank'', hem finans hem coğrafya alanında sık kullanılır.'),
(1, 2, N'Today''s English word ''bank'' is widely used in both finance and geography.'),
(1, 3, N'Das englische Wort ''bank'' wird sowohl im Finanzwesen als auch in der Geografie häufig verwendet.'),
(2, 1, N'Türkçede eş sesli yapısıyla öne çıkan ''yüz'' kelimesini inceleyin.'),
(2, 2, N'Explore the Turkish word ''yüz'', famous for its rich homonymous meanings.'),
(2, 3, N'Entdecken Sie das türkische Wort ''yüz'', bekannt für seine vielseitige Homonymie.');

IF EXISTS (SELECT 1 FROM dbo.GununKelimesi WHERE gunun_kelimesi_id = 3)
BEGIN
    INSERT INTO dbo.GununKelimesiCevirileri (gunun_kelimesi_id, dil_id, editor_notu) VALUES
    (3, 1, N'Bugünün İngilizce kelimesi ''bank'', hem finans hem coğrafya alanında sık kullanılır.'),
    (3, 2, N'Today''s English word ''bank'' is widely used in both finance and geography.'),
    (3, 3, N'Das englische Wort ''bank'' wird sowohl im Finanzwesen als auch in der Geografie häufig verwendet.'),
    (4, 1, N'Türkçede eş sesli yapısıyla öne çıkan ''yüz'' kelimesini inceleyin.'),
    (4, 2, N'Explore the Turkish word ''yüz'', famous for its rich homonymous meanings.'),
    (4, 3, N'Entdecken Sie das türkische Wort ''yüz'', bekannt für seine vielseitige Homonymie.'),
    (5, 1, N'Almanca ''Farbe'' sözcüğü sanat ve günlük betimlemelerin temel yapıtaşıdır.'),
    (5, 2, N'The German noun ''Farbe'' is essential across art, design, and everyday descriptions.'),
    (5, 3, N'Das Substantiv ''Farbe'' prägt Redewendungen, Kunst und Alltagssprache.');
END

COMMIT TRANSACTION;
GO
