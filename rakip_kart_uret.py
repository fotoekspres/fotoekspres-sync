#!/usr/bin/env python3
"""Rakiplerde olup sitede olmayan hafıza kartı / okuyucu / SSD ürünleri -> Foto Ekspres ürün dosyası.

Liste: data/rakip_kart_liste.csv (sku, model, ad, marka, kategori, nova, ak, fotografium).
Ürün adları listede elle yazılmıştır (Akakçe ile uyumlu). Görseller ve teknik bilgiler kaynak ürün
sayfalarından alınır; açıklama Foto Ekspres şablonuyla sıfırdan yazılır (kaynak metin kopyalanmaz,
rakip firma adları hiçbir alanda geçmez).

Fiyat ve stok (rakip_fiyat.py ile aynı kural): stokta olan satıcılar sıralanır;
  fiyat = 2. ucuz satıcı - 1 TL, ama en ucuz x 1,06'nın altına inmez; tek satıcı varsa o fiyat x 1,06.
Kategori: ürünün eklendiği gün en ucuz olduğu firma (NOVA KART / AK KART / FOTOGRAFIUM KART), geçici.

Onay akışı (sync.py her çalışmada çağırır):
  data/rakip_kart_onay.txt YOKSA : data/taslak/rakip_kart.xml + data/taslak/rakip_kart_liste.csv (önizleme;
                                   önizlemeyi yenilemek için data/taslak/rakip_kart.xml silinir)
  data/rakip_kart_onay.txt VARSA : data/yeni/rakip_kart.xml + data/yeni/rakip_kart_rakip.csv bir kez üretilir
"""
import csv
import html
import math
import os
import re
import sys
import time
import xml.etree.ElementTree as ET

import klas_kart_uret as kk
import rakip_fiyat as rf

KOK = os.path.dirname(os.path.abspath(__file__))
LISTE = os.path.join(KOK, "data", "rakip_kart_liste.csv")
ONAY = os.path.join(KOK, "data", "rakip_kart_onay.txt")
TASLAK = os.path.join(KOK, "data", "taslak", "rakip_kart.xml")
TASLAK_LISTE = os.path.join(KOK, "data", "taslak", "rakip_kart_liste.csv")
CIKTI = os.path.join(KOK, "data", "yeni", "rakip_kart.xml")
RAKIP_CSV = os.path.join(KOK, "data", "yeni", "rakip_kart_rakip.csv")
SITELER = ("nova", "ak", "fotografium")
SITE_AD = {"nova": "Nova", "ak": "Ak Elektronik", "fotografium": "Fotografium"}
GORSEL_SIRA = ("fotografium", "ak", "nova")  # görsel önceliği (Nova'da yanlış görselli ürünler görüldü)
# Hiçbir alanda geçmemesi gereken firma adları / ifadeler
IZ = re.compile(r"(?i)nova\s*fotoğraf|novafotograf|\bnova\b|ak\s*elektronik|akelektronik|fotografium|klas\s*foto|"
                r"klasfoto|\bklas\b|fotoçarşı|fotocarsi|fotokolik|erdijital|ürün uzmanı|yetkili satıcı")
AKSESUAR = re.compile(r"(?i)kutu|kılıf|cüzdan|muhafaza|tutucu|\bhub\b|dock|transfer kiti|dahili ssd")


def tur(ad):
    if re.search(r"(?i)okuyucu|reader", ad):
        return "okuyucu"
    if AKSESUAR.search(ad):
        return "aksesuar"
    return kk.tur(ad)


def ean_gecerli(s):
    if not re.fullmatch(r"\d{12,13}", s or ""):
        return False
    d = [int(c) for c in s.zfill(13)]
    return (10 - sum(x * (3 if i % 2 else 1) for i, x in enumerate(d[:12])) % 10) % 10 == d[12]


def bolge(h, site):
    """Ürün açıklama bölgesinin düz metni (bilgi çıkarmak için; metin kopyalanmaz)."""
    if site == "fotografium":
        i = h.find("Öne Çıkan Özellikler")
        j = h.find("Müşteri Yorumları", i + 1)
        parca = h[i:j] if i >= 0 else ""
        d = re.search(r'data-toggle="product-description"[^>]*>(.*?)</div>\s*</div>', h, re.S)
        return kk.temiz(parca + " " + (d.group(1) if d else ""))
    i = h.find('data-tab-content="1"')
    j = h.find('data-tab-content="2"', i + 1)
    return kk.temiz(h[i:j]) if i >= 0 else ""


def hizlar(metin):
    """Okuma/yazma hızları: 'Okuma hızı: 170 MB/s' ve '3700 MB/sn'ye varan okuma' kalıpları; her biri için en yüksek değer."""
    aday = {"okuma": [], "yazma": []}
    tur_ = lambda k: "okuma" if re.match(r"(?i)okuma|read", k) else "yazma"
    for m in re.finditer(r"(?i)(okuma|yazma|read|write)[^:0-9.\n]{0,30}:\s*(?:up to\s*)?(\d{2,5})\s*MB", metin):
        aday[tur_(m.group(1))].append((m.start(2), int(m.group(2))))
    kullanilan = {p for v in aday.values() for p, _ in v}
    for m in re.finditer(r"(\d{2,5})\s*MB/?\s*s", metin):
        if m.start(1) in kullanilan:
            continue
        sonra = re.match(r"[^0-9]{0,40}?\b(okuma|yazma|read|write)", metin[m.end():], re.I)
        ara = metin[m.end():m.end() + sonra.start(1)] if sonra else ""
        if sonra and not re.search(r"(?i)okuma|yazma|read|write|[,;]|\. |\b(ve|and|ile)\b", ara):
            aday[tur_(sonra.group(1))].append((m.start(1), int(m.group(1))))
            continue
        once = re.search(r"(?i)(okuma|yazma|read|write)[^0-9]{0,25}$", metin[max(0, m.start() - 40):m.start()])
        if once:
            aday[tur_(once.group(1))].append((m.start(1), int(m.group(1))))
    sonuc = {k: max(x for _, x in v if 10 <= x <= 15000) for k, v in aday.items() if any(10 <= x <= 15000 for _, x in v)}
    if "okuma" in sonuc and sonuc.get("yazma", 0) > sonuc["okuma"]:
        sonuc.pop("yazma")
    return sonuc


def gorseller(h, site):
    if site == "fotografium":
        og = re.search(r"""property=['"]og:image['"][^>]+content=['"]([^'"]+)""", h)
        if not og:
            return []
        dosya = og.group(1).rsplit("/", 1)[-1]
        taban = re.sub(r"-\d+-\d+-[A-Z]\.\w+$", "", dosya)
        bulunan = re.findall(r"https?://fotografium\.com/" + re.escape(taban) + r"-(\d+)-\d+-O\.(?:jpe?g|png|webp)", h)
        tam = {}
        for m in re.finditer(r"https?://fotografium\.com/" + re.escape(taban) + r"-(\d+)-\d+-O\.(?:jpe?g|png|webp)", h):
            tam.setdefault(int(m.group(1)), m.group(0))
        return [tam[k] for k in sorted(tam)][:8] or [og.group(1)]
    kok = "https://www.novafotograf.com" if site == "nova" else "https://www.akelektronik.com"
    blok = re.search(r'id="product-thumb-image".*?</div>\s*</div>\s*</div>', h, re.S)
    imgs = re.findall(r'data-zoom-image="([^"]+)"', blok.group(0) if blok else "")
    if not imgs:
        p = re.search(r'id="primary-image"[^>]*src="([^"]+)"|src="([^"]+)"[^>]*id="primary-image"', h)
        imgs = [p.group(1) or p.group(2)] if p else []
    out = []
    for u in imgs:
        u = html.unescape(u).split("?")[0]
        u = "https:" + u if u.startswith("//") else (kok + u if u.startswith("/") else u)
        if u not in out:
            out.append(u)
    return out[:8]


def barkod(h, site):
    t = kk.temiz(h)
    m = re.search(r"Barkod:?\s*(\d{12,13})\b", t) if site == "fotografium" else re.search(r"Stok Kodu\s*(\d{12,13})\b", t)
    return m.group(1) if m and ean_gecerli(m.group(1)) else ""


def gorsel_suphe(imgs, ad):
    """Görsel dosya adı ürünle ilgisiz görünüyorsa uyarı (Nova'da başka ürünün görseli görüldü)."""
    if not imgs:
        return "görsel yok"
    dosya = kk.kucuk(imgs[0].rsplit("/", 1)[-1])
    kelimeler = re.findall(r"[a-z]{3,}", dosya)
    if not kelimeler:
        return ""
    adk = kk.kucuk(ad)
    marka = adk.split()[0]
    if marka not in dosya and not any(k in adk for k in kelimeler if k not in ("min", "jpg", "jpeg", "png", "webp", "img")):
        return "görsel başka ürüne ait olabilir"
    return ""


def fiyatla(teklifler):
    """teklifler: [(site, fiyat)] stokta olanlar."""
    t = sorted(teklifler, key=lambda x: x[1])
    if not t:
        return None, "0"
    if len(t) == 1:
        return int(math.ceil(t[0][1] * rf.TABAN)), "5"
    return max(int(math.floor(t[1][1])) - 1, int(math.ceil(t[0][1] * rf.TABAN))), "5"


def uret(sync, hedef_xml, hedef_csv, onizleme):
    satirlar = list(csv.DictReader(open(LISTE, encoding="utf-8")))
    listeler = {}
    for kod, (ad, url, tip) in rf.KAYNAKLAR.items():
        listeler[kod] = rf._ideasoft(sync, url) if tip == "ideasoft" else rf._tsoft(sync, url)
        if not listeler[kod]:
            print(f"rakip_kart: {ad} listesi okunamadı, üretim ertelendi")
            return None
    urunler = []
    for r in satirlar:
        ad = r["ad"].strip()
        teklifler, sayfalar = [], {}
        for s in SITELER:
            u = (r.get(s) or "").strip()
            if not u:
                continue
            f, stok = listeler[s].get(rf.yol(u), (0.0, False))
            if stok and f > 0:
                teklifler.append((s, f))
            h = sync.getir(u)
            time.sleep(0.6)
            if h:
                sayfalar[s] = h
        fiyat, stok = fiyatla(teklifler)
        imgs, kaynak_gorsel = [], ""
        for s in GORSEL_SIRA:
            if s in sayfalar:
                imgs = gorseller(sayfalar[s], s)
                if imgs:
                    kaynak_gorsel = s
                    break
        bilgi = {}
        bark = ""
        for s, h in sayfalar.items():
            for k, v in hizlar(bolge(h, s)).items():
                bilgi.setdefault(k, v)
            bark = bark or barkod(h, s)
        t = tur(ad)
        ust = {"microsd": 350, "sd": 350, "cfast": 600, "cfa": 2000, "cfb": 4000}.get(t, 8000)
        bilgi = {k: v for k, v in bilgi.items() if v <= ust and t != "aksesuar"}
        tablo = [(f"{'Okuma' if k == 'okuma' else 'Yazma'} hızı", f"{v} MB/s") for k, v in bilgi.items()]
        b = kk.bilgiler(ad, tablo)
        aciklama = kk.aciklama(ad, r["sku"], t, b, tablo, r["marka"])
        uyari = []
        if IZ.search(ad) or IZ.search(aciklama):
            aciklama = IZ.sub("", aciklama)
            uyari.append("açıklamada firma adı vardı, silindi")
        if fiyat is None:
            uyari.append("şu an hiçbir satıcıda stokta yok")
        if kaynak_gorsel == "nova" or not imgs:
            gs = gorsel_suphe(imgs, ad)
            if gs:
                uyari.append(gs)
        urunler.append(dict(id="", name=ad, brand=r["marka"], sku=r["sku"], barcode=bark,
                            price=str(fiyat or 0), currency="TRY", stock=stok,
                            availability="https://schema.org/InStock" if stok != "0" else "https://schema.org/OutOfStock",
                            category=r["kategori"], description=aciklama, status="in_stock", imgs=imgs,
                            _r=r, _tek=teklifler, _gk=kaynak_gorsel, _tur=t, _uyari="; ".join(uyari)))
        print(f"rakip_kart: {r['sku']} {ad} -> {fiyat} ({len(imgs)} görsel)")
    os.makedirs(os.path.dirname(hedef_xml), exist_ok=True)
    satir = ['<?xml version="1.0" encoding="UTF-8"?>', "<products>"]
    for u in urunler:
        satir.append(" <product>")
        for a in kk.ALANLAR:
            satir.append(f"  <{a}>{kk.cdata(u[a])}</{a}>" if u[a] != "" else f"  <{a}/>")
        for i, g in enumerate(u["imgs"], 1):
            satir.append(f"  <image{i}>{kk.cdata(g)}</image{i}>")
        satir.append(" </product>")
    satir.append("</products>")
    metin = "\n".join(satir) + "\n"
    ET.fromstring(metin.encode("utf-8"))
    open(hedef_xml, "w", encoding="utf-8").write(metin)
    with open(hedef_csv, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if onizleme:
            w.writerow(["sku", "ad", "marka", "kategori", "tur", "nova", "ak", "fotografium", "satis_fiyati", "stok",
                        "gorsel_sayisi", "gorsel_kaynagi", "barkod", "aciklama_uzunlugu", "uyari"])
            for u in urunler:
                tek = dict(u["_tek"])
                w.writerow([u["sku"], u["name"], u["brand"], u["category"], u["_tur"]]
                           + [f"{tek[s]:.0f}" if s in tek else "" for s in SITELER]
                           + [u["price"], u["stock"], len(u["imgs"]), SITE_AD.get(u["_gk"], ""), u["barcode"],
                              len(re.sub(r"<[^>]+>", "", u["description"])), u["_uyari"]])
        else:
            w.writerow(["sku", "model", "nova", "ak", "fotografium"])
            for u in urunler:
                r = u["_r"]
                w.writerow([u["sku"], r["model"], r.get("nova", ""), r.get("ak", ""), r.get("fotografium", "")])
    print(f"rakip_kart: {len(urunler)} ürün -> {hedef_xml}")
    return urunler


def calistir(sync):
    if not os.path.exists(LISTE):
        return
    if os.path.exists(ONAY):
        if not os.path.exists(CIKTI):
            uret(sync, CIKTI, RAKIP_CSV, onizleme=False)
    elif not os.path.exists(TASLAK):
        uret(sync, TASLAK, TASLAK_LISTE, onizleme=True)


if __name__ == "__main__":
    import sync as _sync
    calistir(_sync)
    sys.exit(0)
