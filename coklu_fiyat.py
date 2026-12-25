#!/usr/bin/env python3
"""Çok kaynaklı fiyat ve stok (Sigma ve batarya/şarj ürünleri).

Hangi ürünler: data/coklu_kaynak.csv (Sigma) ve data/coklu_kaynak_batarya.csv (sku, model, klas, nova, ak, fotografium).
Her sütunda o firmadaki ürün sayfasının yolu yazar; boşsa o firma o ürünü satmıyor demektir.
Dört firmanın ilgili liste sayfaları (PROFILLER, sadece stoktakiler) her çalışmada okunur.

Kural (sadece stokta olan firmalar dikkate alınır):
  - En az 2 firmada stok: fiyat = 2. en ucuz firmanın fiyatı + %3
    (en ucuz firmanın fiyatı/stoğu güncel değilse bile 2. firmadan alıp zarar etmemek için).
  - Tek firmada stok: o firmanın fiyatı + %6.
  - Hiçbir firmada stok yok: sitede stok 0, fiyat değişmez.
  - Stok: firmalardan herhangi birinde varsa sitede stokta görünür.
Güvenlik:
  - Bir firmanın sayfası okunamazsa o firma bu turda hiç hesaba katılmaz.
    Ürünün bulunduğu firmaların hiçbiri okunamadıysa ürün değiştirilmez.
  - Bir firmanın fiyatı diğer stoklu firmaların ortancasının %50'sinden düşükse hatalı sayılır, kullanılmaz.
Rapor: rapor/coklu_fiyat.txt
"""
import csv
import math
import os
import re
import time

import rakip_fiyat as rf

KOK = os.path.dirname(os.path.abspath(__file__))
RAPOR = os.path.join(KOK, "rapor", "coklu_fiyat.txt")  # profil başına: rapor/coklu_fiyat.txt, rapor/coklu_fiyat_batarya.txt
IKINCI_MARJ = 1.03   # 2. en ucuz firma + %3
TEK_MARJ = 1.06      # tek firma + %6
ALT_SINIR = 0.5
STOK_VAR = "5"
FIRMALAR = {"klas": "Klas", "nova": "Nova", "ak": "Ak Elektronik", "fotografium": "Fotografium", "bikamera": "Bikamera"}
# Her liste dosyası için firmaların okunacak sayfaları (sadece stoktakiler). Bir firmanın sayfalarından biri
# okunamazsa o firma o listede bu turda hiç hesaba katılmaz.
PROFILLER = [
    ("Sigma", os.path.join(KOK, "data", "coklu_kaynak.csv"), {
        "klas": [("https://www.klasfoto.com.tr/marka/sigma?stoktakiler=1", "ideasoft")],
        "nova": [("https://www.novafotograf.com/marka/sigma?stoktakiler=1", "ideasoft")],
        "ak": [("https://www.akelektronik.com/marka/sigma-1?stoktakiler=1", "ideasoft")],
        "fotografium": [("https://fotografium.com/sigma?stock=1", "tsoft")],
    }),
    ("Batarya", os.path.join(KOK, "data", "coklu_kaynak_batarya.csv"), {
        "klas": [("https://www.klasfoto.com.tr/kategori/batarya-ve-sarj-cihazlari?stoktakiler=1", "ideasoft"),
                 ("https://www.klasfoto.com.tr/marka/gopro?stoktakiler=1", "ideasoft")],
        "nova": [("https://www.novafotograf.com/kategori/batarya-sarj?stoktakiler=1", "ideasoft"),
                 ("https://www.novafotograf.com/marka/gopro?stoktakiler=1", "ideasoft")],
        "ak": [("https://www.akelektronik.com/kategori/batarya-sarj-cihazlari?stoktakiler=1", "ideasoft"),
               ("https://www.akelektronik.com/marka/gopro?stoktakiler=1", "ideasoft")],
        "fotografium": [("https://fotografium.com/bataryalar?stock=1", "tsoft"),
                        ("https://fotografium.com/sarj-cihazlari?stock=1", "tsoft"),
                        ("https://fotografium.com/batarya-sarj-setleri?stock=1", "tsoft"),
                        ("https://fotografium.com/ac-adaptorler?stock=1", "tsoft"),
                        ("https://fotografium.com/gopro?stock=1", "tsoft")],
    }),
]
# Lens (Tamron / Viltrox): 2. ucuz +%4, tek firma +%4 (kullanıcı kararı, Aralık 2026)
PROFILLER.append(("Lens", os.path.join(KOK, "data", "coklu_kaynak_lens.csv"), {
    "klas": [("https://www.klasfoto.com.tr/marka/tamron?stoktakiler=1", "ideasoft"),
             ("https://www.klasfoto.com.tr/marka/viltrox?stoktakiler=1", "ideasoft")],
    "nova": [("https://www.novafotograf.com/marka/tamron?stoktakiler=1", "ideasoft"),
             ("https://www.novafotograf.com/marka/viltrox?stoktakiler=1", "ideasoft")],
    "ak": [("https://www.akelektronik.com/marka/tamron?stoktakiler=1", "ideasoft"),
           ("https://www.akelektronik.com/marka/viltrox?stoktakiler=1", "ideasoft")],
    "fotografium": [("https://fotografium.com/tamron?stock=1", "tsoft"),
                    ("https://fotografium.com/viltrox?stock=1", "tsoft")],
}))
# Diğer lensler (Canon/Nikon/Sony eksikleri ve diğer markalar): tüm lens kategorileri
LENS_SAYFA = {
    "klas": [("https://www.klasfoto.com.tr/kategori/lensler-2?stoktakiler=1", "ideasoft")],
    "nova": [("https://www.novafotograf.com/kategori/lensler?stoktakiler=1", "ideasoft")],
    "ak": [("https://www.akelektronik.com/kategori/lensler?stoktakiler=1", "ideasoft")],
    "fotografium": [("https://fotografium.com/aynasiz-makine-lensleri?stock=1", "tsoft"),
                    ("https://fotografium.com/dslr-makine-lensleri?stock=1", "tsoft"),
                    ("https://fotografium.com/cine-video-lensler?stock=1", "tsoft")],
}
# Canon/Nikon/Sony: normal marj %4,5 (2. ucuz veya tek firma). Nikon satırlarında Nova sütunu boş bırakılır.
PROFILLER.append(("LensCSN", os.path.join(KOK, "data", "coklu_kaynak_lens_csn.csv"), LENS_SAYFA))
# Diğer markalar (Sirui, Samyang, Voigtländer ...): az satan, stok ani bitebilir -> %6
PROFILLER.append(("LensDiger", os.path.join(KOK, "data", "coklu_kaynak_lens_diger.csv"), LENS_SAYFA))
# Profesyonel video kameralar (Canon, Sony, Panasonic, Blackmagic): 2. ucuz +%4,5, tek firma +%4,5 (kullanıcı kararı, Aralık 2026)
PROFILLER.append(("Video", os.path.join(KOK, "data", "coklu_kaynak_video.csv"), {
    "klas": [("https://www.klasfoto.com.tr/kategori/video-kameralar?stoktakiler=1", "ideasoft")],
    "nova": [("https://www.novafotograf.com/kategori/profesyonel-video-kameralar?stoktakiler=1", "ideasoft")],
    "ak": [("https://www.akelektronik.com/kategori/profesyonel-video-kameralar?stoktakiler=1", "ideasoft"),
           ("https://www.akelektronik.com/kategori/handycam-video-kameralar?stoktakiler=1", "ideasoft")],
    "fotografium": [("https://fotografium.com/profesyonel-video-kameralar?stock=1", "tsoft"),
                    ("https://fotografium.com/handycam-video-kameralar?stock=1", "tsoft")],
}))
# Kamera üstü monitörler: EN UCUZ stoklu firma +%6, tek firma +%6 (kullanıcı kararı, Aralık 2026)
PROFILLER.append(("Monitor", os.path.join(KOK, "data", "coklu_kaynak_monitor.csv"), {
    "klas": [("https://www.klasfoto.com.tr/kategori/monitor-ve-kayit-sistemleri-1?stoktakiler=1", "ideasoft")],
    "nova": [("https://www.novafotograf.com/kategori/video-monitorleri?stoktakiler=1", "ideasoft")],
    "ak": [("https://www.akelektronik.com/kategori/monitorler-2?stoktakiler=1", "ideasoft")],
    "fotografium": [("https://fotografium.com/kamera-ustu-ekipmanlar?stock=1", "tsoft")],
}))
# Aksiyon kameralar: EN UCUZ stoklu firma +%6, tek firma +%6 (kullanıcı kararı, Aralık 2026)
PROFILLER.append(("Aksiyon", os.path.join(KOK, "data", "coklu_kaynak_aksiyon.csv"), {
    "nova": [("https://www.novafotograf.com/kategori/aksiyon-kamera?stoktakiler=1", "ideasoft")],
    "ak": [("https://www.akelektronik.com/kategori/aksiyon-kameralari?stoktakiler=1", "ideasoft")],
    "fotografium": [("https://fotografium.com/aksiyon-kameralari?stock=1", "tsoft")],
}))
# Drone (DJI Lito): 2. ucuz +%4,5, tek firma +%4,5 (kullanıcı kararı, Aralık 2026)
PROFILLER.append(("Drone", os.path.join(KOK, "data", "coklu_kaynak_drone.csv"), {
    "nova": [("https://www.novafotograf.com/kategori/drone?stoktakiler=1", "ideasoft")],
    "ak": [("https://www.akelektronik.com/kategori/drone-aksiyon?stoktakiler=1", "ideasoft")],
    "fotografium": [("https://fotografium.com/drone?stock=1", "tsoft")],
}))
# Gimbal: 2. ucuz +%4,5, tek firma +%4,5 (kullanıcı kararı, Aralık 2026)
PROFILLER.append(("Gimbal", os.path.join(KOK, "data", "coklu_kaynak_gimbal.csv"), {
    "klas": [("https://www.klasfoto.com.tr/marka/zhiyun?stoktakiler=1", "ideasoft"),
             ("https://www.klasfoto.com.tr/marka/dji?stoktakiler=1", "ideasoft")],
    "nova": [("https://www.novafotograf.com/kategori/gimbal-ve-aksesuarlari?stoktakiler=1", "ideasoft")],
    "ak": [("https://www.akelektronik.com/kategori/gimbal?stoktakiler=1", "ideasoft")],
    "fotografium": [("https://fotografium.com/gimbal-ve-sabitleyiciler?stock=1", "tsoft")],
}))
# Excel-Platinium ürünlerinden dört firmadan takip edilenler (data/coklu_kaynak_excel.csv). sync.py değil klas_stok.py kullanır.
EXCEL_LISTE = os.path.join(KOK, "data", "coklu_kaynak_excel.csv")
EXCEL_SAYFA = {
    "klas": [("https://www.klasfoto.com.tr/marka/dji?stoktakiler=1", "ideasoft")],
    "nova": [("https://www.novafotograf.com/kategori/gimbal-ve-aksesuarlari?stoktakiler=1", "ideasoft")],
    "ak": [("https://www.akelektronik.com/kategori/gimbal?stoktakiler=1", "ideasoft")],
    "fotografium": [("https://fotografium.com/gimbal-ve-sabitleyiciler?stock=1", "tsoft")],
}
# Yazıcı, kağıt ve mürekkep: 2. ucuz +%4,5, tek firma +%7 (kullanıcı kararı, Aralık 2026)
PROFILLER.append(("Yazici", os.path.join(KOK, "data", "coklu_kaynak_yazici.csv"), {
    "klas": [("https://www.klasfoto.com.tr/kategori/fotograf-baski-yazicilari?stoktakiler=1", "ideasoft")],
    "nova": [("https://www.novafotograf.com/kategori/yazici-printer?stoktakiler=1", "ideasoft")],
    "ak": [("https://www.akelektronik.com/kategori/yazicilar?stoktakiler=1", "ideasoft")],
    "fotografium": [("https://fotografium.com/yazicilar?stock=1", "tsoft")],
}))
# Bikamera: fiyat ve stok yalnız Bikamera'dan, +%4,5 (kullanıcı kararı, 23 Aralık 2026).
# Liste: sku, model, bikamera, grup. bikamera sütununda '|' ile birden çok adres olabilir (renk seçenekleri); stokta olan ilki kullanılır.
# Boya ürünleri 24 Aralık 2026'da Fotokolik'ten Bikamera'ya bağlandı (kullanıcı kararı).
# Yeni kategori gelince sayfası buraya eklenir.
PROFILLER.append(("Bikamera", os.path.join(KOK, "data", "coklu_kaynak_bikamera.csv"), {
    "bikamera": [("https://www.bikamera.com/kategori/tripod?stoktakiler=1", "bikamera"),
                 ("https://www.bikamera.com/kategori/pro-isik?stoktakiler=1", "bikamera"),
                 ("https://www.bikamera.com/kategori/pro-audio-1?stoktakiler=1", "bikamera"),
                 ("https://www.bikamera.com/marka/boya?stoktakiler=1", "bikamera"), ("https://www.bikamera.com/kategori/cantalar?stoktakiler=1", "bikamera"),
                 ("https://www.bikamera.com/kategori/hafiza-kartlari-ve-depolama?stoktakiler=1", "bikamera"),
                 ("https://www.bikamera.com/kategori/bataryalar-ve-piller?stoktakiler=1", "bikamera"),
                 ("https://www.bikamera.com/kategori/sarj-cihazlari-1?stoktakiler=1", "bikamera"),
                 ("https://www.bikamera.com/kategori/adaptor-pil-sarj-cihazlari?stoktakiler=1", "bikamera"),
                 ("https://www.bikamera.com/kategori/mobil-foto-video?stoktakiler=1", "bikamera"),
                 ("https://www.bikamera.com/kategori/pro-video-1?stoktakiler=1", "bikamera"),
                 ("https://www.bikamera.com/kategori/aksiyon-kamera-aksesuarlari?stoktakiler=1", "bikamera"),
                 ("https://www.bikamera.com/kategori/filtreler-1?stoktakiler=1", "bikamera"),
                                    ("https://www.bikamera.com/kategori/dji-store?stoktakiler=1", "bikamera")],  # dji-store: hepsi +%4,5
}))
EN_UCUZ = {"Monitor", "Aksiyon"}  # bu profillerde 2+ firmada stok varsa 2. ucuz yerine en ucuz firma esas alınır
MARJLAR = {"Lens": (1.04, 1.04), "LensCSN": (1.045, 1.045), "LensDiger": (1.06, 1.06), "Video": (1.045, 1.045), "Monitor": (1.06, 1.06), "Aksiyon": (1.06, 1.06), "Drone": (1.045, 1.045), "Gimbal": (1.045, 1.045), "Excel": (1.045, 1.045), "Bikamera": (1.045, 1.045), "Yazici": (1.045, 1.07)}  # profil: (2. ucuz marjı, tek firma marjı); yoksa IKINCI_MARJ / TEK_MARJ
KAYNAKLAR = {k: (FIRMALAR[k],) for k in FIRMALAR}


def uygula(sync, urunler, ozet):
    for ad, liste, sayfalar in PROFILLER:
        try:
            _uygula(sync, urunler, ozet, ad, liste, sayfalar)
        except Exception as e:  # noqa: BLE001
            print(f"coklu_fiyat {ad}: hata {e}")
            ozet.append(f"ÇOK KAYNAKLI FİYAT ({ad}): HATA ({e}), bu turda uygulanmadı")


KART_SINIR, KART_UCUZ_MARJ = 2000, 1.10  # Bikamera depolama, batarya, mobil, video, aksiyon ve filtre (grup "kart", "pil", "mobil", "video", "aksiyon", "filtre"): Bikamera fiyatı 2000 TL ve altıysa +%10, üstü +%4,5 (24 Aralık 2026)
UCUZ_KATEGORI = ("hafiza-kartlari-ve-depolama", "bataryalar-ve-piller", "sarj-cihazlari-1", "adaptor-pil-sarj-cihazlari", "mobil-foto-video", "pro-video-1",
                  "aksiyon-kamera-aksesuarlari", "filtreler-1")


def _tek_fiyat(fiyat, marj, grup):
    """Tek firma satış fiyatı ve kullanılan marj."""
    if grup in ("kart", "pil", "mobil", "video", "aksiyon", "filtre"):
        marj = KART_UCUZ_MARJ if fiyat <= KART_SINIR else marj
        return int(math.ceil(round(fiyat * marj, 4))), marj
    return int(math.ceil(fiyat * marj)), marj


_BIKAMERA_AD = {}  # ürün yolu -> (ad, kategori); yeni ürün raporu için
_ONBELLEK = {}  # aynı sayfa bir çalışmada birden fazla profilde okunmasın


def _bikamera(sync, url):
    """İdeaSoft liste sayfası; "önerilen ürünler" kutusundaki fiyatsız kartlar sayılmaz (yoksa ürün yanlışlıkla stoksuz görünür)."""
    kartlar = {}
    for sayfa in range(1, 60):
        h = sync.getir(url + ("&" if "?" in url else "?") + f"tp={sayfa}")
        if h is None:
            return None
        yeni = 0
        for p in re.split(r'<div[^>]+class="[^"]*\bshowcase\b(?![-_])[^"]*"', h)[1:]:
            m = re.search(r'showcase-title.*?<a[^>]+href="([^"]+)"', p, re.S)
            f = re.search(r'showcase-price-new[^>]*>(.*?)</div>', p, re.S)
            fiyat = sync.para(sync.temiz(f.group(1))) if f else 0.0
            if not m or fiyat <= 0 or rf.yol(m.group(1)) in kartlar:
                continue
            yeni += 1
            a = re.search(r'showcase-title.*?<a[^>]*>(.*?)</a>', p, re.S)
            _BIKAMERA_AD.setdefault(rf.yol(m.group(1)), (sync.temiz(a.group(1)).strip() if a else "", re.search(r"/(?:kategori|marka)/([^?/]+)", url).group(1)))
            kartlar[rf.yol(m.group(1))] = (fiyat, not re.search(r"stokta yok|tükendi|gelince haber", sync.temiz(p), re.I))
        if yeni == 0:
            break
        time.sleep(1)
    return kartlar


def _sayfa(sync, url, tip):
    if url not in _ONBELLEK:
        _ONBELLEK[url] = (rf._ideasoft(sync, url) if tip == "ideasoft" else
                          _bikamera(sync, url) if tip == "bikamera" else rf._tsoft(sync, url))
    return _ONBELLEK[url]


def _oku(sync, sayfalar):
    birlesik = {}
    for url, tip in sayfalar:
        k = _sayfa(sync, url, tip)
        if not k:
            return None
        for yol_, (f, st) in k.items():
            if yol_ not in birlesik or (st and not birlesik[yol_][1]):
                birlesik[yol_] = (f, st)
    return birlesik


def _bikamera_yeni(okunan, satirlar, ozet):
    """Takip edilen Bikamera kategorilerinde stokta olup bizde olmayanlar: rapor/bikamera_yeni.csv. Ürün yüklemez, yalnız bildirir."""
    haric_yol, rapor_yol = os.path.join(KOK, "data", "bikamera_haric.csv"), os.path.join(KOK, "rapor", "bikamera_yeni.csv")
    bilinen = {rf.yol(a) for r in satirlar for a in (r.get("bikamera") or "").split("|") if a.strip()}
    if os.path.exists(haric_yol):
        bilinen |= {rf.yol(r["bikamera"]) for r in csv.DictReader(open(haric_yol, encoding="utf-8"))}
    eski = {r["link"]: r["ilk_gorulme"] for r in csv.DictReader(open(rapor_yol, encoding="utf-8"))} if os.path.exists(rapor_yol) else {}
    bugun = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 3 * 3600))
    yeni = []
    for y, (fiyat, stok) in okunan.items():
        if stok and y not in bilinen:
            link = "https://www.bikamera.com" + y
            ad, kategori = _BIKAMERA_AD.get(y, ("", ""))
            yeni.append([eski.get(link, bugun), kategori, ad, f"{fiyat:g}", _tek_fiyat(fiyat, MARJLAR["Bikamera"][1], "kart" if kategori in UCUZ_KATEGORI else "")[0], link])
    yeni.sort(key=lambda x: (x[0], x[2]), reverse=True)
    os.makedirs(os.path.dirname(rapor_yol), exist_ok=True)
    with open(rapor_yol, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["ilk_gorulme", "kategori", "ad", "bikamera_fiyat", "satis_fiyati", "link"])
        w.writerows(yeni)
    ozet.append(f"BİKAMERA YENİ ÜRÜN: {len(yeni)} ürün bizde yok, liste: `rapor/bikamera_yeni.csv`")


def _uygula(sync, urunler, ozet, profil, LISTE, SAYFALAR):
    if not os.path.exists(LISTE):
        return
    satirlar = [r for r in csv.DictReader(open(LISTE, encoding="utf-8")) if (r.get("sku") or "").strip()]
    if not satirlar:
        return
    okunan = {}
    for kod, ad in FIRMALAR.items():
        if kod not in SAYFALAR and "bikamera" in (kod, profil.lower()):
            continue
        try:
            k = _oku(sync, SAYFALAR.get(kod, []))
        except Exception as e:  # noqa: BLE001
            print(f"coklu_fiyat: {ad} hata {e}")
            k = None
        okunan[kod] = k or None
        print(f"coklu_fiyat {profil}: {ad} " + (f"{len(k)} ürün" if k else "okunamadı, bu turda hesaba katılmıyor"))
    if profil == "Bikamera" and okunan.get("bikamera"):
        _bikamera_yeni(okunan["bikamera"], satirlar, ozet)
    ikinci_marj, tek_marj = MARJLAR.get(profil, (IKINCI_MARJ, TEK_MARJ))
    sku_urun = {u["sku"]: u for u in urunler}
    rapor, degisen = [], 0
    okunamayan = [FIRMALAR[k] for k, v in okunan.items() if v is None]
    for r in satirlar:
        sku = r["sku"].strip()
        u = sku_urun.get(sku)
        if not u:
            rapor.append(f"{sku}: listede yok, atlandı")
            continue
        aday, notlar, okundu = [], [], False
        for kod, ad in FIRMALAR.items():
            hedef = (r.get(kod) or "").strip()
            if not hedef or okunan.get(kod) is None:
                continue
            okundu = True
            secenek = [okunan[kod].get(rf.yol(a), (0.0, False)) for a in hedef.split("|")]
            fiyat, stok = next((x for x in secenek if x[1] and x[0] > 0), secenek[0])
            if stok and fiyat > 0:
                aday.append((ad, fiyat))
        saticilar = []
        if aday:
            fl = sorted(f for _, f in aday)
            ortanca = fl[len(fl) // 2]
            for ad, f in aday:
                if len(aday) >= 2 and f < ortanca * ALT_SINIR:
                    notlar.append(f"{ad} {f:.0f} şüpheli düşük, kullanılmadı")
                else:
                    saticilar.append((ad, f))
        saticilar.sort(key=lambda x: x[1])
        eski = (u["price"], u["stock"])
        if not saticilar and not okundu:
            yeni, kural = eski, "kaynaklar okunamadı, değiştirilmedi"
        elif not saticilar:
            yeni, kural = (u["price"], "0"), "hiçbir firmada stok yok"
        elif len(saticilar) == 1:
            ad, f = saticilar[0]
            satis, m = _tek_fiyat(f, tek_marj, r.get("grup"))
            yeni, kural = (str(satis), STOK_VAR), f"tek firma ({ad}) + %{(m - 1) * 100:g}"
        else:
            if profil in EN_UCUZ:
                ad, f = saticilar[0]
                yeni, kural = (str(int(math.ceil(f * ikinci_marj))), STOK_VAR), f"en ucuz ({ad}) + %{(ikinci_marj - 1) * 100:g}"
            else:
                ad, f = saticilar[1]
                yeni, kural = (str(int(math.ceil(f * ikinci_marj))), STOK_VAR), f"2. ucuz ({ad}) + %{(ikinci_marj - 1) * 100:g}"
        if yeni != eski:
            degisen += 1
            u["price"], u["stock"] = yeni
        sira = ", ".join(f"{a} {f:.0f}" for a, f in saticilar) or "-"
        rapor.append(f"{sku} {r.get('model', '')}: {eski[0]} -> {yeni[0]} (stok {yeni[1]}) | {kural} | {sira}"
                     + (f" | {'; '.join(notlar)}" if notlar else ""))
    ozet.append(f"ÇOK KAYNAKLI FİYAT ({profil}): {len(satirlar)} ürün, değişen {degisen}"
                + (f", okunamayan firma: {', '.join(okunamayan)}" if okunamayan else ""))
    rapor_yol = RAPOR if profil == "Sigma" else RAPOR.replace(".txt", f"_{profil.lower()}.txt")
    os.makedirs(os.path.dirname(rapor_yol), exist_ok=True)
    with open(rapor_yol, "w", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M UTC\n", time.gmtime()) + "\n".join(rapor) + "\n")
