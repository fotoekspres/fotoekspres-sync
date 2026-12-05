#!/usr/bin/env python3
"""Fiyat analizi için ham liste toplar: Foto Ekspres ve rakip sitelerin fotoğraf makinesi + lens kategorileri.

Çıktı: data/analiz/<site>_<tur>.csv (ad, fiyat, stok, url). Hiçbir ürün/fiyat değiştirilmez; sadece okuma.
Eşleştirme ve karşılaştırma ayrı yapılır (analiz_karsilastir.py).
"""
import csv
import os
import time

import sync

KOK = os.path.dirname(os.path.abspath(__file__))
CIKTI = os.path.join(KOK, "data", "analiz")

# site: (tip, {tur: [aday url'ler]}) — aday listede ilk ürün döndüren adres kullanılır
KAYNAKLAR = {
    "fotoekspres": ("ideasoft", {
        "makine": ["https://www.fotoekspres.com/kategori/fotograf-makineleri"],
        "lens": ["https://www.fotoekspres.com/kategori/lensler"],
    }),
    "klas": ("ideasoft", {
        "makine": ["https://www.klasfoto.com.tr/kategori/fotograf-makineleri"],
        "lens": ["https://www.klasfoto.com.tr/kategori/lensler-2"],
    }),
    "nova": ("ideasoft", {
        "makine": ["https://www.novafotograf.com/kategori/fotograf-makineleri"],
        "lens": ["https://www.novafotograf.com/kategori/lensler"],
    }),
    "ak": ("ideasoft", {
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


def main():
    os.makedirs(CIKTI, exist_ok=True)
    ozet = []
    for site, (tip, turler) in KAYNAKLAR.items():
        oku = sync.ideasoft_liste if tip == "ideasoft" else sync.tsoft_liste
        for tur, adaylar in turler.items():
            kartlar, kullanilan = None, ""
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
