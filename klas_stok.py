#!/usr/bin/env python3
"""DJI / Sony / Canon stok-fiyat Excel'i (İdeaSoft Excel-Platinium için).

Kaynak: arkadaşın site-sync-feed XML'leri (Klas verisi). Takip edilen ürünler
data/klas_kontrol.csv'de (sku, ad, marka); XML'deki <id>, stok kodunun numarasıdır
(id 12972 -> FE-DJI-12972).

Çıktılar:
  feed/klas_stok.xls     : Excel-Platinium'un çektiği dosya (sadece Stok + Fiyat adımı!)
  data/klas_onceki.csv   : bir önceki çalışmanın fiyat/stokları (karşılaştırma için)
  rapor/klas_stok.txt    : ne değişti, hangi ürünler dikkat istiyor

Kurallar:
  fiyat (KDV dahil) = XML fiyatı x (1 + marj/100), tam TL'ye yuvarlanır;
  Excel'e KDV hariç (/1.2) yazılır. Stok: XML'de >0 ise 5, değilse 0.
  Bir XML alınamaz / bozuk gelirse hiçbir dosya değiştirilmez.
"""
import csv
import os
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from decimal import Decimal, ROUND_HALF_UP

KOK = os.path.dirname(os.path.abspath(__file__))
URUNLER = os.path.join(KOK, "data", "klas_kontrol.csv")  # sku,ad,marka: takip edilen ürünler
ONCEKI = os.path.join(KOK, "data", "klas_onceki.csv")
CIKTI = os.path.join(KOK, "feed", "klas_stok.xls")
RAPOR = os.path.join(KOK, "rapor", "klas_stok.txt")

# stok kodu ön eki: (XML adresi, marj %)  -- marj değişecekse sadece burası değişir
KAYNAK = {
    "DJI": ("https://flymileturkiye.xyz/site-sync-feed/3.xml", 8.0),
    "CNN": ("https://flymileturkiye.xyz/site-sync-feed/4.xml", 4.5),
    "SNY": ("https://flymileturkiye.xyz/site-sync-feed/5.xml", 4.5),
}
KDV = 20
STOK_VAR = 5
UYARI_ORAN = 0.30  # bir günde %30'dan fazla fiyat değişimi raporda işaretlenir
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"

BASLIK = ("stockCode label status brand brandId brandDistCode barcode mainCategory mainCategoryDistCode "
          "category categoryDistCode subCategory subCategoryDistCode rootProductStockCode buyingPrice "
          "price1 price2 price3 price4 price5 tax currencyAbbr stockAmount stockType warranty "
          "picture1Path picture2Path picture3Path picture4Path dm3 details rebate rebateType").split() + \
    [f"variant{t}{i}" for i in range(1, 6) for t in ("Name", "Value")]


def getir(url, deneme=4):
    for i in range(deneme):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            print(f"klas_stok: {url} alınamadı ({e})")
            time.sleep(10 * (i + 1))
    return None


def xml_oku(veri):
    """{id: (fiyat, stok_var_mi)}"""
    kok = ET.fromstring(veri)
    sonuc = {}
    for p in kok.iter("product"):
        pid = (p.findtext("id") or "").strip()
        if not pid:
            continue
        try:
            fiyat = float((p.findtext("price") or "0").strip() or 0)
        except ValueError:
            fiyat = 0.0
        try:
            stok = float((p.findtext("stock") or "0").strip() or 0)
        except ValueError:
            stok = 0.0
        sonuc[pid] = (fiyat, stok > 0)
    return sonuc


def tl(x):
    return int(Decimal(str(x)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def excel_yaz(satirlar, yol):
    import xlwt  # iş akışında pip ile kurulur
    wb = xlwt.Workbook(encoding="utf-8")
    ws = wb.add_sheet("Worksheet")
    for c, b in enumerate(BASLIK):
        ws.write(0, c, b)
    for r, s in enumerate(satirlar, 1):
        for c, b in enumerate(BASLIK):
            v = s.get(b, "")
            if v != "":
                ws.write(r, c, v)
    tmp = yol + ".tmp"
    wb.save(tmp)
    os.replace(tmp, yol)


def calistir():
    urunler = list(csv.DictReader(open(URUNLER, encoding="utf-8")))
    veriler = {}
    for onek, (url, _) in KAYNAK.items():
        ham = getir(url)
        try:
            veriler[onek] = xml_oku(ham) if ham else None
        except ET.ParseError as e:
            print(f"klas_stok: {url} bozuk ({e})")
            veriler[onek] = None
        if not veriler[onek] or len(veriler[onek]) < 50:
            mesaj = (time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
                     + f"\nHATA: {onek} XML'i alınamadı veya eksik geldi ({url}).\n"
                     "feed/klas_stok.xls DEĞİŞTİRİLMEDİ, dünkü dosya geçerli. Bugün Excel-Platinium'u çekmenize gerek yok.\n")
            os.makedirs(os.path.dirname(RAPOR), exist_ok=True)
            open(RAPOR, "w", encoding="utf-8").write(mesaj)
            print(mesaj)
            return 0

    onceki = {}
    if os.path.exists(ONCEKI):
        onceki = {r["sku"]: (int(r["fiyat"]), int(r["stok"])) for r in csv.DictReader(open(ONCEKI, encoding="utf-8"))}

    satirlar, yeni, degisen, uyari, kayip = [], [], [], [], []
    for u in urunler:
        sku = u["sku"]
        onek, no = sku.split("-")[1], sku.split("-")[-1]
        _, marj = KAYNAK[onek]
        x = veriler[onek].get(no)
        if x is None:  # XML'den kaybolmuş: stok 0, eski fiyat korunur
            fiyat = onceki.get(sku, (0, 0))[0]
            stok = 0
            kayip.append(f"{sku} {u['ad']}")
        else:
            fiyat = tl(x[0] * (1 + marj / 100))
            stok = STOK_VAR if x[1] else 0
            if fiyat <= 0:
                fiyat = onceki.get(sku, (0, 0))[0]
                stok = 0
                uyari.append(f"{sku} {u['ad']}: XML fiyatı 0 geldi, stok 0 yapıldı, eski fiyat korundu")
        if fiyat <= 0:
            continue  # fiyatı hiç bilinmeyen ürün Excel'e yazılmaz
        yeni.append((sku, fiyat, stok))
        eski = onceki.get(sku)
        if eski and eski != (fiyat, stok):
            degisen.append(f"{sku} {u['ad'][:50]}: fiyat {eski[0]} -> {fiyat}, stok {eski[1]} -> {stok}")
            if eski[0] and abs(fiyat / eski[0] - 1) > UYARI_ORAN:
                uyari.append(f"{sku} {u['ad']}: fiyat {eski[0]} -> {fiyat} (%{(fiyat / eski[0] - 1) * 100:+.0f}) KONTROL EDİN")
        haric = round(fiyat / (1 + KDV / 100), 2)
        satirlar.append({"stockCode": sku, "label": u["ad"], "brand": u["marka"],
                         "buyingPrice": haric, "price1": haric, "price2": 0, "price3": 0, "price4": 0, "price5": 0,
                         "tax": KDV, "currencyAbbr": "TL", "stockAmount": stok, "stockType": "Adet",
                         "rebate": 0, "rebateType": 1})

    os.makedirs(os.path.dirname(CIKTI), exist_ok=True)
    excel_yaz(satirlar, CIKTI)
    with open(ONCEKI, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["sku", "fiyat", "stok"])
        w.writerows(yeni)

    stokta = sum(1 for _, _, s in yeni if s)
    rapor = [time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()),
             f"Excel hazır: feed/klas_stok.xls — {len(satirlar)} ürün ({stokta} stokta, {len(satirlar) - stokta} stok 0)",
             "Marjlar: " + ", ".join(f"{k} %{v[1]:g}" for k, v in KAYNAK.items()),
             f"Dünden bu yana değişen: {len(degisen)} ürün"]
    if uyari:
        rapor += ["", "DİKKAT:"] + uyari
    if kayip:
        rapor += ["", "XML'de bulunamayan (stok 0 yazıldı):"] + kayip
    if degisen:
        rapor += ["", "Değişenler:"] + degisen
    os.makedirs(os.path.dirname(RAPOR), exist_ok=True)
    open(RAPOR, "w", encoding="utf-8").write("\n".join(rapor) + "\n")
    print("\n".join(rapor[:6]))
    return 0


if __name__ == "__main__":
    sys.exit(calistir())
