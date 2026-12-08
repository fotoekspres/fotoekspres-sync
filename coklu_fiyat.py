#!/usr/bin/env python3
"""Çok kaynaklı fiyat ve stok (şimdilik Sigma).

Hangi ürünler: data/coklu_kaynak.csv (sku, model, klas, nova, ak, fotografium).
Her sütunda o firmadaki ürün sayfasının yolu yazar; boşsa o firma o ürünü satmıyor demektir.
Dört firmanın Sigma marka sayfaları (sadece stoktakiler) her çalışmada okunur.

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
import time

import rakip_fiyat as rf

KOK = os.path.dirname(os.path.abspath(__file__))
LISTE = os.path.join(KOK, "data", "coklu_kaynak.csv")
RAPOR = os.path.join(KOK, "rapor", "coklu_fiyat.txt")
IKINCI_MARJ = 1.03   # 2. en ucuz firma + %3
TEK_MARJ = 1.06      # tek firma + %6
ALT_SINIR = 0.5
STOK_VAR = "5"
KAYNAKLAR = {
    "klas": ("Klas", "https://www.klasfoto.com.tr/marka/sigma?stoktakiler=1", "ideasoft"),
    "nova": ("Nova", "https://www.novafotograf.com/marka/sigma?stoktakiler=1", "ideasoft"),
    "ak": ("Ak Elektronik", "https://www.akelektronik.com/marka/sigma-1?stoktakiler=1", "ideasoft"),
    "fotografium": ("Fotografium", "https://fotografium.com/sigma?stock=1", "tsoft"),
}


def uygula(sync, urunler, ozet):
    if not os.path.exists(LISTE):
        return
    satirlar = [r for r in csv.DictReader(open(LISTE, encoding="utf-8")) if (r.get("sku") or "").strip()]
    if not satirlar:
        return
    okunan = {}
    for kod, (ad, url, tip) in KAYNAKLAR.items():
        try:
            k = rf._ideasoft(sync, url) if tip == "ideasoft" else rf._tsoft(sync, url)
        except Exception as e:  # noqa: BLE001
            print(f"coklu_fiyat: {ad} hata {e}")
            k = None
        okunan[kod] = k or None
        print(f"coklu_fiyat: {ad} " + (f"{len(k)} ürün" if k else "okunamadı, bu turda hesaba katılmıyor"))
    sku_urun = {u["sku"]: u for u in urunler}
    rapor, degisen = [], 0
    okunamayan = [KAYNAKLAR[k][0] for k, v in okunan.items() if v is None]
    for r in satirlar:
        sku = r["sku"].strip()
        u = sku_urun.get(sku)
        if not u:
            rapor.append(f"{sku}: listede yok, atlandı")
            continue
        aday, notlar, okundu = [], [], False
        for kod, (ad, _, _) in KAYNAKLAR.items():
            hedef = (r.get(kod) or "").strip()
            if not hedef or okunan.get(kod) is None:
                continue
            okundu = True
            fiyat, stok = okunan[kod].get(rf.yol(hedef), (0.0, False))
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
            yeni, kural = (str(int(math.ceil(f * TEK_MARJ))), STOK_VAR), f"tek firma ({ad}) + %6"
        else:
            ad, f = saticilar[1]
            yeni, kural = (str(int(math.ceil(f * IKINCI_MARJ))), STOK_VAR), f"2. ucuz ({ad}) + %3"
        if yeni != eski:
            degisen += 1
            u["price"], u["stock"] = yeni
        sira = ", ".join(f"{a} {f:.0f}" for a, f in saticilar) or "-"
        rapor.append(f"{sku} {r.get('model', '')}: {eski[0]} -> {yeni[0]} (stok {yeni[1]}) | {kural} | {sira}"
                     + (f" | {'; '.join(notlar)}" if notlar else ""))
    ozet.append(f"ÇOK KAYNAKLI FİYAT (Sigma): {len(satirlar)} ürün, değişen {degisen}"
                + (f", okunamayan firma: {', '.join(okunamayan)}" if okunamayan else ""))
    os.makedirs(os.path.dirname(RAPOR), exist_ok=True)
    with open(RAPOR, "w", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M UTC\n", time.gmtime()) + "\n".join(rapor) + "\n")
