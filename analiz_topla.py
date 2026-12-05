#!/usr/bin/env python3
"""Fiyat analizi için ham liste toplar: Foto Ekspres ve rakip sitelerin fotoğraf makinesi + lens kategorileri.

Çıktı: data/analiz/<site>_<tur>.csv (ad, fiyat, stok, url). Hiçbir ürün/fiyat değiştirilmez; sadece okuma.
Eşleştirme ve karşılaştırma ayrı yapılır (analiz_karsilastir.py).
"""
import csv
import os
import re
import time

import sync

KOK = os.path.dirname(os.path.abspath(__file__))
CIKTI = os.path.join(KOK, "data", "analiz")

# site: (tip, {tur: [aday url'ler]}) — aday listede ilk ürün döndüren adres kullanılır
KAYNAKLAR = {
    "klas": ("ideasoft", {
        "makine": ["https://www.klasfoto.com.tr/kategori/fotograf-makineleri"],
        "lens": ["https://www.klasfoto.com.tr/kategori/lensler-2"],
    }),
    "nova": ("ideasoft", {
        "makine": ["https://www.novafotograf.com/kategori/fotograf-makineleri"],
        "lens": ["https://www.novafotograf.com/kategori/lensler"],
    }),
    "ak": ("ideasoft2", {
        "makine": ["https://www.akelektronik.com/kategori/fotograf-makineleri",
                   "https://www.akelektronik.com/kategori/fotograf-makinesi",
                   "https://www.akelektronik.com/kategori/dijital-fotograf-makineleri"],
        "lens": ["https://www.akelektronik.com/kategori/lensler",
                 "https://www.akelektronik.com/kategori/lens",
                 "https://www.akelektronik.com/kategori/objektifler"],
    }),
    "fotografium": ("tsoft", {
        "makine": ["https://fotografium.com/fotograf-makineleri"],
        "lens_aynasiz": ["https://fotografium.com/aynasiz-makine-lensleri"],
        "lens_dslr": ["https://fotografium.com/dslr-makine-lensleri"],
    }),
}


def ideasoft_basit(url):
    """Görsel yolu şartı olmayan İdeaSoft liste okuyucu (Ak Elektronik şablonu için)."""
    import re
    kartlar, gorulen = [], set()
    for sayfa in range(1, 60):
        h = sync.getir(url + ("&" if "?" in url else "?") + f"tp={sayfa}")
        if h is None:
            return kartlar or None
        yeni = 0
        for p in re.split(r'<div[^>]+class="[^"]*\bshowcase\b(?![-_])[^"]*"', h)[1:]:
            m = re.search(r'showcase-title.*?<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', p, re.S)
            if not m or m.group(1) in gorulen:
                continue
            gorulen.add(m.group(1))
            yeni += 1
            f = re.search(r'showcase-price-new[^>]*>(.*?)</div>', p, re.S)
            stok_yok = bool(re.search(r"stokta yok|tükendi|gelince haber|no-stock", sync.temiz(p) + p, re.I))
            kartlar.append(dict(ad=sync.temiz(m.group(2)), url=m.group(1),
                                fiyat=sync.para(sync.temiz(f.group(1))) if f else 0.0, stok=not stok_yok))
        if yeni == 0:
            break
        time.sleep(1)
    return kartlar


def ak_kategoriler():
    """Ak Elektronik ana sayfasındaki kategori linklerinden makine/lens adaylarını bulur."""
    import re
    h = sync.getir("https://www.akelektronik.com/") or ""
    linkler = sorted(set(re.findall(r'href="((?:https://www\.akelektronik\.com)?/kategori/[^"?#]+)"', h)), key=len)
    tam = lambda u: u if u.startswith("http") else "https://www.akelektronik.com" + u
    makine = [tam(u) for u in linkler if re.search(r"makine", u) and not re.search(r"aksesuar|canta|kilif|aski|tripod|lens", u)]
    lens = [tam(u) for u in linkler if re.search(r"lens|objektif", u) and not re.search(r"aksesuar|canta|kilif|kapak|filtre|parasoley|telefon|drone|adaptor", u)]
    print("ak makine adaylari:", makine[:8])
    print("ak lens adaylari:", lens[:8])
    return makine, lens


def main():
    os.makedirs(CIKTI, exist_ok=True)
    ozet = []
    m, l = ak_kategoriler()
    KAYNAKLAR["ak"][1]["makine"] = m[:4] + KAYNAKLAR["ak"][1]["makine"]
    KAYNAKLAR["ak"][1]["lens"] = l[:4] + KAYNAKLAR["ak"][1]["lens"]
    # Ak Elektronik'te makineler alt kategorilere dağınık: hepsi birleştirilir
    KAYNAKLAR["ak"][1]["makine_tum"] = ["BIRLESTIR"] + [u for u in m if not re.search(r"sipsak|instax", u)]
    for site, (tip, turler) in KAYNAKLAR.items():
        oku = {"ideasoft": sync.ideasoft_liste, "ideasoft2": ideasoft_basit}.get(tip, sync.tsoft_liste)
        for tur, adaylar in turler.items():
            if os.path.exists(os.path.join(CIKTI, f"{site}_{tur}.csv")) and os.environ.get("HEPSI") != "1":
                ozet.append(f"{site} {tur}: önceki liste kullanıldı")
                continue
            kartlar, kullanilan = None, ""
            if adaylar and adaylar[0] == "BIRLESTIR":
                hepsi, gorulen = [], set()
                for url in adaylar[1:]:
                    for c in oku(url) or []:
                        if c["url"] not in gorulen:
                            gorulen.add(c["url"])
                            hepsi.append(c)
                kartlar, kullanilan, adaylar = hepsi, "birleşik: " + ", ".join(adaylar[1:]), []
            for url in adaylar:
                k = oku(url)
                if k:
                    kartlar, kullanilan = k, url
                    break
            yol = os.path.join(CIKTI, f"{site}_{tur}.csv")
            if not kartlar:
                ozet.append(f"{site} {tur}: OKUNAMADI ({', '.join(adaylar)})")
                continue
            with open(yol, "w", encoding="utf-8", newline="") as f:
                w = csv.writer(f)
                w.writerow(["ad", "fiyat", "stok", "url"])
                for c in kartlar:
                    w.writerow([c["ad"], f'{c["fiyat"]:.2f}', 1 if c["stok"] else 0, c["url"]])
            ozet.append(f"{site} {tur}: {len(kartlar)} ürün ({sum(1 for c in kartlar if c['stok'])} stokta) <- {kullanilan}")
            time.sleep(1)
    with open(os.path.join(CIKTI, "ozet.txt"), "w", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M UTC\n", time.gmtime()) + "\n".join(ozet) + "\n")
    print("\n".join(ozet))


if __name__ == "__main__":
    main()
