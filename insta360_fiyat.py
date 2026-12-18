"""Insta360 resmi Türkiye sitesi (shop.insta360turkiye.com, Shopify) fiyat/stok takibi.
data/insta360_kaynak.csv: sku, model, handle, varyant, carpan
- Fiyat: resmi fiyat x carpan (aksesuar 1, kamera 1.05), yukarı yuvarlanır.
- Stok: resmi sitede varyant stokta ise 5, değilse ya da ürün kalkmışsa 0.
- Site okunamazsa hiçbir şey değiştirilmez.
"""
import csv
import json
import math
import os
import time

KOK = os.path.dirname(os.path.abspath(__file__))
LISTE = os.path.join(KOK, "data", "insta360_kaynak.csv")
RAPOR = os.path.join(KOK, "rapor", "insta360_fiyat.txt")
URL = "https://shop.insta360turkiye.com/products.json?limit=250&page={}"
STOK_VAR = "5"


def _oku(sync):
    urunler = {}
    for sayfa in range(1, 6):
        metin = sync.getir(URL.format(sayfa))
        if metin is None:
            return None if sayfa == 1 else urunler
        liste = json.loads(metin).get("products", [])
        if not liste:
            break
        for p in liste:
            urunler[p["handle"]] = {v["title"]: (float(v["price"] or 0), bool(v["available"])) for v in p["variants"]}
    return urunler


def uygula(sync, urunler, ozet):
    if not os.path.exists(LISTE):
        return
    satirlar = [r for r in csv.DictReader(open(LISTE, encoding="utf-8")) if (r.get("sku") or "").strip()]
    try:
        resmi = _oku(sync)
    except Exception as e:  # noqa: BLE001
        print(f"insta360_fiyat hata: {e}")
        resmi = None
    if not resmi:
        ozet.append("INSTA360 RESMİ SİTE: okunamadı, bu turda değiştirilmedi")
        return
    sku_urun = {u["sku"]: u for u in urunler}
    rapor, degisen, stokta = [], 0, 0
    for r in satirlar:
        sku = r["sku"].strip()
        u = sku_urun.get(sku)
        if not u:
            rapor.append(f"{sku}: listede yok, atlandı")
            continue
        eski = (u["price"], u["stock"])
        varyant = resmi.get(r["handle"], {}).get(r["varyant"])
        if not varyant:
            yeni, kural = (u["price"], "0"), "resmi sitede bulunamadı, stok 0"
        else:
            fiyat, var = varyant
            carpan = float(r.get("carpan") or 1)
            yeni_fiyat = str(int(math.ceil(fiyat * carpan))) if fiyat > 0 else u["price"]
            yeni = (yeni_fiyat, STOK_VAR if var else "0")
            kural = f"resmi {fiyat:.0f} x {carpan:g}" + ("" if var else ", resmi sitede stok yok")
            stokta += 1 if var else 0
        if yeni != eski:
            degisen += 1
            u["price"], u["stock"] = yeni
        rapor.append(f"{sku} {r.get('model', '')}: {eski[0]} -> {yeni[0]} (stok {yeni[1]}) | {kural}")
    ozet.append(f"INSTA360 RESMİ SİTE: {len(satirlar)} ürün, stokta {stokta}, değişen {degisen}")
    os.makedirs(os.path.dirname(RAPOR), exist_ok=True)
    with open(RAPOR, "w", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M UTC\n", time.gmtime()) + "\n".join(rapor) + "\n")
