# Çok Dilli ve Etkileşimli Dijital Sözlük Sistemi

**BLM3001 – Veritabanı Yönetim Sistemleri** projesi kapsamında geliştirilmiş; **25 normalize tablodan (BCNF)** oluşan **Microsoft SQL Server (MSSQL)** veritabanı mimarisi, **Flask + `pyodbc`** sunucu katmanı ve **GNOME / Adwaita Web HIG** tasarım diline sahip tam kapsamlı dijital sözlük uygulaması.

---

## 1. Teknoloji Yığını

- **Backend:** Python 3.10+, **Flask 3**, `pyodbc`, `python-dotenv`, `Werkzeug` (`pbkdf2:sha256` şifre özetleme + oturum tabanlı kimlik doğrulama + CSRF koruması)
- **Veritabanı:** **Microsoft SQL Server (MSSQL)** — Tam Unicode (`NVARCHAR`, `N'...'`), `DATETIME2` + `SYSUTCDATETIME()`, `INT IDENTITY(1,1)` ve Error 1785 uyumlu referans bütünlüğü
- **Frontend:** Sunucu taraflı **Jinja2** şablonları, semantik **HTML5**, modern **CSS3** (Adwaita Light & Dark tema değişkenleri, CSS Grid, Flexbox) ve hafif **Vanilla JavaScript** (canlı otomatik tamamlama, Web Speech API sesli telaffuz, 3B çevrilebilir aralıklı tekrar çalışma kartları)

---

## 2. Veritabanı Mimarisi (4 Modül, 25 Tablo)

| Modül | Tablolar |
| :--- | :--- |
| **1. Dil ve Sözlük Çekirdek Modülü (7)** | `Diller`, `DilCevirileri`, `SozcukTurleri`, `SozcukTuruCevirileri`, `Kelimeler`, `KelimeKokenCevirileri`, `YazimBicimleri` |
| **2. Anlam, Kategori ve Anlamsal İlişki Modülü (6)** | `Anlamlar`, `AnlamCevirileri`, `Kategoriler`, `KategoriCevirileri`, `AnlamKategorileri`, `AnlamIliskileri` |
| **3. Görsel ve Örnek Cümle Modülü (4)** | `Gorseller`, `GorselCevirileri`, `OrnekCumleler`, `CumleCevirileri` |
| **4. Kullanıcı, Defter, Flashcard ve Keşif Modülü (8)** | `Kullanicilar`, `KelimeOnerileri`, `Favoriler`, `KelimeDefterleri`, `DefterIcerikleri`, `FlashcardIlerlemesi`, `GununKelimesi`, `GununKelimesiCevirileri` |

### MSSQL Uyarlama Notları ve Error 1785 Çözümü
1. **Çoklu Kaskad Yolu (MSSQL Error 1785):**
   - `DilCevirileri` (`Diller` tablosuna çift FK) ve `AnlamIliskileri` (`Anlamlar` tablosuna çift FK) üzerinde `ON DELETE NO ACTION` tanımlanmıştır.
   - `Diller` tablosundan çıkan elmas yolları (`Diller -> Kelimeler -> Anlamlar -> AnlamCevirileri` vb.) önlemek için `Diller(dil_id)` referanslarında `ON DELETE NO ACTION` kullanılmıştır.
   - Tekil ebeveyn-çocuk zincirlerinde (`Kelimeler -> Anlamlar -> AnlamCevirileri / AnlamKategorileri / Gorseller -> GorselCevirileri / OrnekCumleler -> CumleCevirileri`, `Kullanicilar / Kelimeler -> Favoriler / KelimeDefterleri -> DefterIcerikleri / FlashcardIlerlemesi`) doğrudan `ON DELETE CASCADE` korunmuştur.
   - Anlam, kelime veya kullanılmayan dil silinirken hem `db/schema.sql` içerisindeki saklı yordamlar (`dbo.sp_AnlamSil`, `dbo.sp_KelimeSil`, `dbo.sp_DilSil`) hem de `app/repositories/editor_repo.py` içerisindeki atomik transaction metotları bağımlı `AnlamIliskileri` / `*Cevirileri` kayıtlarını güvenle temizler.
2. **Bölüm 5 Veri Bütünlüğü İyileştirmeleri:**
   - `AnlamIliskileri` tablosuna `UNIQUE (kaynak_anlam_id, hedef_anlam_id, iliski_turu)` ve `CHECK (kaynak_anlam_id <> hedef_anlam_id)` kısıtlamaları eklenmiştir.

---

## 3. Kurulum ve Çalıştırma Adımları

### Ön Gereksinimler
- Python 3.10 veya üzeri
- Microsoft SQL Server (Yerel kurulum, Azure SQL veya Docker)
- Sisteminizde **Microsoft ODBC Driver 18 for SQL Server** (veya Driver 17) kurulu olmalıdır.

### Adım 1: Sanal Ortam ve Paketlerin Kurulumu

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows için: .venv\Scripts\activate
pip install -r requirements.txt
```

### Adım 2: Ortam Değişkenlerini (`.env`) Yapılandırma

```bash
cp .env.example .env
```

`.env` dosyasını kendi MSSQL sunucu bilgilerinize göre düzenleyin:

```ini
SECRET_KEY=cok-gizli-oturum-anahtari
MSSQL_DRIVER=ODBC Driver 18 for SQL Server
MSSQL_SERVER=localhost,1433
MSSQL_DATABASE=DijitalSozlukDB
MSSQL_USER=sa
MSSQL_PASSWORD=YourStrong!Passw0rd
MSSQL_TRUST_CERT=yes
```

> **İsteğe Bağlı (Docker ile Hızlı MSSQL Başlatma):**
> Yerel makinenizde SQL Server kurulu değilse tek komutla SQL Server 2022 ayağa kaldırabilirsiniz:
> ```bash
> docker compose up -d
> ```

### Adım 3: Veritabanı Şemasını ve Örnek Verileri Yükleme

#### Seçenek A — Otomatik Python Kurulum Betiği (Önerilen)
Veritabanını (`DijitalSozlukDB` — `Turkish_CI_AS` collation ile) otomatik oluşturur, ardından `db/schema.sql` ve `db/seed.sql` betiklerini çalıştırır:

```bash
python scripts/init_db.py
```

#### Seçenek B — SSMS veya `sqlcmd` ile Manuel Kurulum
SQL Server Management Studio (SSMS) veya `sqlcmd` üzerinde önce `DijitalSozlukDB` adında bir veritabanı oluşturup sırasıyla:
1. `db/schema.sql`
2. `db/seed.sql`
betiklerini çalıştırabilirsiniz.

### Adım 4: Uygulamayı Başlatma

```bash
python run.py
```

Tarayıcınızdan **`http://127.0.0.1:5000`** adresine gidin.

---

## 4. Hazır Test (Demo) Hesapları

`db/seed.sql` çalıştırıldığında rapordaki örnek kullanıcılar gerçek şifre özetleriyle hazır gelir:

| Kullanıcı Adı | E-posta | Rol | Tercih Edilen Arayüz Dili | Şifre |
| :--- | :--- | :--- | :--- | :--- |
| `ahmet_yilmaz` | `ahmet@ogrenci.edu.tr` | `UYE` | Türkçe (`tr`) | `Sifre123!` |
| `zeynep_kaya` | `zeynep@ogrenci.edu.tr` | `UYE` | İngilizce (`en`) | `Sifre123!` |
| `editor_mehmet` | `mehmet@sozluk.edu.tr` | `EDITOR` | Türkçe (`tr`) | `Editor123!` |

---

## 5. Doğrulama Testlerini Çalıştırma

Şema bütünlüğünü, MSSQL Error 1785 kaskad grafiğini, tüm repository sorgularını, aralıklı tekrar (SRS) algoritmasını ve Flask rotalarını doğrulamak için:

```bash
python -m unittest discover -s tests -v
```
