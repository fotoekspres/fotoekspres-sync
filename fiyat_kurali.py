#!/usr/bin/env python3
"""Yeni fiyat kuralı (Sony / Canon / Nikon fotoğraf makinesi + lens) — Aralık 2026.

Kural:
  - Maliyet = stokta olan en ucuz resmi satıcının fiyatı (Klas, Nova, Fotografium, Ak Elektronik).
    Nikon ürünlerinde Nova hesaba katılmaz.
  - Satış fiyatı = maliyet x 1,047 (%3 kart komisyonu + %1,5 reklam; başa baş), tam TL.
Fiyat DEĞİŞTİRİLMEZ (normal fiyat kalır), ürün "Claude kontrolü" listesine yazılır:
  - En ucuz satıcı, 2. satıcıdan %10'dan fazla ucuzsa (hatalı / kampanya fiyatı olabilir)
  - Eşleşme yaklaşıksa (ör. kit lensi farklı olabilir)
  - Yeni fiyat normal fiyattan %20'den fazla farklıysa (uygulama anında, klas_stok.py / sync.py içinde)
Hiçbir satıcıda stok yoksa normal fiyat kalır.

Çalışma: fiyat_kurali.yml her sabah önce analiz_topla.py (HEPSI=1) ile rakip listelerini toplar, sonra bu dosya
data/fiyat_kurali.csv'yi üretir. klas_stok.py (Sony/Canon Excel) ve sync.py (KLAS NİKON) bu dosyayı okuyup fiyatı uygular.
Güvenlik: dosya 2 günden eskiyse hiç kullanılmaz (normal fiyatlara dönülür). O gün okunamayan rakip listesi hesaba katılmaz.
Ürün listesi: data/fiyat_kurali_urunler.csv (sku, tur, ad). Bir ürünü kuraldan çıkarmak için satırını silmek yeterli.
"""
import calendar
import collections
import csv
import os
import re
import time

KOK = os.path.dirname(os.path.abspath(__file__))
ANALIZ = os.path.join(KOK, "data", "analiz")
URUNLER = os.path.join(KOK, "data", "fiyat_kurali_urunler.csv")
SONUC = os.path.join(KOK, "data", "fiyat_kurali.csv")
RAPOR = os.path.join(KOK, "rapor", "fiyat_kurali.txt")
CARPAN = 1.047
ESIK = 10.0          # en ucuz, 2.den bu yüzdeden fazla ucuzsa -> kontrol
SAPMA = 20.0         # yeni fiyat normal fiyattan bu yüzdeden fazla farklıysa -> kontrol (uygulamada)
GECERLILIK = 2 * 86400
SITE = {"klas": "Klas", "nova": "Nova", "fotografium": "Fotografium", "ak": "Ak Elektronik"}
DOSYALAR = {"klas": ["klas_makine", "klas_lens"], "nova": ["nova_makine", "nova_lens"],
            "fotografium": ["fotografium_makine", "fotografium_lens_aynasiz", "fotografium_lens_dslr"],
            "ak": ["ak_makine_tum", "ak_lens"]}

# ---------------------------------------------------------------- ürün adı eşleştirme
TR = str.maketrans('ıİşŞğĞüÜöÖçÇâ', 'iissgguuoocca')
MARKA = ('sony', 'canon', 'nikon')
UCUNCU = ('sigma', 'tamron', 'samyang', 'viltrox', 'tokina', 'zeiss', 'laowa', 'ttartisan', '7artisans', 'meike', 'yongnuo')
ROMA = {'ii', 'iii', 'iv', 'v', 'vi', 'vii'}
LENS_SERI = {'ds', 'vcm', 'tc', 'gm', 'g', 'l', 's', 'macro', 'za', 'pz', 'dx', 'fisheye', 'se', 'stm', 'usm', 'oss', 'vr', 'is', 'mp', 'dc', 'cine'}
AKSESUAR = re.compile(r'(?i)parasoley|hood|kapak|batarya|battery|sarj|adapt|cevirici|filtre|filter|kilif|canta|grip|vizor|kumanda|'
                      r'kablo|tripod|mikrofon|flas|speedlite|yazici|kartus|kagit|dürbün|durbun|monitor|kafes|strap|aski|'
                      r'yedek|temizlik|ekran koruyucu|lens cap|okuyucu|kart|ikinci el|2\. ?el|teshir|outlet|yenilenmis|refurb')


def norm(s):
    s = (s or '').translate(TR).lower().replace('α', 'a')
    s = re.sub(r'\(([^)]*)\)', lambda m: ' ' if re.search(r'geri|iade|odeme|tl|₺|kampanya|hediye', m.group(1)) else ' ' + m.group(1) + ' ', s)
    s = re.sub(r'\bmark\s*([ivx]+)\b', r' \1 ', s)
    s = re.sub(r'\bmk\s*([ivx]+)\b', r' \1 ', s)
    s = re.sub(r'\bmarkii\b', ' ii ', s)
    s = s.replace('f /', 'f/').replace('f / ', 'f/')
    s = re.sub(r'1\s*:\s*(\d)', r'f/\1', s)
    s = re.sub(r'(\d),(\d)', r'\1.\2', s)
    s = re.sub(r'(\d+)\s*-\s*(\d+)\s*mm', r'\1-\2mm', s)
    s = re.sub(r'(?<![\d.,/])\b(\d{1,3})-(\d{2,3})\b(?!\s*mm)(?![\d.,])', r'\1-\2mm', s)
    s = re.sub(r'(\d+)\s+mm\b', r'\1mm', s)
    s = re.sub(r'\b(\d+(?:-\d+)?)mm', r' \1mm ', s)
    s = re.sub(r'\bf\s*/?\s*(\d+(?:\.\d+)?)(?:\s*-\s*(\d+(?:\.\d+)?))?', lambda m: f' f{m.group(1)}' + (f'-{m.group(2)}' if m.group(2) else '') + ' ', s)
    s = re.sub(r'\b(ii|iii)c\b', r'\1 c', s)
    s = re.sub(r'(\d)(ii|iii|iv|vi|v)\b', r'\1 \2', s)
    s = re.sub(r'\bz\s+(fc|f|r|\d{1,2})\b(?![-\d.])', r'z\1', s)
    s = re.sub(r'\beos\s+(r|rp)\b(?!\d)', r'eos-\1', s)
    s = re.sub(r'\b(f\d+(?:\.\d+)?(?:-\d+(?:\.\d+)?)?)l\b', r'\1 l', s)  # f/2.8L -> f2.8 l
    return re.sub(r'[^a-z0-9.\-/+ ]', ' ', s)


def tokenlar(s):
    return [t.strip('.-/') for t in norm(s).split() if t.strip('.-/')]


def marka(ad):
    t = tokenlar(ad)
    for x in t[:3]:
        if x in MARKA:
            return x
        if x == 'nikkor':
            return 'nikon'
    return ''


def ucuncu(ad):
    t = set(tokenlar(ad))
    return next((u for u in UCUNCU if u in t), '')


def lens_anahtar(ad):
    t = tokenlar(ad)
    fl = next((x[:-2] for x in t if re.fullmatch(r'\d+(-\d+)?mm', x)), None)
    if not fl:
        if any(x in ('teleconverter', 'extender') or x.startswith('sel') and 'tc' in x for x in t):
            m = re.search(r'(1\.4|2\.0|2)x', norm(ad))
            return ('tc', m.group(1).replace('2.0', '2') if m else '?')
        return None
    ap = next((x for x in t if re.fullmatch(r'f\d+(\.\d+)?(-\d+(\.\d+)?)?', x)), '')
    ap = re.sub(r'\.0\b', '', ap)
    seri = frozenset(x for x in t if x in LENS_SERI or x in ROMA)
    # versiyon ve önemli seri işaretleri; montaj (fe/e/rf/rf-s/ef/z/dx)
    mont = next((x for x in t if x in ('fe', 'e', 'rf', 'rf-s', 'ef', 'ef-s', 'ef-m', 'z', 'af-s', 'af-p', 'f')), '')
    if mont in ('rf', 'rf-s', 'ef', 'ef-s') and 'z' in t:
        seri = seri | {'canon-z'}
    return ('lens', fl, ap, frozenset(seri & {'gm', 'g', 'l', 's', 'macro', 'za', 'pz', 'dx', 'fisheye', 'se', 'ii', 'iii', 'iv', 'cine', 'ds', 'vcm', 'tc', 'canon-z'}), mont)


MODEL_HARF = {'zf', 'zfc', 'rp', 'zr', 'eos-r', 'eos-rp'}


def makine_anahtar(ad):
    t = tokenlar(ad)
    # model: marka/eos/alpha/lumix sonrası ilk rakamlı (mm/f olmayan) token
    i0 = next((i for i, x in enumerate(t) if (re.search(r'\d', x) or x in MODEL_HARF) and not re.fullmatch(r'\d+(-\d+)?mm|f\d.*|\d+(\.\d+)?x|\d{4,}', x)), None)
    if i0 is None:
        return None
    model = [t[i0]]
    if i0 > 0 and t[i0 - 1] in ('zv', 'a', 'z'):
        model.insert(0, t[i0 - 1])
    for x in t[i0 + 1:i0 + 3]:
        if x in ROMA or x in ('c', 'r', 's', 'v', 'cii'):
            model.append(x)
        else:
            break
    m = ''.join(model).replace('-', '')
    m = re.sub(r'^alpha', 'a', m).replace('eos-', '')
    if m.startswith('ilce'):
        pass
    fls = frozenset(x[:-2] for x in t if re.fullmatch(r'\d+(-\d+)?mm', x))
    aps = frozenset(re.sub(r'\.0\b', '', x) for x in t if re.fullmatch(r'f\d+(\.\d+)?(-\d+(\.\d+)?)?', x))
    paket = 'paket' if re.search(r'creator|vlog(ger)?\s*(kit|set)|ultimate|baslangic|travel|seyahat|seti\b|kit dahil', norm(ad)) else ''
    return ('makine', m + paket, fls, ucuncu(ad), aps)


def anahtar(ad, tur):
    """(sıkı, gevşek) anahtar. Gevşek: lenste montaj, makinede kit lens diyaframı yok sayılır."""
    b = marka(ad)
    if not b:
        return None, None
    k = lens_anahtar(ad) if tur == 'lens' else makine_anahtar(ad)
    if not k:
        return None, None
    if k[0] == 'tc':
        return (b,) + k, (b,) + k
    return (b,) + k, (b,) + k[:-1]


# ---------------------------------------------------------------- hesap
def taze_listeler():
    """Bu sabah başarıyla okunan rakip listeleri (data/analiz/ozet.txt'de 'N ürün (' yazanlar)."""
    yol = os.path.join(ANALIZ, "ozet.txt")
    if not os.path.exists(yol):
        return set()
    taze = set()
    for satir in open(yol, encoding="utf-8"):
        m = re.match(r"(\w+) (\w+): \d+ ürün \(", satir)
        if m:
            taze.add(f"{m.group(1)}_{m.group(2)}")
    return taze


def rakip_oku(taze):
    out = collections.defaultdict(list)
    for site, fl in DOSYALAR.items():
        for f in fl:
            p = os.path.join(ANALIZ, f"{f}.csv")
            if f not in taze or not os.path.exists(p):
                continue
            tur = "lens" if "lens" in f else "makine"
            for r in csv.DictReader(open(p, encoding="utf-8")):
                if not marka(r["ad"]) or AKSESUAR.search(norm(r["ad"])) or ucuncu(r["ad"]) and tur == "lens":
                    continue
                k = anahtar(r["ad"], tur)
                if not k[0]:
                    continue
                out[site].append(dict(ad=r["ad"], fiyat=float(r["fiyat"] or 0), stok=r["stok"] == "1", url=r["url"], k=k[0], g=k[1]))
    return out


def en_iyi(lst):
    st = [x for x in lst if x["stok"] and x["fiyat"] > 0]
    al = st or [x for x in lst if x["fiyat"] > 0]
    return min(al, key=lambda x: x["fiyat"]) if al else None


def hesapla():
    taze = taze_listeler()
    R = rakip_oku(taze)
    siteler = {s for s in R if R[s]}
    ik = collections.defaultdict(lambda: collections.defaultdict(list))
    ig = collections.defaultdict(lambda: collections.defaultdict(list))
    for s, v in R.items():
        for x in v:
            ik[x["k"]][s].append(x)
            ig[x["g"]][s].append(x)
    tarih = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
    satirlar, kontrol, stoksuz = [], [], []
    for u in csv.DictReader(open(URUNLER, encoding="utf-8")):
        k, g = anahtar(u["ad"], u["tur"])
        if not k:
            continue
        yaklasik = k not in ik and g in ig
        grup = ik.get(k) or ig.get(g) or {}
        haric = {"nova"} if k[0] == "nikon" else set()
        per = {s: en_iyi(grup.get(s, [])) for s in SITE}
        stk = sorted((x["fiyat"], s) for s, x in per.items() if x and x["stok"] and s not in haric)
        bayiler = " | ".join(f"{SITE[s]} {round(f)}" for f, s in stk)
        if not stk:
            stoksuz.append(f"{u['sku']} {u['ad']}")
            continue
        m, s = stk[0]
        yeni = int(m * CARPAN + 0.5)
        durum = "uygula"
        if yaklasik:
            durum = "kontrol: eşleşme yaklaşık"
        elif len(stk) >= 2 and (stk[1][0] - m) / stk[1][0] * 100 > ESIK:
            durum = f"kontrol: en ucuz 2.den %{(stk[1][0] - m) / stk[1][0] * 100:.0f} düşük"
        satirlar.append(dict(sku=u["sku"], ad=u["ad"], fiyat=yeni, maliyet=round(m), kaynak=SITE[s], durum=durum,
                             bayiler=bayiler, tarih=tarih))
        if durum != "uygula":
            kontrol.append(f"{u['sku']} {u['ad']}: {durum} ({bayiler})")
    if len(siteler) < 2:
        print(f"fiyat_kurali: sadece {len(siteler)} rakip okunabildi, dosya güncellenmedi")
        open(RAPOR, "w", encoding="utf-8").write(f"{tarih} UTC\nHATA: rakip listeleri okunamadı (okunan: {', '.join(sorted(siteler)) or 'yok'}). "
                                                 "Dünkü fiyatlar 2 gün geçerli; sonra normal fiyatlara dönülür.\n")
        return 0
    with open(SONUC, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["sku", "ad", "fiyat", "maliyet", "kaynak", "durum", "bayiler", "tarih"])
        w.writeheader()
        w.writerows(satirlar)
    uyg = [r for r in satirlar if r["durum"] == "uygula"]
    kc = collections.Counter(r["kaynak"] for r in uyg)
    rapor = [f"{tarih} UTC",
             f"Okunan rakip listeleri: {', '.join(sorted(taze))}",
             f"Kural uygulanacak: {len(uyg)} ürün (maliyet kaynağı: " + ", ".join(f"{k} {v}" for k, v in kc.most_common()) + ")",
             f"Claude kontrolü (fiyat değişmez): {len(kontrol)} ürün",
             f"Rakipte stok yok (normal fiyat): {len(stoksuz)} ürün",
             "", "Claude kontrolü:"] + kontrol + ["", "Rakipte stok yok:"] + stoksuz
    os.makedirs(os.path.dirname(RAPOR), exist_ok=True)
    open(RAPOR, "w", encoding="utf-8").write("\n".join(rapor) + "\n")
    print("\n".join(rapor[:5]))
    return 0


# ---------------------------------------------------------------- uygulama (klas_stok.py ve sync.py kullanır)
def yukle():
    """{sku: satır} — sadece 'uygula' durumundaki ve 2 günden yeni satırlar. Dosya yoksa / eskiyse boş."""
    if not os.path.exists(SONUC):
        return {}
    out = {}
    for r in csv.DictReader(open(SONUC, encoding="utf-8")):
        try:
            yas = time.time() - calendar.timegm(time.strptime(r["tarih"], "%Y-%m-%d %H:%M"))
        except ValueError:
            continue
        if yas > GECERLILIK:
            return {}
        out[r["sku"]] = r
    return out


def fiyat(kurallar, sku, normal):
    """(uygulanacak fiyat, not). Not None değilse rapora yazılmalı."""
    r = kurallar.get(sku)
    if not r or not normal or normal <= 0:
        return normal, None
    if r["durum"] != "uygula":
        return normal, None
    yeni = int(r["fiyat"])
    if abs(yeni - normal) / normal * 100 > SAPMA:
        return normal, f"{sku} {r['ad']}: kural fiyatı {yeni} normal fiyattan ({normal}) %{SAPMA:.0f}+ farklı, uygulanmadı — Claude kontrolü ({r['bayiler']})"
    return yeni, ""


if __name__ == "__main__":
    raise SystemExit(hesapla())
