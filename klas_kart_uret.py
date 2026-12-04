#!/usr/bin/env python3
"""Klas Foto "Hafıza Kartları" kategorisi -> Foto Ekspres ürün dosyası.

Kapsam: SD / microSD / CFexpress Type A-B / CFast kartlar, kart okuyucular, taşınabilir SSD'ler
ve kategorideki aksesuarlar (stoktakiler). Sitede zaten olan ürünler (HARIC_AD) alınmaz.
Fiyat: Klas fiyatı x (1 + MARJ/100), tam TL. Açıklamalar ürün adındaki ve Klas teknik
tablosundaki bilgilerden Foto Ekspres'e özgü olarak yazılır (kaynak metni kopyalanmaz).

Onay akışı (iş akışı: .github/workflows/klas_kart.yml):
  data/kart_onay.txt YOKSA : data/taslak/klas_kart.xml + data/taslak/klas_kart_liste.csv (önizleme)
  data/kart_onay.txt VARSA : data/yeni/klas_kart.xml + data/yeni/klas_kart_kaynak.csv bir kez üretilir
"""
import csv
import hashlib
import html
import os
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET

KOK = os.path.dirname(os.path.abspath(__file__))
SITE = "https://www.klasfoto.com.tr"
LISTE_URL = SITE + "/kategori/hafiza-kartlari?stoktakiler=1"
ONAY = os.path.join(KOK, "data", "kart_onay.txt")
TASLAK = os.path.join(KOK, "data", "taslak", "klas_kart.xml")
TASLAK_LISTE = os.path.join(KOK, "data", "taslak", "klas_kart_liste.csv")
CIKTI = os.path.join(KOK, "data", "yeni", "klas_kart.xml")
KAYNAK = os.path.join(KOK, "data", "yeni", "klas_kart_kaynak.csv")
ILK_NO = 16302
GRUP = "KLAS KART"
MARJ = 5.0
STOK_VAR = 5
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
STYLE = "text-align:center;color:#000000;font-family:helvetica, arial, sans-serif;font-size:14pt;"
BOS = "<div>&nbsp;</div>"
NEDEN = ["Resmi Türkiye Garantili ürün", "14 gün içinde ücretsiz iade ve değişim",
         "İstanbul içi kurye ile aynı gün teslimat imkânı", "Sirkeci mağazamızda uzman destek",
         "Havale/EFT ile ödeme seçeneği"]
ALANLAR = ["id", "name", "brand", "sku", "barcode", "price", "currency", "stock", "availability",
           "category", "description", "status"]
# Sitede başka gruplarda zaten olanlar
HARIC_AD = [r"zenmuse x5r ssd", r"sony sl-mg5 500gb", r"sony 480gb cfexpress 4\.0 type a tough",
            r"sony 640gb cfexpress type a tough", r"sony 160gb cfexpress tough"]
MARKA = {"lexar": ("Lexar", "LXR"), "sandisk": ("SanDisk", "SDK"), "kodak": ("Kodak", "KDK"),
         "exascend": ("Exascend", "EXS"), "prograde": ("ProGrade Digital", "PGD"),
         "angelbird": ("Angelbird", "ANG"), "sony": ("Sony", "SNY"), "dji": ("DJI", "DJI"),
         "insta360": ("Insta360", "IST"), "pgytech": ("PGYTECH", "PGY"), "suneast": ("Suneast", "SNE"),
         "verbatim": ("Verbatim", "VRB")}


# ---------------------------------------------------------------- yardımcılar
def getir(url, deneme=3):
    for i in range(deneme):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "tr-TR,tr;q=0.9"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            print(f"klas_kart: {url} alınamadı ({e})")
            time.sleep(5 * (i + 1))
    return None


def temiz(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def esc(s):
    return html.escape(s, quote=False)


def secim(anahtar, liste):
    return liste[int(hashlib.md5(anahtar.encode()).hexdigest(), 16) % len(liste)]


def para(s):
    s = re.sub(r"[^\d,\.]", "", s or "")
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return 0.0


def cdata(s):
    return "<![CDATA[" + str(s).replace("]]>", "]]]]><![CDATA[>") + "]]>"


def kucuk(s):
    return s.replace("İ", "i").lower()


# ---------------------------------------------------------------- Klas'tan okuma
def liste_oku():
    kartlar, gorulen = [], set()
    for sayfa in range(1, 40):
        h = getir(f"{LISTE_URL}&tp={sayfa}")
        if h is None:
            return None
        yeni = 0
        for p in re.split(r'<div[^>]+class="[^"]*\bshowcase\b(?![-_])[^"]*"', h)[1:]:
            m = re.search(r'showcase-title.*?<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', p, re.S)
            if not m or m.group(1) in gorulen:
                continue
            gorulen.add(m.group(1))
            yeni += 1
            f = re.search(r'showcase-price-new[^>]*>(.*?)</div>', p, re.S)
            kartlar.append(dict(url=m.group(1) if m.group(1).startswith("http") else SITE + m.group(1),
                                ad=temiz(m.group(2)), fiyat=para(temiz(f.group(1))) if f else 0.0))
        if yeni == 0:
            break
        time.sleep(1)
    return kartlar


def urun_oku(url):
    """Görseller (kendi klasörü, en çok 8) ve teknik tablo çiftleri."""
    h = getir(url) or ""
    og = re.search(r"""<meta[^>]+property=['"]og:image['"][^>]+content=['"]([^'"]+)['"]""", h)
    hepsi = re.findall(r"(/shop/\w+/\d+/myassets/products/(\d+)/([^\"'\s?)]+\.(?:jpe?g|png|webp)))", h, re.I)
    slug = url.rstrip("/").rsplit("/", 1)[-1]
    klasor = None
    if og:
        k = re.search(r"myassets/products/(\d+)/", og.group(1))
        klasor = k.group(1) if k else None
    if not klasor:
        for yol, kl, ad in hepsi:
            if ad.lower().startswith(slug[:14].lower()):
                klasor = kl
                break
    gor, imgs = set(), []
    for yol, kl, ad in hepsi:
        if kl != klasor or re.search(r"_min\.", ad, re.I):
            continue
        if ad.lower() in gor:
            continue
        gor.add(ad.lower())
        imgs.append(SITE + yol)
    if not imgs and og:
        imgs = [og.group(1).split("?")[0]]

    def sira(u):
        m = re.search(r"-(\d+)\.\w+$", u)
        return int(m.group(1)) if m else 0
    imgs.sort(key=sira)
    tablo = []
    t = re.search(r'<table[^>]*class="[^"]*product-specs-table[^"]*".*?</table>', h, re.S)
    if t:
        for tr in re.findall(r"<tr.*?</tr>", t.group(0), re.S):
            hucre = [temiz(x) for x in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, re.S)]
            hucre = [x.strip(" :") for x in hucre if x.strip(" :")]
            if len(hucre) >= 2:
                tablo.append((hucre[0], hucre[1]))
    return imgs[:8], tablo


# ---------------------------------------------------------------- ürün bilgisi çıkarımı
def kisalt(ad):
    """Pazarlama eklerini atar (bilgi çıkarımı tam ad üzerinden yapılır)."""
    a = re.sub(r"\s+YENİ\b.*$", "", ad)
    a = re.sub(r"(?i)\s+-\s+(up to|vpg|\d[\d.,]*\s*MB/s\s*okuma).*$", "", a)
    return a.strip(" -")


def temiz_ad(ad):
    a = html.unescape(ad).replace("–", "-").replace("’", "'")
    a = re.split(r"\s+\|\s+", a)[0]
    a = re.sub(r"(\d),(\d{3})\b", r"\1\2", a)
    a = re.sub(r"(?i)\bsandisk\b", "SanDisk", a)
    a = re.sub(r"(?i)\bkodak\b", "Kodak", a)
    a = re.sub(r"(?i)\bcf ?express\b", "CFexpress", a)
    a = re.sub(r"(?i)(\d+)\s*(gb|tb)\b", lambda m: m.group(1) + m.group(2).upper(), a)
    a = re.sub(r"(?i)mb/s\b", "MB/s", a)
    a = re.sub(r"\s{2,}", " ", a).strip(" -")
    return a


def marka(ad):
    k = kucuk(ad)
    for anahtar, (adi, kod) in MARKA.items():
        if re.search(rf"\b{anahtar}", k):
            return adi, kod
    return ad.split()[0], "KRT"


def tur(ad):
    a = kucuk(ad)
    kart = re.search(r"hafıza|hafiza|\bkart\b|card|sdxc|sdhc|micro ?sd|cfexpress|cfast|xqd", a)
    okuyucu = re.search(r"okuyucu|reader|kaydedici|recorder", a)
    if " + " in ad and kart and okuyucu and re.search(r"\d+(gb|tb)", a):
        return "set"
    if re.search(r"docking|dock\b|hub\b", a) and not re.search(r"ssd", a):
        return "aksesuar"
    if okuyucu:
        return "okuyucu"
    if re.search(r"bracket|braket|to sata|kablo|cable|adaptör|adapter", a) and not kart:
        return "aksesuar"
    if re.search(r"\bssd\b", a):
        return "ssd"
    if re.search(r"cfexpress|cf express", a):
        if re.search(r"type ?a|tip ?a", a):
            return "cfa"
        return "cfb"
    if re.search(r"cfast", a):
        return "cfast"
    if re.search(r"micro ?sd", a):
        return "microsd"
    if re.search(r"\bsd\b|sdxc|sdhc|sd kart", a):
        return "sd"
    if re.search(r"usb.*(bellek|flash)|flash", a):
        return "usb"
    return "aksesuar"


def bilgiler(ad, tablo):
    a = ad
    b = {}
    m = re.search(r"\b(\d+)(GB|TB)\b", a)
    if m:
        b["kapasite"] = m.group(1) + " " + m.group(2)
    hizlar = [int(x) for x in re.findall(r"(\d{2,5})\s*MB/s", a, re.I)]
    if hizlar:
        b["okuma"] = hizlar[0]
        if len(hizlar) > 1:
            b["yazma"] = hizlar[1]
    m = re.search(r"\b(\d{3,4})x\b", a)
    if m:
        b["xhiz"] = m.group(1) + "x"
    for k, v in tablo:
        kk = kucuk(k)
        sayi = re.search(r"(\d{2,5})", v)
        if "okuma" in kk and sayi and "okuma" not in b:
            b["okuma"] = int(sayi.group(1))
        if "yazma" in kk and sayi and "yazma" not in b:
            b["yazma"] = int(sayi.group(1))
        if "kapasite" in kk and "kapasite" not in b:
            b["kapasite"] = v
    b["v"] = (re.search(r"\bV(10|30|60|90)\b", a) or [None, None])[1]
    b["u"] = (re.search(r"\bU([13])\b", a) or [None, None])[1]
    b["a"] = (re.search(r"\bA([12])\b", a) or [None, None])[1]
    b["uhs"] = "UHS-II" if re.search(r"UHS-?II\b", a, re.I) else ("UHS-I" if re.search(r"UHS-?I\b", a, re.I) else None)
    b["c10"] = bool(re.search(r"\bC10\b|class ?10", a, re.I))
    b["cfver"] = (re.search(r"(?i)cfexpress\s*(?:type\s*[ab]\s*)?(4\.0|2\.0)|\b(4\.0)\b", a) or [None])[0]
    if b["cfver"]:
        b["cfver"] = re.search(r"(4\.0|2\.0)", b["cfver"]).group(1)
    usb = re.search(r"(?i)usb\s*3\.\d\s*gen\s*\d(?:x2)?|usb\s*3\.0|usb4|thunderbolt\s*\d?", a)
    b["usb"] = usb.group(0).replace("gen", "Gen").replace("GEN", "Gen") if usb else None
    gb = re.search(r"(\d{2})\s*Gbps", a, re.I)
    b["gbps"] = gb.group(1) if gb else None
    b["typec"] = bool(re.search(r"(?i)type-?c|usb-?c", a))
    kod = re.findall(r"\b([A-Z]{2,}[A-Z0-9]*-?[A-Z0-9]*\d[A-Z0-9-]{2,})\b", a)
    kod = [k for k in kod if not re.fullmatch(r"(UHS-I+|V\d+|U\d|A\d|C\d+|\d+(GB|TB)|SDXC|SDHC|USB|SSD|MB/S|X\d+)", k, re.I)
           and not re.match(r"(?i)^(cfexpress|uhs|sdxc|sdhc)", k) and len(k) >= 4]
    b["kod"] = kod[-1] if kod else None
    b["adaptor"] = bool(re.search(r"(?i)adaptör|adapter", a))
    return b


# ---------------------------------------------------------------- açıklama
TIP_AD = {"sd": "SD hafıza kartı", "microsd": "microSD hafıza kartı", "cfa": "CFexpress Type A hafıza kartı",
          "cfb": "CFexpress Type B hafıza kartı", "cfast": "CFast hafıza kartı", "okuyucu": "kart okuyucu",
          "ssd": "taşınabilir SSD", "usb": "USB bellek", "set": "hafıza kartı ve kart okuyucu seti",
          "aksesuar": "aksesuar"}


def ozellik_satirlari(t, b, kart_tipi):
    o = []
    if b.get("kapasite"):
        o.append(f"{b['kapasite']} depolama kapasitesi")
    if b.get("okuma") and t in ("ssd",):
        o.append(f"{b['okuma']} MB/sn'ye kadar aktarım hızı")
    elif b.get("okuma"):
        o.append(f"{b['okuma']} MB/sn'ye kadar okuma hızı")
    if b.get("yazma"):
        o.append(f"{b['yazma']} MB/sn'ye kadar yazma hızı")
    if b.get("xhiz"):
        o.append(f"{b['xhiz']} hız derecesi")
    if b.get("uhs"):
        o.append(f"{b['uhs']} veri yolu")
    if b.get("v"):
        o.append(f"V{b['v']} video hız sınıfı (en az {b['v']} MB/sn sürekli yazma)")
    if b.get("u"):
        o.append(f"U{b['u']} UHS hız sınıfı (en az {'30' if b['u'] == '3' else '10'} MB/sn sürekli yazma)")
    if b.get("a"):
        o.append(f"A{b['a']} uygulama performans sınıfı")
    if b.get("c10"):
        o.append("Class 10 hız sınıfı")
    if b.get("cfver") and t in ("cfa", "cfb", "set", "okuyucu"):
        o.append(f"CFexpress {b['cfver']} standardı")
    if b.get("usb"):
        o.append(f"{b['usb']} bağlantı")
    if b.get("gbps"):
        o.append(f"{b['gbps']} Gbps bağlantı hızı")
    if b.get("typec") and not (b.get("usb") and "type" in (b.get("usb") or "").lower()):
        o.append("USB Type-C bağlantı")
    if b.get("adaptor"):
        o.append("SD adaptörü ile birlikte")
    if kart_tipi:
        o.append(kart_tipi)
    return o


GIRIS = {
    "sd": ["{ad}, fotoğraf ve video makineleri için tasarlanmış güvenilir bir SD hafıza kartıdır. {vurgu}",
           "Çekimlerinizi güvenle saklamak için tasarlanan {ad}, makinenizin hızına ayak uyduran bir SD karttır. {vurgu}",
           "{ad}, fotoğraf makinesi ve video kamera kullanıcılarının günlük çekimden profesyonel işe kadar güvenebileceği bir SD karttır. {vurgu}"],
    "microsd": ["{ad}, aksiyon kameralar, dronlar, akıllı telefonlar ve tabletler için tasarlanmış bir microSD hafıza kartıdır. {vurgu}",
                "Küçük boyutunda büyük kapasite sunan {ad}; drone, aksiyon kamera, 360 kamera ve telefon kullanıcıları için idealdir. {vurgu}",
                "{ad}, kompakt cihazlarda yüksek çözünürlüklü fotoğraf ve video kaydı için geliştirilmiş bir microSD karttır. {vurgu}"],
    "cfa": ["{ad}, CFexpress Type A yuvasına sahip profesyonel fotoğraf ve video makineleri için geliştirilmiş yüksek performanslı bir hafıza kartıdır. {vurgu}",
            "Yüksek hızlı seri çekim ve yüksek bit oranlı video kaydı için tasarlanan {ad}, CFexpress Type A destekli gövdelerden en iyi verimi almanızı sağlar. {vurgu}"],
    "cfb": ["{ad}, CFexpress Type B yuvasına sahip profesyonel fotoğraf ve sinema kameraları için tasarlanmış yüksek performanslı bir hafıza kartıdır. {vurgu}",
            "RAW seri çekim, 4K/8K ve RAW video gibi en yüksek veri akışı gerektiren işler için geliştirilen {ad}, profesyonel iş akışının güvenilir parçasıdır. {vurgu}"],
    "cfast": ["{ad}, CFast yuvası kullanan profesyonel video kameralar için tasarlanmış yüksek hızlı bir hafıza kartıdır. {vurgu}"],
    "okuyucu": ["{ad}, hafıza kartlarınızdaki fotoğraf ve videoları bilgisayarınıza hızlı ve güvenli şekilde aktarmanızı sağlayan bir kart okuyucudur. {vurgu}",
                "Çekim sonrası iş akışınızı hızlandırmak için tasarlanan {ad}, kartınızın hızından en iyi şekilde yararlanmanızı sağlar. {vurgu}"],
    "ssd": ["{ad}, büyük fotoğraf ve video arşivlerini hızlı şekilde taşımak, yedeklemek ve doğrudan üzerinden düzenlemek için tasarlanmış bir taşınabilir SSD'dir. {vurgu}",
            "Çekimlerinizi sahada yedeklemek ve projelerinizi yanınızda taşımak için {ad} kompakt ve hızlı bir depolama çözümüdür. {vurgu}"],
    "usb": ["{ad}, dosyalarınızı hızlı ve pratik şekilde taşımanız için tasarlanmış bir USB bellektir. {vurgu}"],
    "set": ["{ad}, yüksek hızlı hafıza kartını uyumlu kart okuyucusuyla birlikte sunan, kutudan çıktığı gibi profesyonel iş akışına hazır bir settir. {vurgu}"],
    "aksesuar": ["{ad}, hafıza kartı ve depolama iş akışınızı tamamlayan pratik bir aksesuardır. {vurgu}"],
}
KULLANIM = {
    "sd": ["Aynasız ve DSLR fotoğraf makineleri", "Video kameralar ve vlog çekimleri", "Seyahat, etkinlik ve günlük fotoğrafçılık"],
    "microsd": ["Drone ve aksiyon kameralar (DJI, GoPro, Insta360 gibi)", "360 derece kameralar ve araç kameraları",
                "Akıllı telefon, tablet ve oyun konsolu depolama genişletme"],
    "cfa": ["CFexpress Type A destekli aynasız fotoğraf makineleri", "Yüksek bit oranlı 4K video ve S&Q (yavaş çekim) kayıtları",
            "Spor, doğa ve etkinlik fotoğrafçılığında uzun seri çekimler"],
    "cfb": ["CFexpress Type B destekli profesyonel aynasız ve sinema kameraları", "8K, 4K 120p ve RAW video kayıtları",
            "Spor ve vahşi yaşam fotoğrafçılığında uzun RAW seri çekimler"],
    "cfast": ["CFast yuvalı sinema ve yayın kameraları", "Yüksek bit oranlı profesyonel video kayıtları"],
    "okuyucu": ["Çekim sonrası fotoğraf ve videoların bilgisayara aktarılması", "Sahada laptop ile hızlı yedekleme",
                "Stüdyo ve post-prodüksiyon iş akışları"],
    "ssd": ["Fotoğraf ve video arşivlerinin yedeklenmesi", "Video projelerinin doğrudan SSD üzerinden düzenlenmesi",
            "Sahada çekim yedeği ve dosya taşıma"],
    "usb": ["Dosya taşıma ve yedekleme", "Bilgisayarlar arası hızlı veri aktarımı"],
    "set": ["Profesyonel fotoğraf ve video çekimleri", "Çekim sonrası hızlı veri aktarımı ve yedekleme"],
    "aksesuar": ["Depolama ve veri aktarım iş akışları", "Stüdyo, sahada çekim ve post-prodüksiyon"],
}
BILGI = {
    "sd": ("SD Kart Seçerken Nelere Dikkat Edilmeli?",
           "Video hız sınıfı (V30, V60, V90), kartın kayıt sırasında garanti ettiği en düşük sürekli yazma hızını gösterir. "
           "4K video için genellikle V30 yeterlidir; yüksek bit oranlı 4K, 6K ve uzun seri çekimler için V60 veya V90 önerilir. "
           "UHS-II kartlar ikinci bir pin sırası sayesinde daha yüksek hızlara ulaşır ve UHS-I yuvalarında da UHS-I hızında çalışır. "
           "Makinenizin kılavuzunda önerilen kart sınıfını kontrol etmenizi tavsiye ederiz."),
    "microsd": ("microSD Kart Seçerken Nelere Dikkat Edilmeli?",
                "Drone ve aksiyon kameralarda 4K kayıt için genellikle en az U3 / V30 sınıfı önerilir. A1 ve A2 uygulama performans sınıfları, "
                "kartın telefon ve tabletlerde uygulama çalıştırırken sunduğu rastgele okuma-yazma performansını gösterir. "
                "Satın almadan önce cihazınızın desteklediği en yüksek kapasiteyi kontrol etmenizi öneririz."),
    "cfa": ("CFexpress Type A Nedir?",
            "CFexpress Type A, SD karta yakın boyutta, PCIe/NVMe tabanlı yüksek hızlı bir kart standardıdır. Başta Sony Alpha ve Cinema Line "
            "olmak üzere CFexpress Type A destekli gövdelerde kullanılır; bu gövdelerin çoğunda aynı yuva SD kartları da kabul eder. "
            "Satın almadan önce makinenizin CFexpress Type A desteğini kontrol etmenizi öneririz."),
    "cfb": ("CFexpress Type B Nedir?",
            "CFexpress Type B, XQD ile aynı fiziksel boyuta sahip, PCIe/NVMe tabanlı yüksek hızlı bir kart standardıdır. Nikon, Canon, Panasonic "
            "ve bazı sinema kameralarının profesyonel gövdelerinde kullanılır. CFexpress 4.0 kartlar 2.0 yuvalarda da çalışır; bu durumda hız "
            "yuvanın desteklediği seviyede olur. Satın almadan önce makinenizin kart tipini kontrol etmenizi öneririz."),
    "cfast": ("CFast Nedir?",
              "CFast, SATA arayüzlü yüksek hızlı bir kart standardıdır ve özellikle Blackmagic, Canon Cinema EOS ve ARRI gibi profesyonel video "
              "kameralarında kullanılır. CompactFlash (CF) yuvalarıyla uyumlu değildir."),
    "okuyucu": ("Kart Okuyucu Neden Önemli?",
                "Yüksek hızlı bir kartın performansını bilgisayara aktarımda da görebilmek için kart okuyucunun ve bilgisayardaki portun "
                "aynı hız seviyesini desteklemesi gerekir. Aktarım hızı; kartın, okuyucunun ve bağlandığı portun en yavaşı ile sınırlıdır."),
    "ssd": ("Taşınabilir SSD'nin Avantajları",
            "SSD'ler hareketli parça içermediğinden klasik harici disklere göre çok daha hızlı, sessiz ve darbelere karşı daha dayanıklıdır. "
            "En yüksek hıza ulaşmak için SSD'nin bağlantı standardını destekleyen bir USB-C port kullanmanızı öneririz."),
    "usb": ("Kullanım Önerisi", "En yüksek aktarım hızı için belleği bilgisayarınızın USB 3.x portuna takmanızı öneririz."),
    "set": ("Neden Set?", "Kart ve okuyucunun aynı nesil ve hız sınıfında olması, kartın sunduğu yüksek hızdan aktarım sırasında da tam "
                         "olarak yararlanmanızı sağlar."),
    "aksesuar": ("Kullanım Önerisi", "Ürünü kullanacağınız kart, SSD veya cihazla uyumluluğunu ürün adı ve teknik özelliklerinden kontrol edebilirsiniz."),
}
IPUCU = {
    "kart": ["Kartı makineden çıkarmadan önce cihazı kapatın; kayıt sürerken kartı çıkarmak veri kaybına yol açabilir.",
             "Kartı formatlamadan önce çekimlerinizi en az iki farklı yere yedekleyin.",
             "Önemli çekimlerde çift kart yuvalı makinelerde yedekli (eş zamanlı) kayıt özelliğini kullanabilirsiniz.",
             "Kartları kutusunda ya da kart kılıfında; nemden, tozdan ve aşırı sıcaktan uzak saklayın."],
    "okuyucu": ["En yüksek hız için okuyucuyu USB hub yerine doğrudan bilgisayarın portuna takın.",
                "Kartı çıkarmadan önce işletim sisteminden \"güvenli çıkar\" işlemini yapın.",
                "Uzun kablolu uzatmalar yerine okuyucunun kendi kablosunu kullanın."],
    "ssd": ["SSD'yi bilgisayardan ayırmadan önce \"güvenli çıkar\" işlemini yapın.",
            "Önemli dosyalarınızı en az iki farklı ortamda yedekleyin.",
            "En yüksek hız için SSD'nin bağlantı standardını destekleyen bir USB-C port ve orijinal kablosunu kullanın."],
    "diger": ["Ürünü kullanacağınız cihazın bağlantı standardını kontrol edin.",
              "Kurulum ve kullanım sırasında üreticinin talimatlarını takip edin."],
}


def desteklenen(ad):
    a = kucuk(ad)
    l = []
    if re.search(r"cfexpress.{0,12}(type|tip)[ -]?b|cfx[_ ]?type b|type-?b", a):
        l.append("CFexpress Type B")
    if re.search(r"cfexpress.{0,12}(type|tip)[ -]?a|cfx[_ ]?type a|type-?a(?! /c)", a) and "usb type a" not in a:
        l.append("CFexpress Type A")
    if "cfast" in a:
        l.append("CFast 2.0")
    if re.search(r"micro ?sd", a):
        l.append("microSD")
    if re.search(r"(?<!micro)(?<!micro )\bsd\b|sdhc|sdxc", a):
        l.append("SD / SDHC / SDXC")
    return l


SSS = {
    "kart": [("Kartı ilk kullanımdan önce formatlamalı mıyım?",
              "Evet, en iyi performans ve güvenilirlik için kartı kullanacağınız cihazın kendi menüsünden formatlamanızı öneririz."),
             ("Makineme uyumlu olup olmadığını nasıl anlarım?",
              "Makinenizin kart yuvası tipini ve desteklediği hız sınıfını kılavuzdan kontrol edebilir ya da bize WhatsApp hattımızdan sorabilirsiniz.")],
    "okuyucu": [("Kart okuyucu hangi bilgisayarlarla çalışır?",
                 "Windows ve macOS bilgisayarlarla sürücü kurmadan çalışır; en yüksek hız için uygun USB portunu kullanmanız gerekir.")],
    "ssd": [("SSD'yi telefona veya tablete bağlayabilir miyim?",
             "USB-C destekli birçok telefon, tablet ve bilgisayarla kullanılabilir; cihazınızın harici depolama desteğini kontrol etmenizi öneririz.")],
    "diger": [],
}


def aciklama(ad, sku, t, b, tablo, marka_adi):
    kart_tipi = None
    vurgu_parca = []
    if b.get("kapasite") and t not in ("okuyucu", "aksesuar"):
        vurgu_parca.append(f"{b['kapasite']} kapasite")
    if b.get("okuma"):
        vurgu_parca.append(f"{b['okuma']} MB/sn'ye kadar {'aktarım' if t == 'ssd' else 'okuma'} hızı")
    if b.get("v"):
        vurgu_parca.append(f"V{b['v']} video hız sınıfı")
    elif b.get("xhiz"):
        vurgu_parca.append(f"{b['xhiz']} hız derecesi")
    vurgu = ("Öne çıkan özellikleri: " + ", ".join(vurgu_parca) + ".") if vurgu_parca else ""
    giris = [secim(sku, GIRIS[t]).format(ad=ad, vurgu=vurgu).strip(),
             secim(sku + "g", [f"{marka_adi} kalitesini Foto Ekspres güvencesiyle sunuyoruz; ürün Resmi Türkiye Garantili olarak gönderilir.",
                               f"Foto Ekspres olarak {marka_adi} ürünlerini garantili ve güvenli alışveriş imkânıyla sunuyoruz.",
                               "Ürün, Foto Ekspres güvencesiyle Resmi Türkiye Garantili olarak gönderilir."])]
    ozel = ozellik_satirlari(t, b, kart_tipi)
    if t in ("okuyucu", "set"):
        dk = desteklenen(ad)
        if dk and t == "okuyucu":
            ozel.insert(0, "Desteklenen kartlar: " + ", ".join(dk))
    out = [f'<div style="{STYLE}">', f"<div><strong>{esc(ad)}</strong></div>", BOS]
    out += [f"<div>{esc(x)}</div>" for x in giris] + [BOS]
    if ozel:
        out += ["<div><strong>Öne Çıkan Özellikler</strong></div>"] + [f"<div>{esc(x)}</div>" for x in ozel] + [BOS]
    baslik, metin = BILGI[t]
    out += [f"<div><strong>{esc(baslik)}</strong></div>", f"<div>{esc(metin)}</div>", BOS]
    if t in ("sd", "microsd", "cfa", "cfb", "cfast", "set") and b.get("kapasite"):
        kap = b["kapasite"]
        n = int(re.match(r"\d+", kap).group(0)) * (1024 if "TB" in kap else 1)
        if n <= 64:
            k = "Günlük fotoğraf çekimi, Full HD video ve ikinci yedek kart olarak kullanım için uygun bir kapasitedir."
        elif n <= 256:
            k = "RAW fotoğraf, 4K video ve seyahat çekimleri için dengeli bir kapasitedir; uzun bir günü kart değiştirmeden tamamlamanıza yardımcı olur."
        else:
            k = "Uzun 4K/8K video kayıtları, RAW video ve yoğun seri çekimler için geniş bir kapasite sunar; kart değiştirme ihtiyacını azaltır."
        out += ["<div><strong>Kapasite Hakkında</strong></div>", f"<div>{esc(kap)}: {esc(k)}</div>", BOS]
    if t == "okuyucu":
        dk = desteklenen(ad)
        if dk:
            out += ["<div><strong>Desteklenen Kart Tipleri</strong></div>"] + [f"<div>{esc(x)}</div>" for x in dk] + [BOS]
    out += ["<div><strong>Kullanım Alanları</strong></div>"] + [f"<div>{esc(x)}</div>" for x in KULLANIM[t]] + [BOS]
    kisa = re.sub(r"(?i)\s*\([^)]*\)|\s*\+\s*adaptör", "", ad)
    if b.get("kod"):
        kisa = kisa.replace(b["kod"], "").strip()
    kutu = []
    if t == "set":
        kutu = [f"1 adet {re.sub(r'\s*\([^)]*\)', '', p).strip()}" for p in ad.split(" + ")]
    else:
        kutu = [f"1 adet {kisa}"]
        if b.get("adaptor") and t == "microsd":
            kutu.append("SD adaptörü")
    out += ["<div><strong>Kutu İçeriği</strong></div>"] + [f"<div>{esc(x)}</div>" for x in kutu] + [BOS]
    teknik = [("Marka", marka_adi), ("Ürün tipi", TIP_AD[t])]
    if b.get("kapasite"):
        teknik.append(("Kapasite", b["kapasite"]))
    if b.get("okuma"):
        teknik.append(("Okuma / aktarım hızı" if t == "ssd" else "Okuma hızı", f"{b['okuma']} MB/sn'ye kadar"))
    if b.get("yazma"):
        teknik.append(("Yazma hızı", f"{b['yazma']} MB/sn'ye kadar"))
    sinif = [x for x in (b.get("uhs"), f"V{b['v']}" if b.get("v") else None, f"U{b['u']}" if b.get("u") else None,
                         f"A{b['a']}" if b.get("a") else None, "C10" if b.get("c10") else None) if x]
    if sinif:
        teknik.append(("Hız sınıfları", " / ".join(sinif)))
    if b.get("cfver") and t in ("cfa", "cfb", "set", "okuyucu"):
        teknik.append(("Standart", f"CFexpress {b['cfver']}"))
    if b.get("usb") or b.get("gbps"):
        teknik.append(("Bağlantı", " ".join(x for x in (b.get("usb"), f"{b['gbps']} Gbps" if b.get("gbps") else None) if x)))
    for k, v in tablo:
        if not any(k.lower() == x[0].lower() for x in teknik) and not re.search(r"(?i)okuma|yazma|kapasite", k) and len(teknik) < 11:
            teknik.append((k, v))
    if b.get("kod"):
        teknik.append(("Üretici kodu", b["kod"]))
    ip = IPUCU["kart"] if t in ("sd", "microsd", "cfa", "cfb", "cfast", "set") else IPUCU.get(t, IPUCU["diger"]) if t in ("okuyucu", "ssd") else IPUCU["diger"]
    out += ["<div><strong>Kullanım İpuçları</strong></div>"] + [f"<div>{esc(x)}</div>" for x in ip] + [BOS]
    out += ["<div><strong>Teknik Özellikler</strong></div>"] + [f"<div>{esc(k)}: {esc(v)}</div>" for k, v in teknik] + [BOS]
    sss = list(SSS["kart"] if t in ("sd", "microsd", "cfa", "cfb", "cfast", "set") else
               SSS["okuyucu"] if t == "okuyucu" else SSS["ssd"] if t == "ssd" else SSS["diger"])
    sss.append(("Ürün garantili mi?", "Evet, Foto Ekspres'te satılan tüm ürünler Resmi Türkiye Garantili olarak gönderilir."))
    out += ["<div><strong>Sık Sorulan Sorular</strong></div>"]
    for q, a in sss:
        out += [f"<div><strong>{esc(q)}</strong></div>", f"<div>{esc(a)}</div>"]
    out += [BOS, "<div><strong>Neden Foto Ekspres?</strong></div>"] + [f"<div>{x}</div>" for x in NEDEN] + ["</div>"]
    return "\n".join(out)


# ---------------------------------------------------------------- üretim
def uret(hedef_xml, hedef_csv, onizleme):
    kartlar = liste_oku()
    if not kartlar or len(kartlar) < 50:
        print("klas_kart: Klas listesi okunamadı")
        return None
    kartlar = [k for k in kartlar if k["fiyat"] > 0 and not any(re.search(p, kucuk(k["ad"])) for p in HARIC_AD)]
    kartlar.sort(key=lambda k: (marka(temiz_ad(k["ad"]))[0], tur(temiz_ad(k["ad"])), k["fiyat"]))
    urunler = []
    for n, k in enumerate(kartlar):
        tam = temiz_ad(k["ad"])
        ad = kisalt(tam)
        m_adi, m_kod = marka(ad)
        sku = f"FE-{m_kod}-{ILK_NO + n}"
        imgs, tablo = urun_oku(k["url"])
        time.sleep(0.7)
        t = tur(ad)
        b = bilgiler(tam, tablo)
        b["kod"] = bilgiler(ad, [])["kod"]
        fiyat = int(k["fiyat"] * (1 + MARJ / 100) + 0.5)
        urunler.append(dict(id="", name=ad, brand=m_adi, sku=sku, barcode="", price=str(fiyat), currency="TRY",
                            stock=str(STOK_VAR), availability="https://schema.org/InStock", category=GRUP,
                            description=aciklama(ad, sku, t, b, tablo, m_adi), status="passive", imgs=imgs,
                            _url=k["url"], _kaynak=k["fiyat"], _tur=t))
    os.makedirs(os.path.dirname(hedef_xml), exist_ok=True)
    satir = ['<?xml version="1.0" encoding="UTF-8"?>', "<products>"]
    for u in urunler:
        satir.append(" <product>")
        for a in ALANLAR:
            satir.append(f"  <{a}>{cdata(u[a])}</{a}>" if u[a] != "" else f"  <{a}/>")
        for i, g in enumerate(u["imgs"], 1):
            satir.append(f"  <image{i}>{cdata(g)}</image{i}>")
        satir.append(" </product>")
    satir.append("</products>")
    metin = "\n".join(satir) + "\n"
    ET.fromstring(metin.encode("utf-8"))
    open(hedef_xml, "w", encoding="utf-8").write(metin)
    with open(hedef_csv, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if onizleme:
            w.writerow(["sku", "ad", "tur", "klas_fiyat", "satis_fiyati", "gorsel", "aciklama_uzunlugu", "url"])
            for u in urunler:
                w.writerow([u["sku"], u["name"], u["_tur"], f"{u['_kaynak']:.2f}", u["price"], len(u["imgs"]),
                            len(re.sub(r"<[^>]+>", "", u["description"])), u["_url"]])
        else:
            w.writerow(["sku", "url"])
            for u in urunler:
                w.writerow([u["sku"], u["_url"]])
    print(f"klas_kart: {len(urunler)} ürün -> {hedef_xml}")
    return urunler


def calistir():
    if os.path.exists(ONAY):
        if not os.path.exists(CIKTI):
            uret(CIKTI, KAYNAK, onizleme=False)
    else:
        uret(TASLAK, TASLAK_LISTE, onizleme=True)


if __name__ == "__main__":
    calistir()
    sys.exit(0)
