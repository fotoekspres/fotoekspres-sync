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

Linkler `https://raw.githubusercontent.com/fotoekspres/fotoekspres-sync/main/feed/<dosya>` biçimindedir. Bu dosyaların adı değişirse İdeaSoft'taki link de değiştirilmelidir.

Site fiyatları ancak İdeaSoft'ta ilgili entegrasyon güncellendiğinde ("Dosyayı Çek") değişir.

## Otomatik çalışan işler (`.github/workflows`)

| İş | Ne zaman | Ne yapar |
|---|---|---|
| Gunluk fiyat-stok (`sync.yml` → `sync.py`) | 3 saatte bir (:17) | Bütün grupları tarar, `feed/fotoekspres.xml`, Erdijital dosyaları ve raporları üretir |
| Klas DJI-Sony-Canon Excel (`klas_stok.yml` → `klas_stok.py`) | 3 saatte bir (:47) | `feed/klas_stok.xls` |
| Yeni fiyat kurali (`fiyat_kurali.yml` → `analiz_topla.py` + `fiyat_kurali.py`) | Her gün 05:23 | Sony/Canon/Nikon makine + lens: rakip listelerini toplar, `data/fiyat_kurali.csv` |
| Klas hafiza karti urunleri (`klas_kart.yml`) | Elle | Klas hafıza kartı ürünlerini ilk kez üretir (yapıldı) |
| Erdijital yeni urunler eklendi (`er_eklendi.yml`) | Elle | Erdijital'den yeni ürünler siteye yüklendikten sonra çalıştırılır |

Elle çalıştırmak için: **Actions** → işi seç → **Run workflow**.

## Gruplar (`gruplar.csv`)

Her ürünün `category` alanı hangi gruba (kaynağa) bağlı olduğunu söyler. Fiyat = kaynak fiyatı × (1 + marj), tam TL.

| Grup | Kaynak | Marj |
|---|---|---|
| KLAS NİKON | Klas / Nikon | %4,5 |
| NOVA GİMBAL | Nova / gimbal | %4,5 |
| FOTOKOLİK TELESİN | Fotokolik / Telesin | %4,5 |
| FOTOKOLİK RODE | Fotokolik / Rode | %4,5 |
| FOTOGRAFIUM SARAMONİC | Fotografium / Saramonic | %6 |
| FOTOKOLİK SARAMONİC | Fotokolik / Saramonic WiTalk | %6 |
| FOTOKOLİK SES | Fotokolik / ses (Rode, Saramonic, Boya hariç) | %7 |
| FOTOKOLİK BOYA | Fotokolik / Boya | %5 |
| FOTOGRAFIUM SES | Fotografium / pro audio | %7 |
| KLAS SES | Klas / pro audio | %7 |
| NOVA SES | Nova / ses | %7 |
| GDX | gdx.com.tr | %6 |
| EKİNCİ | Ekinci XML | %0 |
| KAMER | Kamer İthalat XML | %2,5 |
| HOBİFOTO INSTAX | Hobifoto / Instax | %18 |
| KLAS KART | Klas / hafıza kartları | %5 (83 üründe rakibe göre fiyat, aşağıda) |

Ayrıca: **Erdijital** (`er_uret.py`, sadece stok) ve **DJI / Sony / Canon** (`klas_stok.py`, Excel; marjlar dosyanın içinde: DJI %8, Canon %4,5, Sony %4,5).

Marj değiştirmek için `gruplar.csv`'de `marj` sütununu değiştirmek yeterli.

## Yeni fiyat kuralı (Sony / Canon / Nikon makine + lens, Aralık 2026)

`data/fiyat_kurali_urunler.csv` içindeki ürünlerde (313 ürün) fiyat `fiyat_kurali.py` ile belirlenir:

- Maliyet = stokta olan en ucuz resmi satıcı (Klas, Nova, Fotografium, Ak Elektronik). Nikon'da Nova hesaba katılmaz.
- Satış = maliyet × 1,047 (%3 kart komisyonu + %1,5 reklam), tam TL.
- Fiyat değişmez, `rapor/fiyat_kurali.txt` "Claude kontrolü" bölümüne yazılır: en ucuz satıcı 2.den %10+ ucuzsa, eşleşme yaklaşıksa,
  yeni fiyat normal fiyattan %20+ farklıysa (bu sonuncusu `rapor/klas_stok.txt` / `rapor/ozet.txt` içinde).
- Hiçbir satıcıda stok yoksa normal fiyat (Klas + marj) kalır. Stok her zaman Klas'a göre.
- Sony/Canon fiyatı Excel'e (`klas_stok.py`), Nikon fiyatı `feed/fotoekspres.xml`'e (`sync.py`) yazılır.
- Güvenlik: `data/fiyat_kurali.csv` 2 günden eskiyse kullanılmaz; o sabah okunamayan rakip listesi hesaba katılmaz.
- Bir ürünü kuraldan çıkarmak için satırını `data/fiyat_kurali_urunler.csv`'den silmek yeterli.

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
| Yeni grup eklemek | `gruplar.csv`'ye satır + ürünleri `data/yeni/<ad>.xml` ve `<ad>_kaynak.csv` olarak eklemek |

## Dosya haritası

- `sync.py` – ana program (gruplar, feed, raporlar). `rakip_fiyat.py` – rakibe göre fiyat.
- `*_uret.py` – bir kaynaktan ilk ürün dosyalarını üreten programlar: `klas_kart_uret.py`, `ekinci_uret.py`, `kamer_uret.py`, `gdx_uret.py`, `hobi_uret.py`, `er_uret.py` (+ `er_aciklama.py`).
- `data/urunler.xml` – sitedeki tüm sync ürünlerinin ana listesi (stok kodları ve id sırası buradan gelir, elle değiştirilmemeli).
- `data/kaynak.csv` – her ürünün kaynak sitedeki linki (sistem öğrenir ve günceller).
- `data/yeni/` – yeni eklenen ürün dosyaları (bir kez ana listeye eklenir). `data/taslak/` – onay bekleyen önizlemeler.
- `data/ham/` – kaynaklardan indirilen ham veriler. `feed/er_img/` – Erdijital ürün açıklamalarındaki görseller (sitede kullanılıyor, silinmemeli).
- `rapor/` – `DURUM.md` (genel durum), `ozet.txt`, `rakip_fiyat.txt`, `klas_stok.txt`, `yeni-urunler.csv`, `er_bekleyen.txt`.
