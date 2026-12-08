"""Pazaryeri (3E Commerce paneli, "fotokolik" XML kaynağı) için Telesin + K&F Concept + PULUZ dosyası.

Panel bu kaynağı eski Fotokolik XML'inin yapısıyla tanıyor (ürün = UrunKartiID, varyant = VaryasyonID/StokKodu/Barkod).
Bu program o yapıya HİÇ dokunmadan yeni Fotokolik XML'ine göre bir dosya üretir: feed/pazaryeri_telesin.xml

Kurallar
- Eski XML'deki her ürün (pazaryerinde görünürlük almış ilanlar) olduğu gibi kopyalanır: UrunKartiID, ad, açıklama,
  görseller, kategori, VaryasyonID, StokKodu, Barkod DEĞİŞMEZ. Sadece StokAdedi ve SatisFiyati yeni XML'den gelir.
- Eski ürün yeni XML'de yoksa: StokAdedi 0 (ilan kapanır, silinmez).
- Yeni XML'de olup eski XML'de olmayan ürünler yeni ürün olarak eklenir (UrunKartiID = sitedeki stok kodu, FE-...).
- Eşleştirme sırası: data/pazaryeri_ayar.csv'deki ESLE satırı > stok kodu > tekil barkod.
- data/pazaryeri_ayar.csv'de HARIC olan kodlar ve toplu (varyantları birleştirilmiş) ürünler yeni ürün olarak eklenmez.
- Kaynaklardan biri okunamazsa ya da yeni XML şüpheli derecede küçükse dosya bu turda DEĞİŞTİRİLMEZ.

Eski XML her çalışmada indirilir ve data/ham/fotokolik_eski.xml olarak saklanır; adres kapanırsa saklanan kopya kullanılır.
Yeni XML'i sync.py data/ham/fotokolik.xml olarak indirir.
"""
import csv
import os
import re
import sys
import urllib.request

KOK = os.path.dirname(os.path.abspath(__file__))
ESKI_URL = "https://www.fotokolik.com/TicimaxCustomXml/0D8B93D6E3D44B02BAF9C63BF1BF5EDA/"
YENI_URL = "https://www.fotokolik.com/TicimaxCustomXml/CE5D163096324076BD6F0A97349C1710/"
ESKI_YOL = os.path.join(KOK, "data", "ham", "fotokolik_eski.xml")
YENI_YOL = os.path.join(KOK, "data", "ham", "fotokolik.xml")
AYAR = os.path.join(KOK, "data", "pazaryeri_ayar.csv")
KAYNAK = os.path.join(KOK, "data", "kaynak.csv")
SITE_FEED = os.path.join(KOK, "feed", "fotoekspres.xml")
CIKTI = os.path.join(KOK, "feed", "pazaryeri_telesin.xml")
RAPOR_CSV = os.path.join(KOK, "rapor", "pazaryeri.csv")
RAPOR_TXT = os.path.join(KOK, "rapor", "pazaryeri.txt")
GRUPLAR = ("FOTOKOLİK TELESİN", "FOTOKOLİK K&F", "FOTOKOLİK PULUZ")
MIN_YENI = 200          # yeni XML'de bundan az ürün varsa dosya güncellenmez
VARSAYILAN_KAT = ("163", "Bağlantı Aparatları ve Aksesuarları", "AKSESUARLAR/Bağlantı Aparatları ve Aksesuarları")
NL = "\r\n"


def getir(url):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (fotoekspres-sync)"})
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.read().decode("utf-8-sig", errors="replace")
    except Exception as e:  # noqa: BLE001
        print(f"indirilemedi: {url} ({e})")
        return None


def maskele(h):
    """CDATA içeriğini aynı uzunlukta boşlukla örter: etiket aramaları açıklama HTML'ine takılmasın."""
    return re.sub(r"<!\[CDATA\[.*?\]\]>", lambda m: " " * len(m.group(0)), h, flags=re.S)


def bloklar(h):
    """(başlangıç, bitiş) konumlarıyla <Urun>...</Urun> blokları (Markalar içindeki <Marka> karışmaz)."""
    m = maskele(h)
    return [(a.start(), a.end()) for a in re.finditer(r"<Urun>.*?</Urun>", m, re.S)]


def alan(blok, ad):
    """Ham iç metin (kaçışlar olduğu gibi). Açıklama gibi CDATA alanları için de çalışır."""
    m = re.search(rf"<{ad}>(.*?)</{ad}>", blok, re.S)
    if not m:
        return ""
    return m.group(1)


def duz(s):
    s = re.sub(r"^<!\[CDATA\[(.*)\]\]>$", r"\1", s.strip(), flags=re.S)
    return s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"').replace("&apos;", "'").strip()


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def U(s):
    return duz(s).upper()


def N(b):
    return duz(b).lstrip("0")


def kelimeler(s):
    s = duz(s).lower().replace("ı", "i").replace("İ", "i")
    s = re.sub(r"telesin|k&f concept|kf concept|puluz|için|uyumlu", " ", s)
    return {w for w in re.split(r"[^a-z0-9çğöşü.]+", s) if len(w) > 1}


def benzerlik(a, b):
    return len(a & b) / max(1, len(a | b))


def ayar_oku():
    esle, haric, notlar = {}, set(), {}
    if os.path.exists(AYAR):
        for r in csv.DictReader(open(AYAR, encoding="utf-8")):
            kod = (r.get("kod") or "").strip().upper()
            if not kod:
                continue
            islem = (r.get("islem") or "").strip().upper()
            if islem == "ESLE" and (r.get("hedef") or "").strip():
                esle[kod] = r["hedef"].strip()
            elif islem == "HARIC":
                haric.add(kod)
            notlar[kod] = (r.get("not") or "").strip()
    return esle, haric, notlar


def site_bilgisi():
    """Fotokolik stok kodu -> (site stok kodu, site barkodu). kaynak.csv: sku,https://www.fotokolik.com/xml/<StokKodu>"""
    sku_kod = {}
    if os.path.exists(KAYNAK):
        for r in csv.DictReader(open(KAYNAK, encoding="utf-8")):
            u = r.get("url") or ""
            if "fotokolik.com/xml/" in u:
                sku_kod[r["sku"].strip()] = urllib.request.unquote(u.rsplit("/", 1)[1]).strip().upper()
    barkod = {}
    if os.path.exists(SITE_FEED):
        h = open(SITE_FEED, encoding="utf-8").read()
        for p in re.findall(r"<product>.*?</product>", h, re.S):
            if duz(alan(p, "category")) in GRUPLAR:
                barkod[duz(alan(p, "sku"))] = duz(alan(p, "barcode"))
    return {kod: (sku, barkod.get(sku, "")) for sku, kod in sku_kod.items() if sku in barkod}


def main():
    eski = getir(ESKI_URL)
    if eski and "<UrunKartiID>" in eski and len(bloklar(eski)) > 50:
        os.makedirs(os.path.dirname(ESKI_YOL), exist_ok=True)
        with open(ESKI_YOL, "w", encoding="utf-8", newline="") as f:
            f.write(eski)
    elif os.path.exists(ESKI_YOL):
        print("eski XML okunamadı, saklanan kopya kullanılıyor")
        eski = open(ESKI_YOL, encoding="utf-8").read()
    else:
        print("HATA: eski XML yok, dosya güncellenmedi")
        return 1
    yeni = open(YENI_YOL, encoding="utf-8-sig").read() if os.path.exists(YENI_YOL) else getir(YENI_URL)
    if not yeni:
        print("HATA: yeni XML yok, dosya güncellenmedi")
        return 1

    eski_b = [eski[a:b] for a, b in bloklar(eski)]
    yeni_b = [yeni[a:b] for a, b in bloklar(yeni)]
    if len(yeni_b) < MIN_YENI:
        print(f"HATA: yeni XML'de sadece {len(yeni_b)} ürün var (en az {MIN_YENI}), dosya güncellenmedi")
        return 1

    esle, haric, notlar = ayar_oku()
    site = site_bilgisi()

    Y = []
    for b in yeni_b:
        Y.append(dict(blok=b, kod=U(alan(b, "StokKodu")), barkod=duz(alan(b, "Barkod")), adet=duz(alan(b, "StokAdedi")) or "0",
                      fiyat=duz(alan(b, "SatisFiyati")) or "0", ad=duz(alan(b, "UrunAdi")), marka=duz(alan(b, "Marka")), sahip=None))
    y_kod, y_bar = {}, {}
    for y in Y:
        y_kod.setdefault(y["kod"], y)
        if N(y["barkod"]):
            y_bar.setdefault(N(y["barkod"]), []).append(y)
    elle = {hedef: kod for kod, hedef in esle.items()}  # eski UrunKartiID -> yeni stok kodu

    satirlar, rapor = [], []
    E = []
    eski_kodlar = {U(alan(b, "StokKodu")) for b in eski_b}
    for b in eski_b:
        e = dict(blok=b, id=duz(alan(b, "UrunKartiID")), kod=U(alan(b, "StokKodu")), barkod=duz(alan(b, "Barkod")),
                 ad=duz(alan(b, "UrunAdi")), eski_adet=duz(alan(b, "StokAdedi")))
        y, nasil = None, ""
        if e["id"] in elle and elle[e["id"]] in y_kod:
            y, nasil = y_kod[elle[e["id"]]], "elle"
        elif e["kod"] in y_kod:
            y, nasil = y_kod[e["kod"]], "stok kodu"
        elif N(e["barkod"]) and len(y_bar.get(N(e["barkod"]), [])) == 1 and y_bar[N(e["barkod"])][0]["kod"] not in eski_kodlar:
            y, nasil = y_bar[N(e["barkod"])][0], "barkod"
        e["y"], e["nasil"] = y, nasil
        E.append(e)
    for e in E:
        if e["y"]:
            e["y"]["sahip"] = e["id"]

    # 1) Eski ürünler: yapı aynen, sadece stok ve fiyat
    for e in E:
        b = e["blok"]
        k = b.rfind("<UrunSecenek>")
        bas, son = b[:k], b[k:]
        if e["y"]:
            adet, fiyat = e["y"]["adet"], e["y"]["fiyat"]
            son = re.sub(r"<StokAdedi>.*?</StokAdedi>", f"<StokAdedi>{adet}</StokAdedi>", son, count=1, flags=re.S)
            son = re.sub(r"<SatisFiyati>.*?</SatisFiyati>", f"<SatisFiyati>{fiyat}</SatisFiyati>", son, count=1, flags=re.S)
            durum = "GÜNCELLENDİ"
        else:
            adet, fiyat = "0", duz(alan(son, "SatisFiyati"))
            son = re.sub(r"<StokAdedi>.*?</StokAdedi>", "<StokAdedi>0</StokAdedi>", son, count=1, flags=re.S)
            durum = "STOK 0 (yeni XML'de yok)"
        satirlar.append(bas + son)
        rapor.append([durum, e["id"], duz(alan(b, "StokKodu")), e["barkod"], e["eski_adet"], adet, fiyat,
                      e["y"]["kod"] if e["y"] else "", e["nasil"], e["ad"]])

    # 2) Yeni ürünler
    eski_kel = [(kelimeler(e["ad"]), e["blok"]) for e in E]
    tum_kod = [y["kod"] for y in Y]
    for y in Y:
        if y["sahip"]:
            continue
        kod = y["kod"]
        toplu = not N(y["barkod"]) and ("/" in kod or any(k != kod and k.startswith(kod) for k in tum_kod))
        if kod in haric or toplu:
            rapor.append(["EKLENMEDİ: " + (notlar.get(kod) or "toplu ürün (varyantları ayrıca var)"), "", kod, y["barkod"], "",
                          y["adet"], y["fiyat"], "", "", y["ad"]])
            continue
        sku, site_barkod = site.get(kod, ("", ""))
        urun_id = sku or "FEP-" + re.sub(r"[^A-Z0-9.-]", "-", kod)
        barkod = y["barkod"] or site_barkod or urun_id + "-F1"
        t = kelimeler(y["ad"])
        en, eb = 0.0, None
        for k, b in eski_kel:
            s = benzerlik(t, k)
            if s > en:
                en, eb = s, b
        if eb is not None and en >= 0.2:
            kat = (alan(eb, "KategoriID"), alan(eb, "Kategori"), alan(eb, "KategoriTree"))
        else:
            kat = (VARSAYILAN_KAT[0], esc(VARSAYILAN_KAT[1]), esc(VARSAYILAN_KAT[2]))
        b = y["blok"]
        resimler = re.findall(r"<Resim>.*?</Resim>", b, re.S)
        g = "      "
        parca = ["<Urun>",
                 f"{g}<UrunKartiID>{esc(urun_id)}</UrunKartiID>",
                 f"{g}<UrunAdi>{alan(b, 'UrunAdi').strip()}</UrunAdi>",
                 f"{g}<Aciklama>{alan(b, 'Aciklama')}</Aciklama>",
                 f"{g}<Marka>{alan(b, 'Marka').strip()}</Marka>",
                 f"{g}<SatisBirimi>{(alan(b, 'SatisBirimi').strip() or 'ADET').upper()}</SatisBirimi>",
                 f"{g}<KategoriID>{kat[0]}</KategoriID>",
                 f"{g}<Kategori>{kat[1]}</Kategori>",
                 f"{g}<KategoriTree>{kat[2]}</KategoriTree>",
                 f"{g}<UrunUrl>{alan(b, 'UrunUrl').strip()}</UrunUrl>",
                 f"{g}<Resimler>"] + [f"{g}  {r}" for r in resimler] + [
                 f"{g}</Resimler>",
                 f"{g}<UrunSecenek>",
                 f"{g}  <Secenek>",
                 f"{g}    <VaryasyonID>{esc(urun_id)}</VaryasyonID>",
                 f"{g}    <StokKodu>{esc(kod)}</StokKodu>",
                 f"{g}    <Barkod>{esc(barkod)}</Barkod>",
                 f"{g}    <StokAdedi>{y['adet']}</StokAdedi>",
                 f"{g}    <AlisFiyati>0.00</AlisFiyati>",
                 f"{g}    <SatisFiyati>{y['fiyat']}</SatisFiyati>",
                 f"{g}    <KDVDahil>{alan(b, 'KDVDahil').strip() or 'true'}</KDVDahil>",
                 f"{g}    <KdvOrani>{alan(b, 'KdvOrani').strip() or '20'}</KdvOrani>",
                 f"{g}    <ParaBirimi>TL</ParaBirimi>",
                 f"{g}    <ParaBirimiKodu>TRY</ParaBirimiKodu>",
                 f"{g}    <Desi>0</Desi>",
                 f"{g}    <EkSecenekOzellik />",
                 f"{g}  </Secenek>",
                 f"{g}</UrunSecenek>",
                 f"{g}<TeknikDetaylar />",
                 "    </Urun>"]
        satirlar.append(NL.join(parca))
        rapor.append(["YENİ ÜRÜN", urun_id, kod, barkod, "", y["adet"], y["fiyat"], "", "", y["ad"]])

    # Dosya: eski XML'in başı ve sonu (Markalar) aynen korunur
    ilk_a, _ = bloklar(eski)[0]
    _, son_b = bloklar(eski)[-1]
    metin = eski[:ilk_a] + (NL + "    ").join(satirlar) + eski[son_b:]
    import xml.etree.ElementTree as ET
    kok = ET.fromstring(metin.encode("utf-8"))  # bozuk XML yazılmasın
    adet_kontrol = len(kok.findall("./Urunler/Urun"))
    os.makedirs(os.path.dirname(CIKTI), exist_ok=True)
    with open(CIKTI, "w", encoding="utf-8", newline="") as f:
        f.write(metin)

    os.makedirs(os.path.dirname(RAPOR_CSV), exist_ok=True)
    with open(RAPOR_CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["durum", "urunkartiid", "stok_kodu", "barkod", "onceki_stok", "stok", "fiyat", "yeni_xml_kodu", "eslesme", "urun"])
        w.writerows(rapor)
    say = {}
    for r in rapor:
        k = r[0].split(":")[0]
        say[k] = say.get(k, 0) + 1
    ozet = [f"feed/pazaryeri_telesin.xml: {adet_kontrol} ürün (eski XML {len(E)}, yeni XML {len(Y)})"] + \
           [f"  {k}: {v}" for k, v in sorted(say.items())]
    with open(RAPOR_TXT, "w", encoding="utf-8") as f:
        f.write("\n".join(ozet) + "\n")
    print("\n".join(ozet))
    return 0


if __name__ == "__main__":
    sys.exit(main())
