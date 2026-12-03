#!/usr/bin/env python3
"""Hobifoto (WooCommerce) Instax ürünleri -> Foto Ekspres ürün dosyası.

Kaynak: Hobifoto Store API (Instax Dünyası + Instax Wide Link kategorileri).
Açıklamalar Hobifoto'nun metninden uyarlanır: firma izleri, linkler, stiller silinir;
Foto Ekspres girişi, set içeriği, film uyumu, SSS ve "Neden Foto Ekspres?" eklenir.
Açıklama içi görseller feed/hobi_img/ altına kopyalanır (kaynak adresi görünmez).

Onay akışı (sync.py her çalışmada calistir() çağırır):
  data/hobi_onay.txt YOKSA : data/taslak/hobi.xml + data/taslak/hobi_liste.csv (önizleme; siteye gitmez)
  data/hobi_onay.txt VARSA : data/yeni/hobi.xml + data/yeni/hobi_kaynak.csv bir kez üretilir (anadoluirfa2'ye girer)
"""
import csv
import html
import json
import os
import re
import time
import urllib.request
from html.parser import HTMLParser

import ekinci_uret as E

KOK = os.path.dirname(os.path.abspath(__file__))
API = "https://www.hobifoto.com/wp-json/wc/store/v1/products?category=69,1932&per_page=100&page={}"
HAM = os.path.join(KOK, "data", "ham", "hobifoto.json")
ONAY = os.path.join(KOK, "data", "hobi_onay.txt")
TASLAK = os.path.join(KOK, "data", "taslak", "hobi.xml")
LISTE = os.path.join(KOK, "data", "taslak", "hobi_liste.csv")
CIKTI = os.path.join(KOK, "data", "yeni", "hobi.xml")
KAYNAK = os.path.join(KOK, "data", "yeni", "hobi_kaynak.csv")
IMG = os.path.join(KOK, "feed", "hobi_img")
RAW = "https://raw.githubusercontent.com/fotoekspres/fotoekspres-sync/main/feed/hobi_img/"
ILK_NO = 16151
ONEK = "INX"
GRUP = "HOBİFOTO INSTAX"
MARJ = 18.0
MARKA = "Fujifilm"
# Son kullanma tarihi geçmiş filmler (Skt 2021/2022/2025) alınmaz
HARIC_ID = {5185, 5179, 3353, 3319}
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
FIRMA = re.compile(r"hobi ?foto|hobifoto|www\.|https?://|\.com\b|whatsapp|telefon|\b0\s?\(?[2-5]\d{2}|"
                   r"resmi ürünü|adınıza faturalı|faturalı|sultanahmet|kargo|mağazamız|stoklarımız", re.I)


# ---------------------------------------------------------------- yardımcılar
def getir(url, ikili=False, deneme=3):
    for i in range(deneme):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json,*/*"})
            with urllib.request.urlopen(req, timeout=60) as r:
                v = r.read()
                return v if ikili else v.decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            print(f"hobi_uret: {url} alınamadı ({e})")
            time.sleep(5 * (i + 1))
    return None


def urunleri_getir():
    hepsi = []
    for s in range(1, 10):
        h = getir(API.format(s))
        if h is None:
            return None
        p = json.loads(h)
        if not p:
            break
        hepsi += p
    os.makedirs(os.path.dirname(HAM), exist_ok=True)
    json.dump(hepsi, open(HAM, "w", encoding="utf-8"), ensure_ascii=False)
    return hepsi


def tr_kucuk(s):
    return s.replace("I", "ı").replace("İ", "i").lower()


def tr_baslik(s):
    return " ".join((w[:1].replace("i", "İ").replace("ı", "I").upper() + w[1:]) if w else w
                    for w in tr_kucuk(s).split(" "))


def temiz_ad(ad):
    a = html.unescape(ad).replace("’", "'").replace("‘", "'").replace("–", "-")
    a = re.sub(r"(?i)\bfuji(film)?\s+[iİ]nstax", "Fujifilm Instax", a)
    a = re.sub(r"[iİ]NSTAX|[iİ]nstax", "Instax", a)
    a = re.sub(r"[iİ]nstant", "Instant", a)
    a = re.sub(r"(?i)makinası", "Makinesi", a)
    a = re.sub(r"(?i)\bliplay\b", "LiPlay", a)
    for k, v in (("mini", "Mini"), ("wide", "Wide"), ("evo", "Evo"), ("square", "Square"), ("link", "Link")):
        a = re.sub(rf"(?i)\b{k}\b", v, a)
    a = re.sub(r"(?<=[a-zçğıöşü])(?=\d+\s*'?\s*(?:lu|li|lı|lü)\b)", " ", a, flags=re.I)   # "Yeşil10'lu"
    a = re.sub(r"(?i)(\d+)\s*'?\s*(lu|li|lı|lü)\b", lambda m: f"{m.group(1)}'{m.group(2).lower()}", a)
    a = re.sub(r"(?i)(?<=pil)\s*,\s*(?=\d+'l)", " + ", a)          # "pil,10'lu" -> "pil + 10'lu"
    a = re.sub(r"\s*,\s*(?=\d+'l)", " ", a)
    a = re.sub(r"(?i)(?<=pil)'(?=\d)", " + ", a)
    a = re.sub(r"(?i)\bbundle box\b|\bbundle\b", "Bundle Box", a)
    a = re.sub(r"(?<=\S)\(", " (", a)
    a = re.sub(r"\(([^)]+)\)", lambda m: "(" + tr_baslik(m.group(1).strip()) + ")", a)
    a = re.sub(r"\s*\+\s*", " + ", a)
    a = re.sub(r"\s+-\s*|\s*-\s+", " - ", a)
    a = re.sub(r"(?i)\bfilmi?\b", lambda m: "Filmi" if m.group(0).lower().endswith("i") else "Film", a)
    a = re.sub(r"(?i)\bçanta\b", "Çanta", a)
    a = re.sub(r"(?i)\baskı\b", "Askı", a)
    a = re.sub(r"(?i)\bpil\b", "Pil", a)
    a = re.sub(r"\s{2,}", " ", a).strip(" -,")
    if a.lower().startswith("instax"):
        a = "Fujifilm " + a
    return a


def _ilk(a):
    return re.split(r" \+ | ve | - |\d+'(?:lu|li|lı|lü)", a, maxsplit=1)[0]


def tur(ad):
    a = tr_kucuk(ad)
    a0 = _ilk(a)
    if re.search(r"\b(çanta|kılıf|case)\b", a0) or (re.search(r"\bçanta\b", a) and not re.search(r"makine|yazıcı", a)):
        return "canta"
    if re.search(r"albüm|çerçeve|mandal|askı|şerit|sticker|kıskaç", a0) and not re.search(r"makine|\bfilm", a0):
        return "aksesuar"
    if re.search(r"\bfilm|\bpoz", a) and not re.search(r"makine|yazıcı|kamera", a):
        return "film"
    if re.search(r"link|yazıcı|printer", a0):
        return "yazici"
    if re.search(r"makine|kamera|\bevo\b|liplay|\bsq ?1\b|\bsq ?40\b|wide 400", a0):
        return "makine"
    if re.search(r"\bfilm|\bpoz\b", a):
        return "film"
    return "aksesuar"


def format_(ad):
    a = tr_kucuk(ad)
    if re.search(r"35 ?mm|analog", a):
        return "35 mm"
    if re.search(r"wide", a):
        return "Instax Wide"
    if re.search(r"square|\bkare\b|\bsq ?\d|\bsq\b", a):
        return "Instax Square"
    return "Instax Mini"


def set_icerigi(ad, t):
    if t not in ("makine", "yazici"):
        return []
    ana = re.sub(r"\s*\([^)]*\)", "", _ilk(ad)).strip()
    out = []
    m = re.search(r"(\d+)'(?:lu|li|lı|lü)(?=\s*(?:Film|poz)|\s*$|\s*\()", ad, re.I)
    if m:
        out.append(f"{m.group(1)} pozluk {format_(ad)} film")
    if re.search(r"(?i)çanta", ad):
        out.append("Koruyucu taşıma çantası")
    if re.search(r"(?i)albüm", ad):
        out.append("Fotoğraf albümü")
    if re.search(r"(?i)askı", ad):
        out.append("Askı")
    if re.search(r"(?i)\bpil\b", ad):
        out.append("Pil")
    return [f"1 adet {ana}"] + out if out else []


class _Blok(HTMLParser):
    """Açıklama HTML'ini sade bloklara ayırır: (tür, metin) — tür: h, p, li, img."""
    BLOK = {"p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "br", "section", "ul", "ol", "table"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.bloklar, self.metin, self.tur, self.kalin, self.atla, self.hucre = [], [], "p", 0, 0, []

    def bosalt(self):
        t = re.sub(r"\s+", " ", "".join(self.metin)).strip("  ")
        if self.hucre:
            self.hucre.append(t)
            t = ": ".join(x for x in self.hucre if x)
            self.hucre = []
        if t:
            self.bloklar.append((self.tur, t))
        self.metin, self.tur = [], "p"

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "iframe", "noscript", "svg"):
            self.atla += 1
            return
        if tag == "img":
            src = dict(attrs).get("src") or ""
            if src:
                self.bosalt()
                self.bloklar.append(("img", src))
            return
        if tag in ("td", "th"):
            self.hucre.append(re.sub(r"\s+", " ", "".join(self.metin)).strip())
            self.metin = []
            return
        if tag in self.BLOK:
            self.bosalt()
            if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
                self.tur = "h"
            elif tag == "li":
                self.tur = "li"
        if tag in ("strong", "b"):
            self.kalin += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "iframe", "noscript", "svg"):
            self.atla = max(0, self.atla - 1)
            return
        if tag in self.BLOK:
            self.bosalt()
        if tag in ("strong", "b"):
            self.kalin = max(0, self.kalin - 1)

    def handle_data(self, data):
        if self.atla:
            return
        if self.kalin and not "".join(self.metin).strip() and self.tur == "p":
            self.tur = "hb"  # kalınla başlayan blok: kısa ise başlık sayılır
        self.metin.append(data)


def gorsel_kopyala(url, ad):
    uz = (re.search(r"\.(jpe?g|png|webp|gif)(?:[?#]|$)", url, re.I) or [None, "jpg"])[1].lower()
    dosya = f"{ad}.{uz}"
    yol = os.path.join(IMG, dosya)
    if not os.path.exists(yol):
        veri = getir(url, ikili=True, deneme=2)
        if not veri or len(veri) < 500:
            return None
        os.makedirs(IMG, exist_ok=True)
        open(yol, "wb").write(veri)
    return RAW + dosya


def dosya_adi(s):
    t = tr_kucuk(s)
    for a, b in zip("çğıöşüâî", "cgiosuai"):
        t = t.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:70] or "urun"


def govde(desc, ad, gorsel_ad, kopyala=True):
    p = _Blok()
    p.feed(desc or "")
    p.bosalt()
    ad_n = re.sub(r"\W+", "", tr_kucuk(ad))
    out, gor, n = [], set(), 0
    for t, x in p.bloklar:
        if t == "img":
            if not kopyala or n >= 4 or re.search(r"(?i)logo|banner|whatsapp|kargo|icon", x):
                continue
            n += 1
            yeni = gorsel_kopyala(x, f"{gorsel_ad}-aciklama-{n}")
            if yeni:
                out.append(f'<div><img src="{yeni}" alt="{E.esc(ad)}" style="max-width:100%;" /></div>')
            continue
        x = re.sub(r"[iİ]nstax|INSTAX", "Instax", x).replace("FUJİFİLM", "FUJIFILM")
        if FIRMA.search(x):
            continue
        k = re.sub(r"\W+", "", tr_kucuk(x))
        if not k or k in gor or ((ad_n in k or (k in ad_n and len(k) > 0.6 * len(ad_n))) and len(x) < len(ad) + 25):
            continue
        gor.add(k)
        if t == "h" or (t == "hb" and len(x) <= 70 and not x.endswith(".")):
            out.append(f"<div><strong>{E.esc(x)}</strong></div>")
        elif t == "li":
            out.append(f"<div>• {E.esc(x)}</div>")
        else:
            out.append(f"<div>{E.esc(x)}</div>")
    return out


GIRIS = {
    "makine": [
        "{ad}, anı anında basılı fotoğrafa dönüştüren Fujifilm Instax ailesinin keyifli bir üyesidir. Çektiğiniz kare birkaç saniye içinde makineden çıkar ve gözünüzün önünde belirginleşir.",
        "{ad} ile telefon galerisinde kaybolan anlar yerine elinizde tutabileceğiniz gerçek fotoğraflar biriktirirsiniz. Kullanımı kolay yapısıyla ilk kez anlık fotoğraf makinesi kullanacaklar için de idealdir.",
        "Doğum günleri, tatiller, düğünler ve arkadaş buluşmaları… {ad}, her ortamda neşeli ve paylaşılabilir anlık fotoğraflar çekmek isteyenler için tasarlandı."],
    "yazici": [
        "{ad}, telefonunuzdaki en sevdiğiniz kareleri saniyeler içinde gerçek Instax fotoğrafına dönüştüren kompakt bir akıllı telefon yazıcısıdır.",
        "{ad} ile telefonunuzda biriken fotoğrafları ekrandan çıkarıp elinizde tutabileceğiniz baskılara dönüştürürsünüz. Bluetooth bağlantısı ve uygulama desteğiyle kullanımı oldukça pratiktir.",
        "Telefonla çektiğiniz anları albüme, panoya ya da hediye kartına taşımak istiyorsanız {ad} tam aradığınız çözüm."],
    "film": [
        "{ad}, Instax makineleri ve yazıcıları için üretilmiş orijinal Fujifilm anlık filmdir. Canlı renkleri ve net baskı kalitesiyle her kareyi özel kılar.",
        "Anılarınızı biriktirmeye devam etmek için {ad} ile filminizi önceden stoklayabilirsiniz. Orijinal Fujifilm filmi, uyumlu makinelerde tutarlı ve kaliteli sonuç verir.",
        "{ad}, uyumlu Instax makine ve yazıcılarla kullanılan orijinal Fujifilm filmidir; özel günlerde ve seyahatlerde yanınızda bulundurmanız için idealdir."],
    "canta": [
        "{ad}, Instax ürününüzü günlük kullanımda darbelere, çizilmelere ve toza karşı korumak için tasarlanmış şık bir taşıma çözümüdür.",
        "Instax makinenizi ya da yazıcınızı yanınızda güvenle taşımak için {ad} pratik ve tarz bir seçenektir.",
        "{ad} ile Instax ürününüz hem korunur hem de stilinize uygun bir görünüm kazanır."],
    "aksesuar": [
        "{ad}, Instax fotoğraflarınızı saklamak, sergilemek ya da kişiselleştirmek için kullanabileceğiniz tamamlayıcı bir aksesuardır.",
        "Anlık fotoğraflarınızı düzenli ve göz önünde tutmak için {ad} keyifli bir tamamlayıcıdır.",
        "{ad}, Instax kullanıcılarının fotoğraflarını daha keyifli şekilde değerlendirmesi için tasarlandı."],
}
SSS = {
    "makine": [("Hangi filmi kullanır?", "Bu makine {fmt} film ile çalışır. Foto Ekspres'te uyumlu orijinal Fujifilm filmleri bulabilirsiniz."),
               ("Fotoğraf ne kadar sürede ortaya çıkar?", "Fotoğraf makineden birkaç saniyede çıkar; görüntü ortam sıcaklığına bağlı olarak yaklaşık 1-2 dakikada netleşir."),
               ("Ürün garantili mi?", "Evet, Foto Ekspres'te satılan tüm ürünler Resmi Türkiye Garantili olarak gönderilir.")],
    "yazici": [("Hangi filmi kullanır?", "Bu yazıcı {fmt} film ile baskı yapar. Uyumlu orijinal Fujifilm filmleri Foto Ekspres'te bulabilirsiniz."),
               ("Telefonuma nasıl bağlanır?", "Yazıcı, ücretsiz Instax uygulaması üzerinden Bluetooth ile iOS ve Android telefonlara bağlanır."),
               ("Ürün garantili mi?", "Evet, Foto Ekspres'te satılan tüm ürünler Resmi Türkiye Garantili olarak gönderilir.")],
    "film": [("Hangi makinelerle uyumlu?", "{fmt} formatını kullanan makinelerle uyumludur; satın almadan önce makinenizin film formatını kontrol etmenizi öneririz."),
             ("Film nasıl saklanmalı?", "Filmi serin ve kuru bir yerde, doğrudan güneş ışığından uzak saklayın; uzun süreli saklamada buzdolabı uygundur, kullanmadan önce oda sıcaklığına gelmesini bekleyin."),
             ("Ürün orijinal mi?", "Evet, Foto Ekspres'te satılan tüm Instax filmler orijinal Fujifilm ürünüdür.")],
    "canta": [("Hangi ürünle uyumlu?", "Çanta, ürün adında belirtilen Instax modeline göre tasarlanmıştır; farklı modellerde ölçü uyumunu kontrol etmenizi öneririz."),
              ("Çanta makineyi korur mu?", "Çanta günlük kullanımda çizilme, toz ve hafif darbelere karşı koruma sağlar."),
              ("Ürün garantili mi?", "Evet, Foto Ekspres'te satılan tüm ürünler Resmi Türkiye Garantili olarak gönderilir.")],
    "aksesuar": [("Hangi Instax ürünleriyle kullanılır?", "Aksesuar, ürün adında belirtilen Instax fotoğraf formatıyla uyumludur."),
                 ("Hediye olarak uygun mu?", "Evet, Instax aksesuarları özellikle doğum günü ve özel günler için tercih edilen keyifli hediyelerdir."),
                 ("Ürün garantili mi?", "Evet, Foto Ekspres'te satılan tüm ürünler Resmi Türkiye Garantili olarak gönderilir.")],
}
FILM_NOT = {"Instax Mini": "Kartvizit boyutundaki (yaklaşık 54 x 86 mm) Instax Mini film kullanılır.",
            "Instax Square": "Kare formatlı (yaklaşık 72 x 86 mm) Instax Square film kullanılır.",
            "Instax Wide": "Geniş formatlı (yaklaşık 108 x 86 mm) Instax Wide film kullanılır.",
            "35 mm": "35 mm (135 tipi) kartuşlu film kullanan analog fotoğraf makineleriyle uyumludur."}


def aciklama(ad, sku, desc, kopyala=True):
    t, fmt = tur(ad), format_(ad)
    giris = (f"{ad}, 35 mm analog fotoğraf makineleri için üretilmiş orijinal Fujifilm renkli negatif filmdir. Doğal renkleri ve karakteristik analog görünümüyle film fotoğrafçılığının keyfini yaşatır."
             if fmt == "35 mm" else E.secim(sku, GIRIS[t]).format(ad=ad))
    g = [giris,
         E.secim(sku + "g", ["Ürün Foto Ekspres güvencesiyle, Resmi Türkiye Garantili olarak gönderilir.",
                             "Foto Ekspres olarak Fujifilm Instax ürünlerini garantili ve güvenli alışveriş imkânıyla sunuyoruz.",
                             "Resmi Türkiye Garantili bu ürünü Foto Ekspres farkıyla, hızlı gönderim ve uzman destekle sunuyoruz."])]
    kutu = set_icerigi(ad, t)
    if kutu:
        g.append("Bu ürün bir settir; set içeriğini aşağıda bulabilirsiniz.")
    out = [f'<div style="{E.STYLE}">', f"<div><strong>{E.esc(ad)}</strong></div>", E.BOS]
    out += [f"<div>{E.esc(x)}</div>" for x in g] + [E.BOS]
    g_ad = dosya_adi(sku)
    gv = govde(desc, ad, g_ad, kopyala)
    if gv:
        out += ["<div><strong>Ürün Hakkında</strong></div>"] + gv + [E.BOS]
    if kutu:
        out += ["<div><strong>Set İçeriği</strong></div>"] + [f"<div>• {E.esc(x)}</div>" for x in kutu] + [E.BOS]
    if t in ("makine", "yazici", "film"):
        out += ["<div><strong>Film Uyumu</strong></div>", f"<div>{FILM_NOT[fmt]}</div>", E.BOS]
    out += ["<div><strong>Sık Sorulan Sorular</strong></div>"]
    for q, a in SSS[t]:
        out += [f"<div><strong>{E.esc(q)}</strong></div>", f"<div>{E.esc(a.format(fmt=fmt))}</div>"]
    out += [E.BOS, "<div><strong>Neden Foto Ekspres?</strong></div>"] + [f"<div>{x}</div>" for x in E.NEDEN] + ["</div>"]
    return "\n".join(out), t


def fiyat(p):
    pr = p.get("prices") or {}
    try:
        return int(pr.get("price") or 0) / 10 ** int(pr.get("currency_minor_unit") or 2)
    except ValueError:
        return 0.0


def woo_liste(url):
    """sync.py 'woo' tipi: Store API'den kartlar (ad, permalink, fiyat, stok). Eşleştirme kaynak linkiyle yapılır."""
    kartlar = []
    for s in range(1, 20):
        h = getir(url + ("&" if "?" in url else "?") + f"per_page=100&page={s}")
        if h is None:
            return None
        try:
            p = json.loads(h)
        except ValueError:
            return None
        if not p:
            break
        for u in p:
            kartlar.append(dict(anahtar=set(), ilk="", ad=html.unescape(u.get("name", "")), url=u.get("permalink", ""),
                                fiyat=fiyat(u), stok=bool(u.get("is_in_stock"))))
        time.sleep(1)
    return kartlar


def uret(hedef_xml, hedef_csv, kopyala=True):
    urunler = urunleri_getir()
    if not urunler:
        print("hobi_uret: Hobifoto verisi alınamadı")
        return None
    urunler = [p for p in urunler if fiyat(p) > 0 and p.get("id") not in HARIC_ID]
    urunler.sort(key=lambda p: p["id"])
    satirlar, kaynak, adlar = [], [], {}
    for n, p in enumerate(urunler):
        sku = f"FE-{ONEK}-{ILK_NO + n}"
        ad = temiz_ad(p["name"])
        adlar.setdefault(ad, []).append(sku)
        desc, t = aciklama(ad, sku, p.get("description") or p.get("short_description") or "", kopyala)
        stok = p.get("is_in_stock") and p.get("is_purchasable", True)
        satis = int(fiyat(p) * (1 + MARJ / 100) + 0.5)
        imgs = [i.get("src", "") for i in p.get("images") or [] if i.get("src")]
        satirlar.append(dict(id="", name=ad, brand=MARKA, sku=sku, barcode="", price=str(satis), currency="TRY",
                             stock=str(E.STOK_VAR if stok else 0),
                             availability="https://schema.org/InStock" if stok else "https://schema.org/OutOfStock",
                             category=GRUP, description=desc, status="passive", imgs=imgs[:8],
                             _tur=t, _kaynak=fiyat(p), _url=p.get("permalink", ""), _len=len(re.sub(r"<[^>]+>", "", desc))))
        kaynak.append([sku, p.get("permalink", ""), p["id"], ad])
    for ad, s in adlar.items():
        if len(s) > 1:
            print(f"hobi_uret: aynı ad {len(s)} kez: {ad} ({', '.join(s)})")
    os.makedirs(os.path.dirname(hedef_xml), exist_ok=True)
    with open(hedef_xml, "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<products>\n')
        for u in satirlar:
            f.write(" <product>\n")
            for a in E.ALANLAR:
                f.write(f"  <{a}>{E.cdata(u[a])}</{a}>\n" if u[a] != "" else f"  <{a}/>\n")
            for k, g in enumerate(u["imgs"], 1):
                f.write(f"  <image{k}>{E.cdata(g)}</image{k}>\n")
            f.write(" </product>\n")
        f.write("</products>\n")
    with open(hedef_csv, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if hedef_csv == LISTE:
            w.writerow(["sku", "ad", "tur", "hobifoto_fiyat", "satis_fiyati", "stok", "aciklama_uzunlugu", "gorsel", "url"])
            for u in satirlar:
                w.writerow([u["sku"], u["name"], u["_tur"], f"{u['_kaynak']:.2f}", u["price"], u["stock"], u["_len"], len(u["imgs"]), u["_url"]])
        else:
            w.writerow(["sku", "url", "kaynak_kod", "ad"])
            w.writerows(kaynak)
    return satirlar


def calistir():
    """sync.py çağırır. Onay yoksa önizleme (data/taslak), onay varsa bir kez data/yeni/hobi.xml üretir."""
    if os.path.exists(ONAY):
        if os.path.exists(CIKTI):
            return
        u = uret(CIKTI, KAYNAK)
        if u:
            print(f"hobi_uret: {len(u)} ürün data/yeni/hobi.xml dosyasına yazıldı")
    elif not os.path.exists(TASLAK):
        u = uret(TASLAK, LISTE)
        if u:
            print(f"hobi_uret: önizleme {len(u)} ürün (data/taslak/hobi.xml)")


if __name__ == "__main__":
    calistir()
