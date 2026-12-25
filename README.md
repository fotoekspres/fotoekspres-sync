# fotoekspres-sync

Foto Ekspres (fotoekspres.com, İdeaSoft) ürünlerinin fiyat ve stoklarını bayi sitelerinden otomatik güncelleyen sistem.

**Sistem şu an nasıl?** → [`rapor/DURUM.md`](rapor/DURUM.md) (her çalışmadan sonra güncellenir; sorunlu grup varsa en üstte kırmızı görünür)

---

## İdeaSoft'un çektiği dosyalar

| İdeaSoft entegrasyonu | Dosya | Ne içerir |
|---|---|---|
| ANADOLUİRFA2 | `feed/fotoekspres.xml` | Ana dosya: aşağıdaki tüm grupların güncel fiyat ve stoğu |
| ERDİJİTAL | `feed/er_hafif.xml` | Erdijital ürünleri (sadece **Stok** adımıyla kullanılır) |
| Excel-Platinium | `feed/klas_stok.xls` | DJI / Sony / Canon (sadece **Stok + Fiyat** adımı) |
| XML BANKASI, ANADOLUİRFAN, ANADOLUİRFA1 | `feed/bos.xml` | Boş dosya. Eski entegrasyonlar yanlışlıkla çekilirse ürün açılmasın diye. **Silinmemeli.** |
| 3E Commerce paneli (pazaryerleri), "fotokolik" XML kaynağı | `feed/pazaryeri_telesin.xml` | Telesin + K&F Concept + PULUZ, eski Fotokolik XML yapısında (`pazaryeri_uret.py`) |
| panel.flymiletr.com (kendi pazaryeri panelimiz) | `pazaryeri` dalı: `pazaryeri_bikamera.xml` | Bikamera ürünleri, tek dosya, kategorileri içinde (`pazaryeri_bikamera.py`, ürün listesi `data/pazaryeri_bikamera.csv`). İdeaSoft'a verilmez |

Linkler `https://raw.githubusercontent.com/fotoekspres/fotoekspres-sync/main/feed/<dosya>` biçimindedir. Bu dosyaların adı değişirse İdeaSoft'taki link de değiştirilmelidir.

Geçici dosyalar (sadece yeni ürün yüklerken elle çekilir): `feed/ilk_yukleme.xml` (`data/ilk_yukleme.txt`'de adı yazan ürünler), `feed/er_yeni.xml` ve `feed/er_duzelt.xml` (Erdijital).

Site fiyatları ancak İdeaSoft'ta ilgili entegrasyon güncellendiğinde ("Dosyayı Çek") değişir.

## Otomatik çalışan işler (`.github/workflows`)

| İş | Ne zaman | Ne yapar |
|---|---|---|
| Gunluk fiyat-stok (`sync.yml` → `sync.py`) | Günde 8 kez: 02:20, 05:20, 08:20, 10:20, 14:20, 17:20, 20:20, 23:20 (dışarıdan tetiklenir) | Bütün grupları ve dört firmalı takip listelerini tarar, `feed/fotoekspres.xml`, Erdijital dosyaları ve raporları üretir |
| Klas DJI-Sony-Canon Excel (`klas_stok.yml` → `klas_stok.py`) | 3 saatte bir (00:47, 03:47, 06:47 ... Türkiye saati) | `feed/klas_stok.xls` |
| Pazaryeri XML Bikamera (`pazaryeri_bikamera.yml`) | Her saat :38 | Bikamera'dan fiyat ve stok okur, `pazaryeri` dalındaki XML'i yeniler |
| Klas hafiza karti urunleri (`klas_kart.yml`) | Elle | Klas hafıza kartı ürünlerini ilk kez üretir (yapıldı) |
| Fiyat analizi (`analiz.yml` → `analiz_topla.py`) | Elle | Makine ve lens fiyatlarını `data/analiz/` klasörüne toplar |
| Erdijital yeni urunler eklendi (`er_eklendi.yml`) | Elle | Erdijital'den yeni ürünler siteye yüklendikten sonra çalıştırılır |

Elle çalıştırmak için: **Actions** → işi seç → **Run workflow**.

## Pazaryeri dosyası (`pazaryeri_uret.py`)

Pazaryerlerine ürün gönderen 3E Commerce panelinin "fotokolik" kaynağı için `feed/pazaryeri_telesin.xml` üretilir (sync işiyle birlikte).

- Eski Fotokolik XML'indeki ürünler (pazaryerinde görünürlük almış ilanlar) **aynen** kopyalanır: UrunKartiID, ad, açıklama, görsel, kategori, VaryasyonID, stok kodu, barkod değişmez. Sadece stok ve fiyat yeni XML'den gelir.
- Yeni XML'de olmayan eski ürünler: stok 0 (silinmez).
- Yeni XML'de olup eski XML'de olmayanlar yeni ürün olarak eklenir (UrunKartiID = sitedeki stok kodu, barkodu yoksa `-F1`).
- `data/pazaryeri_ayar.csv`: `ESLE` (yeni stok kodu → eski UrunKartiID) ve `HARIC` (panelde başka kaynaktan zaten olan ürünler) kuralları.
- Fiyat: XML'deki satış fiyatı olduğu gibi (panel eskiden de böyle çekiyordu). Rapor: `rapor/pazaryeri.csv`, `rapor/pazaryeri.txt`.

## Gruplar (`gruplar.csv`)

Her ürünün `category` alanı hangi gruba (kaynağa) bağlı olduğunu söyler. Fiyat = kaynak fiyatı × (1 + marj), tam TL.

Güncel grup listesi, kaynak adresleri ve marjlar yalnızca `gruplar.csv` dosyasındadır (burada tekrar yazılmaz, eskimesin diye).

Ayrıca: **Erdijital** (`er_uret.py`, sadece stok) ve **DJI / Sony / Canon** (`klas_stok.py`, Excel; marjlar dosyanın içindeki `KAYNAK` bölümünde).

Marj değiştirmek için `gruplar.csv`'de `marj` sütununu değiştirmek yeterli.

## Dört firmadan takip (`coklu_fiyat.py`)

Bu listelerdeki ürünlerin fiyatı ve stoğu tek kaynağa değil dört firmaya birden bakılarak belirlenir. Bir firmada ürün biterse diğerlerine bakılır; hiçbirinde yoksa stok 0 olur.

| Liste (`data/`) | Ürünler |
|---|---|
| `coklu_kaynak.csv` | Sigma |
| `coklu_kaynak_batarya.csv` | Batarya ve şarj |
| `coklu_kaynak_lens.csv` | Tamron, Viltrox |
| `coklu_kaynak_lens_csn.csv` | Canon, Sony, Nikon lens |
| `coklu_kaynak_lens_diger.csv` | Diğer lens markaları |
| `coklu_kaynak_video.csv` | Video kameralar |
| `coklu_kaynak_monitor.csv` | Monitörler |
| `coklu_kaynak_aksiyon.csv` | Aksiyon kameralar |
| `coklu_kaynak_drone.csv` | Drone |
| `coklu_kaynak_gimbal.csv` | Gimbal |
| `coklu_kaynak_yazici.csv` | Yazıcı, kağıt, mürekkep (tek firma +%7) |
| `coklu_kaynak_bikamera.csv` | Bikamera ürünleri: fiyat ve stok yalnız Bikamera'dan, +%4,5. Boya ürünleri de buradadır. `grup` sütunu, ileride pazaryeri dosyasına toplanacak ürünleri gösterir |
| `bikamera_haric.csv` | Bikamera'da olup bilerek almadığımız ürünler (yeni ürün raporunda çıkmaz) |
| `coklu_kaynak_excel.csv` | Excel ile güncellenen DJI ürünlerinden dört firmaya bağlananlar (`klas_stok.py` kullanır) |

- Sütunlar: stok kodu, ad ve her firmadaki ürün sayfasının yolu. Firma satmıyorsa boş bırakılır.
- Okunan sayfalar ve marjlar `coklu_fiyat.py` içindedir (`PROFILLER`, `MARJLAR`, `EN_UCUZ`).
- Ayrıntı: `rapor/coklu_fiyat*.txt`.
- Bikamera kategorilerine sonradan eklenen veya stoğa giren, bizde olmayan ürünler: `rapor/bikamera_yeni.csv`.
- Bikamera depolama, batarya, mobil çekim, pro video, aksiyon kamera aksesuarı ve filtre ürünleri (grup `kart`, `pil`, `mobil`, `video`, `aksiyon`, `filtre`): Bikamera fiyatı 2.000 TL ve altıysa +%10, üstündeyse +%4,5. Sitede önceden olan 29 kart Klas/Nova/Ak/Fotografium kuralında kalır (`data/bikamera_haric.csv`). DJI sayfasındaki ürünler (grup `dji`) fiyatına bakılmadan +%4,5.
- Insta360 ürünleri ayrıdır: `insta360_fiyat.py` + `data/insta360_kaynak.csv` (resmî site).

## Rakibe göre fiyat (KLAS KART)

`rakip_fiyat.csv` içindeki ürünlerde (stok kodu + Nova / Ak Elektronik / Fotografium ürün linkleri) fiyat `rakip_fiyat.py` ile belirlenir:

- Stokta olan satıcılar (Klas, Nova, Ak, Fotografium) ucuzdan pahalıya sıralanır.
- Fiyat = 2. ucuz satıcı − 1 TL; ama en ucuz satıcı × 1,06'nın altına inmez (kart komisyonu zararı olmasın).
- En ucuz satıcının stoğu biterse listeden düşer; yeni en ucuz satıcı tabanı belirler (fren).
- Tek satıcı stokta: Klas ise Klas + %5; başka firmaysa o fiyat × 1,06. Hiç stok yoksa stok 0.
- Stok: dört satıcıdan herhangi birinde varsa sitede stokta.
- Klas fiyatının yarısından ucuz rakip fiyatı şüpheli sayılır, kullanılmaz. Okunamayan rakip sayfası o turda hesaba katılmaz.
- Ayrıntı: `rapor/rakip_fiyat.txt`.

Bir ürünü bu kuraldan çıkarmak için satırını `rakip_fiyat.csv`'den silmek yeterli; ürün yine Klas + %5 ile güncellenir.

## Sık yapılan işler

| İstek | Ne değişir |
|---|---|
| Bir ürünün kaynağını elle belirlemek | `eslesme.csv` (sku, kaynak ürün linki) |
| Ürünü başka gruba taşımak / feed'den çıkarmak | `data/tasima.csv` (sku, grup; grup `SİLİNDİ` ise feed'e yazılmaz) |
| Bir kaynak ürünü "yeni ürün adayı" listesinde görmemek | `haric.csv` |
| Görselleri düzeltmek | `data/gorsel.csv` (sku, görseller `|` ile) |
| Bir ürünün stoğunu zorla 0 yapmak | `data/stok_sifir.csv` |
| Barkod vermek | `data/barkod.csv` (sku, barkod) |
| Ürünü dört firmaya bağlamak | İlgili `data/coklu_kaynak_*.csv` dosyasına satır |
| Yeni grup eklemek | `gruplar.csv`'ye satır + ürünleri `data/yeni/<ad>.xml` ve `<ad>_kaynak.csv` olarak eklemek |

## Dosya haritası

- `sync.py` – ana program (gruplar, feed, raporlar). `rakip_fiyat.py` – rakibe göre fiyat. `coklu_fiyat.py` – dört firmadan takip. `insta360_fiyat.py` – Insta360. `klas_stok.py` – DJI/Sony/Canon Excel. `pazaryeri_uret.py` – pazaryeri dosyası.
- `*_uret.py` – bir kaynaktan ilk ürün dosyalarını üreten programlar: `klas_kart_uret.py`, `ekinci_uret.py`, `kamer_uret.py`, `gdx_uret.py`, `hobi_uret.py`, `rakip_kart_uret.py`, `er_uret.py` (+ `er_aciklama.py`).
- `data/urunler.xml` – sitedeki tüm sync ürünlerinin ana listesi (stok kodları ve id sırası buradan gelir, elle değiştirilmemeli).
- `data/kaynak.csv` – her ürünün kaynak sitedeki linki (sistem öğrenir ve günceller).
- `data/yeni/` – yeni eklenen ürün dosyaları (bir kez ana listeye eklenir). `data/taslak/` – onay bekleyen önizlemeler.
- `data/ham/` – kaynaklardan indirilen ham veriler. `feed/er_img/` – Erdijital ürün açıklamalarındaki görseller (sitede kullanılıyor, silinmemeli).
- `rapor/` – sadece sistemin her çalışmada yazdığı raporlar; analiz verisi buraya konmaz. `DURUM.md` (genel durum), `ozet.txt`, `rakip_fiyat.txt`, `klas_stok.txt`, `yeni-urunler.csv`, `er_bekleyen.txt`.
