# Foto Ekspres - Meta katalog reklam gorselleri
# Meta katalog beslemesindeki stoktaki urunler icin 1080x1080 markali gorsel uretir
# ve Meta'ya ek veri akisi olarak verilecek CSV'yi (id,image_link) yazar.
import os, re, io, sys, csv, html, hashlib, json, concurrent.futures as cf
import urllib.request
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy import ndimage

FEED = os.environ.get('META_FEED', 'https://www.fotoekspres.com/output/6513187162')
OUT = os.environ.get('OUT_DIR', 'site')
BASE = os.environ.get('BASE_URL', 'https://fotoekspres.github.io/fotoekspres-sync')
CACHE = os.environ.get('CACHE_DIR', 'gorsel_cache')
FONT_DIR = os.environ.get('FONT_DIR', '/usr/share/fonts/opentype/inter/')
LIMIT = int(os.environ.get('LIMIT', '0'))
UCRETSIZ_KARGO_SINIRI = 3999.0
SURUM = 'v1'  # tasarim degisirse artir -> tum gorseller yeniden uretilir

W = 1080; BLUE = (0, 102, 214); INK = (17, 17, 20)
_FC = {}
def font(w, s):
    if w not in _FC:
        import glob
        p = FONT_DIR + f'Inter-{w}.otf'
        if not os.path.exists(p):
            c = glob.glob(f'/usr/share/fonts/**/Inter*-{w}.*', recursive=True) or glob.glob(f'/usr/share/fonts/**/Inter-{w}*.*', recursive=True)
            p = c[0] if c else 'DejaVuSans-Bold.ttf'
        _FC[w] = p
    return ImageFont.truetype(_FC[w], s)
UA = {'User-Agent': 'Mozilla/5.0 FotoEkspresGorsel/1.0'}

def get(url, timeout=40):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r: return r.read()

def tag(it, name):
    m = re.search(rf'<{name}>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</{name}>', it, re.S)
    return html.unescape(m.group(1).strip()) if m else ''

def kisa_ad(t):
    t = re.sub(r'\(?\s*(Resmi\s+)?(Sony\s+|Canon\s+|Nikon\s+|DJI\s+)?T[üu]rkiye\s+Garantili\s*\)?', '', t, flags=re.I)
    t = re.sub(r'\s+', ' ', t).strip(' -,')
    return t

def cutout(data):
    im = Image.open(io.BytesIO(data)).convert('RGB')
    if max(im.size) > 1400: im.thumbnail((1400, 1400))
    a = np.asarray(im).astype(np.int16)
    near = (a.min(axis=2) > 222) & ((a.max(axis=2) - a.min(axis=2)) < 16)
    lab, n = ndimage.label(near)
    edge = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    edge = edge[edge > 0]
    bgmask = np.isin(lab, edge)
    alpha = Image.fromarray(((~bgmask) * 255).astype('uint8')).filter(ImageFilter.GaussianBlur(1.2))
    rgba = im.convert('RGBA'); rgba.putalpha(alpha)
    bb = alpha.point(lambda v: 255 if v > 20 else 0).getbbox()
    return rgba.crop(bb) if bb else rgba

def wrap(d, text, f, maxw):
    words = text.split(); lines = []; cur = ''
    for wd in words:
        t = (cur + ' ' + wd).strip()
        if d.textlength(t, font=f) <= maxw: cur = t
        else:
            if cur: lines.append(cur)
            cur = wd
    lines.append(cur); return lines

def fit_lines(d, name, maxw):
    for size in (50, 44, 40):
        f = font('Bold', size); ls = wrap(d, name, f, maxw)
        if len(ls) <= 2: return f, ls
    f = font('Bold', 40); ls = wrap(d, name, f, maxw)[:2]
    while d.textlength(ls[1] + '…', font=f) > maxw and ' ' in ls[1]: ls[1] = ls[1].rsplit(' ', 1)[0]
    ls[1] += '…'; return f, ls

def kart(img_data, name, price):
    g = np.linspace(0, 1, W)[:, None]
    top = np.array([246, 247, 249]); bot = np.array([226, 229, 234])
    arr = (top + (bot - top) * g[..., None]).repeat(W, axis=1).astype('uint8')
    bg = Image.fromarray(arr).convert('RGBA'); d = ImageDraw.Draw(bg)
    # sol ust: FOTO EKSPRES
    fp = font('Bold', 30); w1 = d.textlength('FOTO', font=fp); w2 = d.textlength(' EKSPRES', font=fp)
    d.rounded_rectangle([56, 52, 56 + w1 + w2 + 52, 110], 29, fill=INK)
    d.text((82, 63), 'FOTO', font=fp, fill=(90, 165, 255)); d.text((82 + w1, 63), ' EKSPRES', font=fp, fill=(255, 255, 255))
    # sag ust rozet
    fbd = font('Bold', 26); bt = 'RESMİ TÜRKİYE GARANTİLİ'; bw_ = d.textlength(bt, font=fbd)
    bx1 = W - 56; bx0 = bx1 - (bw_ + 92); d.rounded_rectangle([bx0, 52, bx1, 110], 29, fill=BLUE)
    d.ellipse([bx0 + 16, 63, bx0 + 52, 99], fill=(255, 255, 255))
    d.line([(bx0 + 25, 81), (bx0 + 32, 89), (bx0 + 44, 73)], fill=BLUE, width=4, joint='curve')
    d.text((bx0 + 64, 66), bt, font=fbd, fill=(255, 255, 255))
    # kart olculeri
    cx0, cx1 = 60, 1020
    ft, lines = fit_lines(d, name, cx1 - cx0 - 90)
    ch = 30 + len(lines) * (ft.size + 8) + 58 + 48 + 34
    cy1 = 1022; cy0 = cy1 - ch
    # urun
    p = cutout(img_data); box = (90, 135, 990, cy0 - 34); bw, bh = box[2] - box[0], box[3] - box[1]
    s = min(bw / p.width, bh / p.height); p = p.resize((max(1, int(p.width * s)), max(1, int(p.height * s))), Image.LANCZOS)
    px = box[0] + (bw - p.width) // 2; py = box[1] + (bh - p.height) // 2
    sh = Image.new('RGBA', (W, W), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([px + p.width * 0.15, py + p.height - 14, px + p.width * 0.85, py + p.height + 22], fill=(0, 0, 0, 70))
    bg.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14))); bg.alpha_composite(p, (px, py))
    # alt kart
    cs = Image.new('RGBA', (W, W), (0, 0, 0, 0))
    ImageDraw.Draw(cs).rounded_rectangle([cx0, cy0 + 6, cx1, cy1 + 6], 30, fill=(0, 0, 0, 40))
    bg.alpha_composite(cs.filter(ImageFilter.GaussianBlur(10))); d = ImageDraw.Draw(bg)
    d.rounded_rectangle([cx0, cy0, cx1, cy1], 30, fill=(255, 255, 255)); d.rounded_rectangle([cx0, cy0, cx0 + 12, cy1], 6, fill=BLUE)
    y = cy0 + 30
    for ln in lines: d.text((cx0 + 48, y), ln, font=ft, fill=INK); y += ft.size + 8
    fl = font('Bold', 30); yy = y + 8
    d.ellipse([cx0 + 48, yy + 2, cx0 + 80, yy + 34], fill=BLUE)
    d.line([(cx0 + 56, yy + 18), (cx0 + 62, yy + 25), (cx0 + 73, yy + 11)], fill=(255, 255, 255), width=4, joint='curve')
    d.text((cx0 + 92, yy), 'Resmi Türkiye Garantili', font=fl, fill=BLUE); y += 58
    fc = font('SemiBold', 26); x = cx0 + 48
    etiketler = (['Ücretsiz Kargo'] if price >= UCRETSIZ_KARGO_SINIRI else []) + ['Sirkeci Mağazadan Teslim']
    for e in etiketler:
        tw = d.textlength(e, font=fc); d.rounded_rectangle([x, y, x + tw + 40, y + 48], 24, fill=(236, 238, 242))
        d.text((x + 20, y + 9), e, font=fc, fill=INK); x += tw + 56
    out = io.BytesIO(); bg.convert('RGB').save(out, 'JPEG', quality=82, optimize=True, progressive=True)
    return out.getvalue()

def isle(u):
    pid, name, img, price = u
    key = hashlib.md5(f'{SURUM}|{name}|{img}|{price >= UCRETSIZ_KARGO_SINIRI}'.encode()).hexdigest()[:12]
    cpath = os.path.join(CACHE, f'{pid}_{key}.jpg')
    try:
        if os.path.exists(cpath): data = open(cpath, 'rb').read()
        else:
            data = kart(get(img), kisa_ad(name), price)
            for old in os.listdir(CACHE):
                if old.startswith(f'{pid}_') and old != os.path.basename(cpath): os.remove(os.path.join(CACHE, old))
            open(cpath, 'wb').write(data)
        open(os.path.join(OUT, 'meta', f'{pid}.jpg'), 'wb').write(data)
        return pid, f'{key}', None
    except Exception as e:
        return pid, None, str(e)[:120]

def main():
    os.makedirs(os.path.join(OUT, 'meta'), exist_ok=True); os.makedirs(CACHE, exist_ok=True)
    x = get(FEED, 120).decode('utf-8', 'ignore')
    urunler = []
    for it in re.findall(r'<item>(.*?)</item>', x, re.S):
        if 'in stock' not in tag(it, 'g:availability'): continue
        pid = tag(it, 'g:id'); img = tag(it, 'g:image_link'); name = tag(it, 'title')
        pr = tag(it, 'g:sale_price') or tag(it, 'g:price')
        try: price = float(pr.split()[0])
        except Exception: price = 0.0
        if pid and img and name: urunler.append((pid, name, img, price))
    if LIMIT: urunler = urunler[:LIMIT]
    print('stoktaki urun:', len(urunler))
    ok, hata = [], []
    with cf.ThreadPoolExecutor(8) as ex:
        for pid, key, err in ex.map(isle, urunler):
            (ok if key else hata).append((pid, key or err))
    with open(os.path.join(OUT, 'meta_gorsel.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['id', 'image_link'])
        for pid, key in ok: w.writerow([pid, f'{BASE}/meta/{pid}.jpg?v={key}'])
    open(os.path.join(OUT, 'index.html'), 'w').write('<meta charset="utf-8">Foto Ekspres katalog gorselleri')
    json.dump({'uretilen': len(ok), 'hata': len(hata), 'hatalar': hata[:50]},
              open(os.path.join(OUT, 'meta_gorsel_durum.json'), 'w'), ensure_ascii=False, indent=1)
    print('uretilen:', len(ok), 'hata:', len(hata))

if __name__ == '__main__':
    main()
