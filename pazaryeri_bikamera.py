#!/usr/bin/env python3
"""Pazaryeri XML'i (Bikamera ürünleri): tek dosya, her ürünün kategorisi içinde yazar.

Kullanım: python pazaryeri_bikamera.py <önceki durum.json veya -> <çıktı klasörü>
- Hangi ürünler: data/pazaryeri_bikamera.csv (sku, ana_kategori, kategori). Satır silinirse ürün XML'den çıkar.
- Ad, açıklama, görsel: feed/fotoekspres.xml. Fiyat ve stok: her çalışmada Bikamera'dan taze okunur (kurallar coklu_fiyat.py'de).
- Bikamera okunamazsa son bilinen fiyat ve stok aynen kalır.
- Bir turda stoklu ürünlerin %15'inden fazlası birden stoksuz görünürse şüpheli sayılır ve uygulanmaz;
  üst üste 3 tur aynı sonuç çıkarsa gerçek kabul edilir.
Çıktı `pazaryeri` dalına yazılır (.github/workflows/pazaryeri_bikamera.yml), ana daldaki dosyalara dokunmaz.
Biçim: İdeaSoft (<item>), panel.flymiletr.com "ideasoft" biçimiyle okur. Fiyatlar KDV dahil TL.
"""
import csv
import html
import json
import os
import re
import sys
import time

import coklu_fiyat as cf
import sync

KOK = os.path.dirname(os.path.abspath(__file__))
LISTE = os.path.join(KOK, "data", "pazaryeri_bikamera.csv")
SUPHE_ORANI, SUPHE_TUR = 0.15, 3


def aciklama(metin):
    """Siteye özel son bölüm (kurye, iade, mağaza) pazaryerinde yazılmaz."""
    metin = re.sub(r"(?:\s*<div>&nbsp;</div>)?\s*<div><strong>Neden Foto Ekspres\?</strong></div>.*$", "\n</div>", metin, flags=re.S)
    return "\n".join(s for s in metin.split("\n") if not re.search(r"mağazamız|Foto Ekspres", s)).replace("]]>", "")


def main(onceki_yol, cikti):
    liste = list(csv.DictReader(open(LISTE, encoding="utf-8")))
    ana = {u["sku"]: u for u in sync.oku(open(sync.FEED, encoding="utf-8").read())}
    durum = {}
    if os.path.exists(onceki_yol):
        durum = json.load(open(onceki_yol, encoding="utf-8"))
    onceki = durum.get("urunler", {})
    urunler = []
    for r in liste:
        u = ana.get(r["sku"])
        if not u:
            print(f"{r['sku']}: ana dosyada yok, atlandı")
            continue
        u = dict(u)
        if r["sku"] in onceki:
            u["price"], u["stock"] = onceki[r["sku"]]
        u["_ana"], u["_alt"] = r["ana_kategori"], r["kategori"]
        urunler.append(u)
    eski = {u["sku"]: (u["price"], u["stock"]) for u in urunler}

    _, takip, sayfalar = next(p for p in cf.PROFILLER if p[0] == "Bikamera")
    okunan = cf._oku(sync, sayfalar["bikamera"])
    okundu, supheli = bool(okunan), durum.get("supheli", 0)
    if okundu:
        hedef = {r["sku"].strip(): r for r in csv.DictReader(open(takip, encoding="utf-8"))}
        marj = cf.MARJLAR["Bikamera"][1]
        for u in urunler:
            r = hedef[u["sku"]]
            sec = [okunan.get(cf.rf.yol(a), (0.0, False)) for a in r["bikamera"].split("|") if a.strip()]
            fiyat = next((f for f, st in sec if st and f > 0), None)
            if fiyat:
                u["price"], u["stock"] = str(cf._tek_fiyat(fiyat, marj, r["grup"])[0]), cf.STOK_VAR
            else:
                u["stock"] = "0"
        stoklu = [s for s, (_, st) in eski.items() if st != "0"]
        biten = sum(1 for u in urunler if u["stock"] == "0" and eski[u["sku"]][1] != "0")
        if biten > max(10, len(stoklu) * SUPHE_ORANI) and supheli + 1 < SUPHE_TUR:
            supheli += 1
            print(f"şüpheli tur {supheli}/{SUPHE_TUR}: {biten} ürün birden stoksuz göründü, uygulanmadı")
            for u in urunler:
                u["price"], u["stock"] = eski[u["sku"]]
        else:
            supheli = 0
    else:
        print("Bikamera okunamadı, son bilinen fiyat ve stok korunuyor")

    c = lambda s: f"<![CDATA[{s}]]>"
    satir = ['<?xml version="1.0" encoding="utf-8"?>', "<root>"]
    for u in urunler:
        g = u["imgs"][:8]
        satir += ["<item>", f"<stockCode>{u['sku']}</stockCode>", f"<label>{c(u['name'])}</label>", "<status>1</status>",
                  f"<brand>{c(u['brand'])}</brand>", f"<barcode>{u['barcode']}</barcode>",
                  f"<mainCategory>{c(u['_ana'])}</mainCategory>", f"<category>{c(u['_alt'])}</category>", "<subCategory></subCategory>",
                  f"<price1>{u['price']}</price1>", "<currencyAbbr>TL</currencyAbbr>", "<tax>20</tax>",
                  f"<stockAmount>{u['stock']}</stockAmount>", "<warranty>24</warranty>"]
        satir += [f"<picture{n}Path>{c(a)}</picture{n}Path>" for n, a in enumerate(g, 1)]
        satir += [f"<details>{c(aciklama(u['description']))}</details>", "</item>"]
    satir.append("</root>")
    os.makedirs(cikti, exist_ok=True)
    open(os.path.join(cikti, "pazaryeri_bikamera.xml"), "w", encoding="utf-8").write("\n".join(satir) + "\n")
    json.dump({"zaman": time.strftime("%Y-%m-%d %H:%M", time.gmtime(time.time() + 3 * 3600)), "bikamera_okundu": okundu, "supheli": supheli,
               "urunler": {u["sku"]: [u["price"], u["stock"]] for u in urunler}},
              open(os.path.join(cikti, "durum.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    degisen = sum(1 for u in urunler if (u["price"], u["stock"]) != eski[u["sku"]])
    print(f"{len(urunler)} ürün, stoklu {sum(u['stock'] != '0' for u in urunler)}, değişen {degisen}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
