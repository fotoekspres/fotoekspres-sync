#!/usr/bin/env python3
"""Rakibe göre fiyat (KLAS KART grubundaki ürünlerin bir kısmı için).

Hangi ürünler: rakip_fiyat.csv (sku, model, nova, ak, fotografium). Bir sütun boşsa o firma o ürünü satmıyor demektir.
Klas'ın fiyatı ve stoğu, sync.py'nin KLAS KART grubunda zaten okuduğu karttan gelir.

Kural (sadece stokta olan satıcılar dikkate alınır: Klas, Nova, Ak Elektronik, Fotografium):
  - En az 2 satıcı stokta: fiyat = 2. ucuz satıcının fiyatı - 1 TL,
    ama en ucuz satıcının fiyatı x TABAN'ın altına inmez (komisyon zararı olmasın).
  - En ucuz satıcının stoğu biterse o satıcı listeden düşer; böylece yeni en ucuz (eski 2.) satıcı tabanı belirler
    (fren: 2. firmadan site fiyatına alınsa da zarar edilmez).
  - Tek satıcı stokta: o Klas ise mevcut kural (Klas + KLAS KART marjı) kalır; başka bir firmaysa onun fiyatı x TABAN.
  - Hiçbir satıcıda stok yoksa: sitede stok 0, fiyat değişmez.
  - Stok: satıcılardan herhangi birinde varsa sitede stokta görünür.
Güvenlik:
  - Rakip sayfası okunamazsa o rakip bu turda hiç hesaba katılmaz (stoğu yok sayılmaz).
  - Rakip fiyatı Klas fiyatının %50'sinden düşükse hatalı kabul edilir ve kullanılmaz (raporda yazar).
Rapor: rapor/rakip_fiyat.txt
"""
import csv
import html
import math
import os
import re
import time

KOK = os.path.dirname(os.path.abspath(__file__))
LISTE = os.path.join(KOK, "rakip_fiyat.csv")
EK_LISTE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "yeni", "rakip_kart_rakip.csv")
RAPOR = os.path.join(KOK, "rapor", "rakip_fiyat.txt")
TABAN = 1.06          # en ucuz satıcı + %6
ALT_SINIR = 0.5       # Klas fiyatının bu oranından ucuz rakip fiyatı şüpheli sayılır
STOK_VAR = "5"
KAYNAKLAR = {
    "nova": ("Nova", "https://www.novafotograf.com/kategori/hafiza-kartlari?stoktakiler=1", "ideasoft"),
    "ak": ("Ak Elektronik", "https://www.akelektronik.com/kategori/hafiza-kartlari?stoktakiler=1", "ideasoft"),
    "fotografium": ("Fotografium", "https://fotografium.com/hafiza-kartlari-ve-kayit-uniteleri?stock=1", "tsoft"),
}


def yol(u):
    """Karşılaştırma için URL'nin yolu (alan adı ve ?... olmadan, küçük harf)."""
    u = html.unescape(u or "").strip()
    u = re.sub(r"^https?://[^/]+", "", u)
    return re.sub(r"[?#].*$", "", u).rstrip("/").lower()


def _ideasoft(sync, url):
    """İdeaSoft liste sayfası (stoktakiler=1): listede olan = stokta."""
    kartlar, gorulen = {}, set()
    for sayfa in range(1, 40):
        h = sync.getir(url + ("&" if "?" in url else "?") + f"tp={sayfa}")
        if h is None:
            return None
        yeni = 0
        for p in re.split(r'<div[^>]+class="[^"]*\bshowcase\b(?![-_])[^"]*"', h)[1:]:
            m = re.search(r'showcase-title.*?<a[^>]+href="([^"]+)"', p, re.S)
            if not m or m.group(1) in gorulen:
                continue
            gorulen.add(m.group(1))
            yeni += 1
            f = re.search(r'showcase-price-new[^>]*>(.*?)</div>', p, re.S)
            stok_yok = bool(re.search(r"stokta yok|tükendi|gelince haber", sync.temiz(p), re.I))
            kartlar[yol(m.group(1))] = (sync.para(sync.temiz(f.group(1))) if f else 0.0, not stok_yok)
        if yeni == 0:
            break
        time.sleep(1)
    return kartlar


def _tsoft(sync, url):
    """Fotografium liste sayfası: kart data-toggle="product", stok yazısı "Stokta Var"."""
    kartlar = {}
    for sayfa in range(1, 60):
        h = sync.getir(url + ("&" if "?" in url else "?") + f"pg={sayfa}")
        if h is None:
            if sayfa > 1 and kartlar:
                break  # son sayfadan sonrası 404
            return None
        yeni = 0
        for p in re.split(r'data-toggle="product"(?=[\s>])', h)[1:]:
            m = re.search(r'<a href="([^"]+)"[^>]*data-toggle="product-url"', p)
            if not m:
                continue
            k = yol(m.group(1))
            if k in kartlar:
                continue
            yeni += 1
            f = re.search(r'data-toggle="price-sell-vat"[^>]*>(.*?)<', p, re.S)
            kartlar[k] = (sync.para(sync.temiz(f.group(1))) if f else 0.0, "Stokta Var" in p)
        if yeni == 0:
            break
        time.sleep(1)
    return kartlar


def uygula(sync, urunler, kaynak_kart, klas_marj, ozet):
    """urunler: ana liste (yerinde değiştirilir). kaynak_kart: sku -> sync.py'nin eşlediği Klas kartı."""
    satirlar = []
    for liste in (LISTE, EK_LISTE):  # EK_LISTE: rakip_kart_uret.py'nin onaydan sonra ürettiği yeni ürünler
        if os.path.exists(liste):
            satirlar += [r for r in csv.DictReader(open(liste, encoding="utf-8")) if (r.get("sku") or "").strip()]
    if not satirlar:
        return
    okunan = {}
    for kod, (ad, url, tip) in KAYNAKLAR.items():
        k = _ideasoft(sync, url) if tip == "ideasoft" else _tsoft(sync, url)
        if not k:
            print(f"rakip_fiyat: {ad} okunamadı, bu turda hesaba katılmıyor")
            okunan[kod] = None
        else:
            print(f"rakip_fiyat: {ad} {len(k)} ürün")
            okunan[kod] = k
    sku_urun = {u["sku"]: u for u in urunler}
    rapor, degisen, okunamayan = [], 0, [KAYNAKLAR[k][0] for k, v in okunan.items() if v is None]
    for r in satirlar:
        sku = r["sku"].strip()
        u = sku_urun.get(sku)
        if not u:
            rapor.append(f"{sku}: sitede/listede yok, atlandı")
            continue
        saticilar, notlar = [], []
        kk = kaynak_kart.get(sku) if u.get("category") == "KLAS KART" else None
        klas_fiyat = kk["fiyat"] if kk and kk.get("stok") and kk.get("fiyat", 0) > 0 else 0.0
        if klas_fiyat:
            saticilar.append(("Klas", klas_fiyat))
        for kod, (ad, _, _) in KAYNAKLAR.items():
            hedef = (r.get(kod) or "").strip()
            if not hedef or okunan.get(kod) is None:
                continue
            fiyat, stok = okunan[kod].get(yol(hedef), (0.0, False))
            if not stok or fiyat <= 0:
                notlar.append(f"{ad} stokta yok")
                continue
            if klas_fiyat and fiyat < klas_fiyat * ALT_SINIR:
                notlar.append(f"{ad} {fiyat:.0f} şüpheli düşük, kullanılmadı")
                continue
            saticilar.append((ad, fiyat))
        saticilar.sort(key=lambda x: x[1])
        eski = (u["price"], u["stock"])
        okundu = bool(kk) or any((r.get(k) or "").strip() and okunan.get(k) is not None for k in KAYNAKLAR)
        if not saticilar and not okundu:
            yeni = eski
            kural = "kaynaklar okunamadı, değiştirilmedi"
        elif not saticilar:
            yeni = (u["price"], "0")
            kural = "hiçbir satıcıda stok yok"
        elif len(saticilar) == 1:
            ad, f = saticilar[0]
            fiyat = sync.satis_fiyati(f, klas_marj) if ad == "Klas" else int(math.ceil(f * TABAN))
            yeni = (str(fiyat), STOK_VAR)
            kural = f"tek satıcı ({ad})"
        else:
            (a1, f1), (a2, f2) = saticilar[0], saticilar[1]
            normal = int(math.floor(f2)) - 1
            taban = int(math.ceil(f1 * TABAN))
            yeni = (str(max(normal, taban)), STOK_VAR)
            kural = f"2. satıcı ({a2}) - 1 TL" if normal >= taban else f"taban: en ucuz ({a1}) + %6"
        if yeni != eski:
            degisen += 1
            u["price"], u["stock"] = yeni
        sira = ", ".join(f"{a} {f:.0f}" for a, f in saticilar) or "-"
        rapor.append(f"{sku} {r.get('model', '')}: {eski[0]} -> {yeni[0]} (stok {yeni[1]}) | {kural} | {sira}"
                     + (f" | {'; '.join(notlar)}" if notlar else ""))
    ozet.append(f"RAKİBE GÖRE FİYAT: {len(satirlar)} ürün, değişen {degisen}"
                + (f", okunamayan rakip: {', '.join(okunamayan)}" if okunamayan else ""))
    os.makedirs(os.path.dirname(RAPOR), exist_ok=True)
    with open(RAPOR, "w", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M UTC\n", time.gmtime()) + "\n".join(rapor) + "\n")
