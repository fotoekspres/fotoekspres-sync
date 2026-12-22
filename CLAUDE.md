# Foto Ekspres senkron sistemi — çalışma notları

Kullanıcıyla her zaman Türkçe, kısa ve somut konuş. Hızlı çalış, gereksiz adım atma.

## Kesin kurallar
- Onay olmadan ürün silme, fiyat değiştirme yok.
- Mevcut ürünlerin stok kodu, açıklama, görsel, meta alanlarına dokunma.
- Yeni ürünler PASİF yüklenir. Garanti Süresi = 24 (içe aktarmadan sonra PUT ile).
- Açıklamalar uzun, özgün; tedarikçi/rakip izi yok; siyah, Helvetica 14pt, ortalı; "Resmi Türkiye Garantili".
- Kullanıcı Excel verirse SADECE o Excel'deki ürünlerle işlem yap.
- "DUR" derse hemen dur. E-posta bildirimi yok, taksit vurgusu yok.

## Dosyalar
- `sync.py`: ana iş ("Günlük fiyat-stok", `.github/workflows/sync.yml`). GitHub cron kapalı; cron-job.org günde 8 kez tetikler (02:20, 05:20, 08:20, 10:20, 14:20, 17:20, 20:20, 23:20 İstanbul). Bir çalışma ~20-27 dk.
- Panel feed'i 11:00, 15:00, 00:00'da çeker.
- `coklu_fiyat.py`: rakip (Klas/Nova/Ak/Fotografium) bazlı fiyat profilleri: Lens, LensCSN, LensDiger, Video, Monitor, Aksiyon, Batarya, Sigma.
- `insta360_fiyat.py` + `data/insta360_kaynak.csv`: Insta360 resmi site fiyatı × carpan (aksesuar 1, kamera 1.05).
- `data/stok_sifir.csv`: listedeki SKU'ların stoğu zorla 0.
- `eslesme.csv` (elle) > `data/kaynak.csv` (öğrenilmiş): Fotokolik eşleşmeleri (https://www.fotokolik.com/xml/<StokKodu>).
- `gruplar.csv`: grup marjları (HOBİFOTO INSTAX = 12, Telesin/K&F/PULUZ = 2).
- `data/yeni/*.xml`: yeni ürün XML'leri; `data/ilk_yukleme.txt` hangi dosyanın `feed/ilk_yukleme.xml` olacağını söyler.
- `data/barkod.csv`: yeni SKU'lara `<SKU>-F1` barkodu. Son kullanılan SKU numarası: 17461 (sıradaki 17462).
- Erdijital: `er_uret.py` → `feed/er_hafif.xml`, `feed/er_yeni.xml`; sonrasında `er_eklendi.yml` çalıştır.

## IdeaSoft panel (sedanurgarhan.myideasoft.com)
- Entegrasyon sayfası: `/index.php?do=admin/proIntegration&id=<N>&panel=true` (/admin/ öneki YOK).
- id: 13 Excel-Platinium, 17 erdijital, 19 xmlbankasi, 20 anadoluirfani, 21 anadoluirfa1, 22 anadoluirfa2.
- anadoluirfa2 (22) yeni ürün: forms[3] kaynağı `feed/ilk_yukleme.xml` yap + gönder → forms[4] katalog (removeOld/resetOldStock false) → forms[7] detay → forms[8] resim (ilerleme sayfası bitene kadar sayfadan AYRILMA) → forms[5] stok → forms[6] fiyat → kontrol → garanti PUT → forms[3]'ü `feed/fotoekspres.xml`'e geri al.
- erdijital (17): forms[2] indirme (yeni ürün için `feed/er_yeni.xml`, sonra `er_hafif.xml`'e geri al), forms[3] katalog, [4] stok, [5] fiyat, [6] detay, [7] resim.
- Admin API: `/admin-app/products?limit=100&page=N&sort=-id` (Accept: application/json). Garanti: tam nesneyi `PUT /admin-app/products/{id}`, header `X-CSRF-TOKEN` = aynı adlı çerez. limit en fazla 100.
- `price1` ürünün kendi para biriminde (USD ürünler sitede çevrilir, hata değil).

## Bekleyen iş
- DJI Lito: 4 ürün (Lito X1 FMC RC-N3, Lito X1 FMC RC 2, Lito X1 FMC Plus RC 2, Lito 1 FMC RC-N3) — kullanıcı A seçeneğini onayladı: stokta olan 2. en ucuz rakip (Nova/Ak/Fotografium) + %4,5, yukarı yuvarla. Kategori DRONE, pasif, garanti 24. Rakip linkleri: novafotograf.com/kategori/drone-modelleri, akelektronik.com/kategori/profesyonel-seri-drone, fotografium.com/hobi-amacli-dronelar.
- Sitede Mini 5 Pro FMC Plus RC2 iki kez yüklü (73.439 ve 74.999) — kullanıcıya bildirildi.
- Sıradaki kategoriler: gimbal, tripod, ışık (Godox hariç), çanta, boş alt kategoriler.
