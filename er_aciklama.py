#!/usr/bin/env python3
"""Erdijital'den gelen YENİ ürünler için Foto Ekspres'e özgü uzun açıklama yazar.

Kaynak metnin paragrafları kullanılmaz. Kaynaktan sadece olgular alınır: özellik başlıkları,
teknik değerler, uyumlu modeller ve kutu içeriği. Giriş, bilgi, kullanım alanları, ipuçları
ve SSS metinleri ürün tipine göre Foto Ekspres tarafından yazılmıştır.
"""
import hashlib
import html as _html
import re

STYLE = "text-align:center;color:#000000;font-family:helvetica, arial, sans-serif;font-size:14pt;"
BOS = "<div>&nbsp;</div>"
NEDEN = ["Resmi Türkiye Garantili ürün", "14 gün içinde ücretsiz iade ve değişim",
         "İstanbul içi kurye ile aynı gün teslimat imkânı", "Sirkeci mağazamızda uzman destek",
         "Havale/EFT ile ödeme seçeneği"]
YASAK = re.compile(r"(?i)er[\s\-_.]*dijital|seo|meta açıklama|anahtar kelime|ürün başlığı|kargo|taksit|garanti|"
                   r"fiyat|whatsapp|https?://|www\.|sepete|kampanya|indirim|stoklarla|neden foto ekspres|"
                   r"iade|havale|sirkeci|kurye|mağaza")
SEKSIYON = {
    "teknik": r"^(teknik özellik(ler)?|teknik veriler|teknik bilgiler|ürün özellikleri|özellikler|spesifikasyon(lar)?)$",
    "kutu": r"^(kutu içeriği|paket içeriği|paketleme listesi|teslimat kapsamı|kutuda neler var\??|set içeriği)$",
    "uyum": r"^(uyumluluk|uyumlu (kamera )?modeller(i)?|uyumlu cihazlar|uyumlu lensler)$",
    "one": r"^(öne çıkan özellikler|başlıca özellikler|temel özellikler)$",
    "kullanim": r"^(kullanım alanları|geniş kullanım alanı|kimler için uygun\??)$",
    "atla": r"^(ürün açıklaması|açıklama|ürün başlığı için seo önerisi|seo.*|neden foto ekspres\??)$",
}


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def kucuk(s):
    return (s or "").replace("İ", "i").replace("I", "ı").lower()


def sec(anahtar, liste, tuz=""):
    h = int(hashlib.md5((anahtar + tuz).encode()).hexdigest(), 16)
    return liste[h % len(liste)]


# ------------------------------------------------------------------ ad düzeltme
AD_DUZELT = [
    (r"\(Kopya\)", ""), (r"\bK&F\s*Concept(?=[A-Z])", "K&F Concept "), (r"^KF Concept\b", "K&F Concept"),
    (r"\bK&F Conept\b", "K&F Concept"), (r"^K&F (?=KF)", "K&F Concept "), (r"\bSiyay\b", "Siyah"),
    (r"Gögüs Çantas\b", "Göğüs Çantası"), (r"Fujıfilm", "Fujifilm"), (r"\bSony Sony\b", "Sony"),
    (r"\bGritli\b", "Gridli"), (r"Kılıfılı", "Kılıflı"), (r"\b10x25m\b", "10x25mm"),
    (r"\bSamllrig\b", "SmallRig"), (r"\s+için\s+", " için "), (r"2' si 1", "2'si 1"),
]


def ad_temizle(ad):
    a = _html.unescape(ad or "")
    for d, y in AD_DUZELT:
        a = re.sub(d, y, a)
    a = re.sub(r"\s+,", ",", a)
    a = re.sub(r"\s{2,}", " ", a).strip(" -|,")
    a = re.sub(r"\((Siyah|Mavi|Beyaz)$", r"(\1)", a)
    return a


# ------------------------------------------------------------------ kaynaktan olgu çıkarma
def satirlar(d):
    d = re.sub(r"(?is)<script.*?</script>|<style.*?</style>", "", d or "")
    d = re.sub(r"(?i)<br\s*/?>|</(p|li|h\d|div|tr)>", "\n", d)
    d = re.sub(r"(?i)</t[dh]>", " : ", d)
    t = _html.unescape(re.sub(r"<[^>]+>", "", d))
    out = []
    for l in t.split("\n"):
        l = re.sub(r"\s+", " ", l.replace("\xa0", " ")).strip(" :•▪·-–")
        if l:
            out.append(l)
    return out


def seksiyon(l):
    k = kucuk(l).rstrip(":").strip()
    for ad, d in SEKSIYON.items():
        if re.match(d, k):
            return ad
    return None


def olgular(details, ad):
    """Kaynaktan: özellik başlıkları, teknik (anahtar, değer), uyum listesi, kutu içeriği."""
    ozellik, teknik, uyum, kutu = [], [], [], []
    aktif = None
    adk = kucuk(ad)
    for l in satirlar(details):
        s = seksiyon(l)
        if s:
            aktif = s
            continue
        if YASAK.search(l) or kucuk(l) == adk or len(l) < 3:
            continue
        kv = re.match(r"^([^:]{2,40}?)\s*:\s*(.{1,160})$", l)
        baslik = len(l) <= 70 and not l.endswith(".") and ":" not in l
        if aktif == "kutu":
            if len(l) <= 90 and not l.endswith(":"):
                kutu.append(re.sub(r"^(\d+)\s*[x×]\s*", r"\1 x ", l))
            continue
        if aktif == "uyum":
            if len(l) <= 160:
                uyum.append(l.rstrip("."))
            continue
        if aktif == "teknik" and kv:
            k, v = kv.group(1).strip(), kv.group(2).strip().rstrip(".")
            if len(v) <= 120 and not re.search(r"(?i)^(not|açıklama|özellik|değer)$", k):
                teknik.append((k, v))
                continue
            ozellik.append(k)
            continue
        if kv and len(kv.group(1)) <= 40 and aktif in ("one", None, "teknik", "kullanim"):
            ozellik.append(kv.group(1).strip())
            continue
        if baslik and aktif != "kullanim" and not re.match(r"^\d+\s*[x×]", l):
            ozellik.append(l)
    temiz = []
    for o in ozellik:
        o = o.strip(" .:")
        if 8 <= len(o) <= 70 and not YASAK.search(o) and kucuk(o) not in {kucuk(x) for x in temiz} \
                and not re.match(r"(?i)^(k&f|kf concept|smallrig|patona|godox|vrriis)", o) \
                and not re.match(r"(?i)^(model|marka|ürün tipi|renk)$", o):
            temiz.append(o)
    gor, tek = set(), []
    for k, v in teknik:
        if kucuk(k) not in gor:
            gor.add(kucuk(k))
            tek.append((k, v))
    return temiz[:8], tek[:18], uyum[:15], kutu[:14]


# ------------------------------------------------------------------ ürün tipi
TIPLER = [
    ("dalis", r"su altı|dalış kabı"),
    ("kafesaks", r"kafes kolu|yan tutacak|üst tutma kolu"),
    ("kafes", r"kafes|cage"),
    ("aktarici", r"görüntü aktarıcı"),
    ("aksiyonkam", r"action cam life|aksiyon kamerası$"),
    ("cadir", r"çekim çadırı"),
    ("kartkutu", r"hafıza kartı.*(kutu|koruma)|kart saklama"),
    ("kilif", r"silikon kılıf|koruyucu kamera taşıma kılıfı|lens koruyucu kılıf"),
    ("ekran", r"ekran koruyucu|lens koruyucu|lens ve ekran koruma|temperli cam"),
    ("reftutucu", r"reflektör tutucu"),
    ("softbox", r"softbox"),
    ("reflektor", r"reflektör"),
    ("stand", r"ışık standı|flaş standı|c-stand|stüdyo standı|ışık ve flaş standı|montaj braketi"),
    ("isik", r"video ışığı|stüdyo ışığı|led ışık|cep boyu"),
    ("flas", r"flaş kiti|tepe flaşı"),
    ("difuzor", r"difüzör"),
    ("durbun", r"dürbün"),
    ("temizlik", r"temizlik|hava pompası|hava üfleyici|temizleme çubuğu"),
    ("kapak", r"lens kapağı"),
    ("parasoley", r"parasoley"),
    ("adaptor", r"lens adaptörü|mount adaptörü|lens dönüştürücü|pl lens adaptörü"),
    ("filtre", r"filtre"),
    ("sarj", r"şarj cihazı(?!.*powerbank)"),
    ("powerbank", r"power ?bank"),
    ("batarya", r"batarya|\bpil\b"),
    ("pocket", r"osmo pocket"),
    ("telefon", r"telefon tutucu|magsafe|telefon boyun|tablet ve telefon"),
    ("aksiyon", r"bandı (montaj )?seti|kask .*montaj|montaj aparatı"),
    ("minitripod", r"mini tripod|selfie|mantis"),
    ("tripod", r"tripod"),
    ("canta", r"çanta"),
    ("aski", r"boyun askısı|bilek askısı"),
    ("aksiyon", r"aksiyon kamera|osmo action|insta360|kask|göğüs|motosiklet|bandı"),
    ("kol", r"kamera kolu"),
    ("montaj", r"sihirli kol|kelepçe|montaj plakası|vida seti|clamp|l şekilli"),
]


def tip_bul(ad):
    t = kucuk(ad)
    for tip, d in TIPLER:
        if re.search(d, t):
            return tip
    return "aksesuar"


# ------------------------------------------------------------------ tip metinleri (Foto Ekspres)
T = {
 "tripod": dict(
  tanim=["fotoğraf ve video çekimlerinde fotoğraf makinenizi sarsıntısız ve dengeli tutmak için tasarlanmış bir tripod modelidir",
         "uzun pozlama, video ve seyahat çekimlerinde kameranızı sabit bir platformda tutmanızı sağlayan çok yönlü bir tripoddur"],
  ek="Bacak kilitleri, orta kolon ve başlık bir arada çalışarak hem yere yakın açılarda hem de göz hizasının üzerinde rahatça kadraj kurmanıza imkân verir. Hızlı bağlantı plakası sayesinde kamerayı saniyeler içinde takıp çıkarabilirsiniz.",
  bilgi=("Tripod Seçerken Nelere Dikkat Edilmeli?",
         "Bir tripodun en önemli üç değeri maksimum çalışma yüksekliği, katlanmış uzunluğu ve taşıma kapasitesidir. Taşıma kapasitesi, kullandığınız gövde ile en ağır lensinizin toplamından en az %30-50 fazla olmalıdır. Seyahat için katlanmış boyu kısa ve hafif modeller, stüdyo ve video için ise daha geniş bacak açısına sahip sağlam modeller tercih edilir. Ball head (küresel başlık) fotoğrafta hızlı açı değişimi sağlar; akışkan (fluid) başlık ise videoda yumuşak pan ve tilt hareketleri için idealdir."),
  kullanim=["Manzara ve uzun pozlama fotoğrafçılığı", "Video, vlog ve röportaj çekimleri", "Ürün ve stüdyo çekimleri",
            "Gece, astro ve şehir ışıkları fotoğrafçılığı", "Seyahat ve doğa çekimleri"],
  ipucu=["Ağır lens kullanırken orta kolonu mümkün olduğunca az uzatın; dengeyi önce bacaklarla sağlayın.",
         "Rüzgarlı havada orta kolon altındaki kancaya çanta asarak tripodun ağırlık merkezini düşürebilirsiniz.",
         "Uzun pozlamada deklanşöre dokunmamak için uzaktan kumanda veya zamanlayıcı kullanın.",
         "Kullanımdan sonra bacakları tamamen kurulayıp öyle katlayın; kum ve tuzlu su kilitlere zarar verebilir."],
  sss=[("Aynasız ve DSLR fotoğraf makineleriyle uyumlu mu?", "Evet. Standart 1/4\" kamera vidası bulunan tüm fotoğraf makineleri ve video kameralarla kullanılabilir."),
       ("Telefonla da kullanabilir miyim?", "Telefon tutucu dahil olan modellerde doğrudan, diğer modellerde ise standart bir telefon tutucu adaptör ile kullanabilirsiniz.")]),
 "minitripod": dict(
  tanim=["telefon, kompakt kamera ve vlog kurulumları için hazırlanmış taşınabilir bir mini tripod ve selfie çözümüdür",
         "masa üstü çekimlerden elde vlog çekimine kadar pratik kullanım sunan kompakt bir tripod modelidir"],
  ek="Katlandığında çanta ya da cepte az yer kaplar; açıldığında ise sabit bir zemin oluşturarak görüntülü görüşme, canlı yayın ve sosyal medya içeriklerinde ellerinizi serbest bırakır.",
  bilgi=("Mini Tripod Kimler İçin Uygun?",
         "Mini tripodlar; telefonla içerik üretenler, vlog çekenler, aksiyon kamera ve kompakt kamera kullanıcıları için ideal bir başlangıç ekipmanıdır. Büyük tripodların taşınamadığı seyahat ve günlük kullanımda, masa üstü ürün çekimlerinde ve canlı yayınlarda hızlı kurulum avantajı sağlar."),
  kullanim=["Vlog ve sosyal medya içerikleri", "Canlı yayın ve görüntülü görüşme", "Seyahat ve grup fotoğrafları", "Masa üstü ürün çekimi"],
  ipucu=["Telefonu tutucuya yerleştirirken orta noktadan sıkıştırın; denge daha iyi olur.",
         "Bluetooth kumandayı ilk kullanımda telefonunuzla eşleştirin, sonraki kullanımlarda otomatik bağlanır.",
         "Zemin eğimliyse bacakları farklı açılarda açarak dengeyi sağlayın."],
  sss=[("Hangi telefonlarla uyumlu?", "Yaylı tutucu sayesinde piyasadaki çoğu akıllı telefon modeliyle uyumludur."),
       ("Kamera ile kullanılabilir mi?", "Standart 1/4\" vida bağlantısı sayesinde hafif aksiyon kameralar ve kompakt kameralarla da kullanılabilir.")]),
 "canta": dict(
  tanim=["fotoğraf makinesi, lens ve aksesuarlarınızı düzenli ve güvenli şekilde taşımanız için tasarlanmış bir kamera çantasıdır",
         "ekipmanlarınızı darbe, toz ve neme karşı korurken çekime hızlı erişim sağlayan pratik bir kamera çantasıdır"],
  ek="Ayarlanabilir iç bölmeler sayesinde gövde, lens, batarya ve hafıza kartları için kendi düzeninizi oluşturabilirsiniz. Günlük kullanımda, seyahatte ve çekim gününde ekipmanınızı tek çantada toplamanızı sağlar.",
  bilgi=("Kamera Çantası Seçerken Nelere Dikkat Edilmeli?",
         "Çanta hacmi (litre) taşıyacağınız ekipman miktarına göre seçilmelidir: 5 litre civarı modeller bir gövde ve bir lens için, 10-12 litre modeller gövde ile 2-3 lens için, 20 litre ve üzeri modeller ise geniş ekipman ve dizüstü bilgisayar için uygundur. Su itici kumaş, sert (EVA) koruyucu yüzeyler ve hızlı erişim kapakları sahada büyük kolaylık sağlar."),
  kullanim=["Günlük fotoğraf ve video çekimleri", "Seyahat ve şehir gezileri", "Etkinlik ve düğün çekimleri", "Ekipman saklama ve taşıma"],
  ipucu=["Bölmeleri en ağır ekipman sırta veya gövdeye yakın olacak şekilde düzenleyin.",
         "Lensleri ön ve arka kapakları takılı olarak taşıyın.",
         "Nemli ortamlarda çanta içine silika jel paketi koyarak ekipmanınızı nemden koruyabilirsiniz.",
         "Uzun süre kullanmayacağınız ekipmanı çantada değil, kuru ve havadar bir yerde saklayın."],
  sss=[("İç bölmeler ayarlanabilir mi?", "Bölmeli modellerde iç bölmeler cırt bantlıdır; ekipmanınıza göre yeniden düzenlenebilir."),
       ("Yağmurda kullanılabilir mi?", "Su itici kumaşlı modeller hafif yağmura dayanıklıdır; yoğun yağmurda yağmurluk kılıfı kullanılması önerilir.")]),
 "filtre": dict(
  tanim=["lensinizin ön camını korurken görüntü kalitesinden ödün vermemek için tasarlanmış çok katmanlı kaplamalı bir lens filtresidir",
         "objektifinizin önüne takılarak hem koruma hem de görüntü kontrolü sağlayan yüksek kaliteli bir filtredir"],
  ek="Çok katmanlı kaplama yansımaları ve parlamayı azaltır; su ve yağ itici yüzey sayesinde parmak izi ve toz kolayca temizlenir. İnce çerçeve yapısı geniş açılı lenslerde kenar kararmasını (vinyet) en aza indirir.",
  bilgi=("Filtre Çapı Nasıl Bulunur?",
         "Lens filtre çapı, objektifin ön kapağının iç kısmında veya lens gövdesinin ön halkasında \"ø\" simgesiyle yazılıdır (örneğin ø67mm). Filtre seçerken bu değeri birebir eşleştirmeniz gerekir. UV/koruma filtreleri lensi çizik ve darbelere karşı korumak için sürekli takılı kalabilir; ND filtreler ise ışığı azaltarak gündüz uzun pozlama ve videoda doğru enstantane hızını kullanmanızı sağlar."),
  kullanim=["Lens ön camının günlük korunması", "Seyahat, doğa ve sahil çekimleri", "Video çekimlerinde ışık kontrolü", "Toz, kum ve nemli ortamlar"],
  ipucu=["Filtreyi takarken dişlere paralel ve yavaşça çevirin; zorlamayın.",
         "Filtreyi temizlemek için önce hava üfleyici, ardından mikrofiber bez kullanın.",
         "Birden fazla filtreyi üst üste takmak geniş açılarda vinyet oluşturabilir."],
  sss=[("Filtre lensime uyar mı?", "Lensinizin filtre çapı ürün adında yazan ölçüyle aynıysa doğrudan takılır."),
       ("Görüntü kalitesini düşürür mü?", "Çok katmanlı kaplamalı kaliteli filtreler keskinlik ve renk üzerinde fark edilir bir etki bırakmaz.")]),
 "kapak": dict(
  tanim=["objektifinizin ön camını çizik, toz ve darbelere karşı koruyan, askı ipli bir lens ön kapağıdır"],
  ek="İçten sıkmalı (center pinch) tutma mekanizması sayesinde parasoley takılıyken bile kolayca takılıp çıkarılır. Askı ipi kapağı lensin üzerinde tutar; çekim sırasında kaybolmasını önler.",
  bilgi=("Doğru Kapak Ölçüsü Nasıl Seçilir?",
         "Lens kapağı ölçüsü lensin filtre çapıyla aynıdır. Objektifin ön halkasında veya mevcut kapağın iç yüzeyinde yazan \"ø\" değerine bakarak doğru ölçüyü seçebilirsiniz. Önüne filtre taktığınız lenslerde kapak filtrenin üzerine takılır."),
  kullanim=["Kaybolan veya kırılan orijinal kapağın yerine", "Lens ön camının günlük korunması", "Filtreli lenslerde koruma"],
  ipucu=["Askı ipini lensin gövdesine veya kamera askısına bağlayarak kapağı kaybetmeyin.",
         "Kapağı takmadan önce lens camında toz olmadığından emin olun."],
  sss=[("Orijinal kapak yerine kullanılır mı?", "Evet, aynı filtre çapına sahip tüm lenslerde orijinal kapağın yerine kullanılabilir.")]),
 "parasoley": dict(
  tanim=["lensinize gelen yan ışığı keserek kontrastı artıran ve ön camı darbelere karşı koruyan bir parasoleydir"],
  ek="Bayonet tipi bağlantısı sayesinde lense hızlıca takılır ve ters çevrilerek lens üzerinde taşınabilir. İç yüzeyindeki mat yapı istenmeyen yansımaları azaltır.",
  bilgi=("Parasoley Ne İşe Yarar?",
         "Parasoley, kadraj dışından gelen güneş veya stüdyo ışığının lense girip görüntüde parlama (flare) ve soluklaşma oluşturmasını engeller. Aynı zamanda lensin ön camına doğrudan darbe gelmesini önleyerek fiziksel koruma sağlar. Uyumlu lens modelleri ürün adında belirtilmiştir."),
  kullanim=["Güneşli dış mekan çekimleri", "Kontrastlı portre ve manzara fotoğrafları", "Lens ön camının korunması"],
  ipucu=["Parasoleyi takarken işaretleri hizalayıp kilitlenene kadar çevirin.",
         "Dahili flaş kullanırken geniş açılarda parasoley gölge yapabilir; gerekirse çıkarın."],
  sss=[("Hangi lenslerle uyumlu?", "Ürün adında belirtilen lens modelleriyle uyumludur.")]),
 "adaptor": dict(
  tanim=["farklı bağlantı tipine sahip lensleri fotoğraf makinenizde kullanmanızı sağlayan bir lens adaptörüdür"],
  ek="Hassas işlenmiş metal yapısı lens ile gövde arasında sağlam ve boşluksuz bir bağlantı sağlar. Böylece elinizdeki lensleri yeni gövdenizde değerlendirebilir, eski manuel lenslerle karakterli görüntüler elde edebilirsiniz.",
  bilgi=("Lens Adaptörü Kullanırken Bilmeniz Gerekenler",
         "Elektronik kontaklı adaptörlerde otomatik netleme ve diyafram kontrolü desteklenir; kontaksız (manuel) adaptörlerde netleme ve diyafram lens üzerinden elle ayarlanır. Manuel lens kullanırken fotoğraf makinenizin menüsünden \"lenssiz deklanşör\" ayarını açmanız gerekir. Netleme için odak büyütme ve focus peaking özelliklerinden faydalanabilirsiniz."),
  kullanim=["Eski manuel lensleri aynasız gövdede kullanma", "Sinema (PL) lenslerini video gövdelerinde kullanma", "Mevcut lens parkını yeni sisteme taşıma"],
  ipucu=["Adaptörü takarken önce gövdeye, sonra lense hizalama işaretlerini takip ederek bağlayın.",
         "Ağır lenslerde ağırlığı lens tripod yuvası veya destek üzerinden taşıyın.",
         "Manuel lenslerde makinenizin \"lenssiz deklanşör\" ayarını açmayı unutmayın."],
  sss=[("Otomatik netleme çalışır mı?", "Elektronik kontaklı (AF destekli) adaptörlerde çalışır; manuel adaptörlerde netleme elle yapılır."),
       ("Sonsuz netleme yapılabilir mi?", "Doğru bağlantı tipindeki lens ve gövde ile sonsuz netleme yapılabilir.")]),
 "temizlik": dict(
  tanim=["fotoğraf makinesi, lens ve sensör bakımını güvenle yapabilmeniz için hazırlanmış bir temizlik ürünüdür",
         "ekipmanlarınızı toz, parmak izi ve lekelerden arındırarak her zaman çekime hazır tutmanıza yardımcı olan bir bakım ürünüdür"],
  ek="Düzenli bakım hem görüntü kalitesini korur hem de ekipmanınızın ömrünü uzatır. Bu ürün çanta içinde kolayca taşınabilir ve çekim öncesi hızlı temizlik için idealdir.",
  bilgi=("Doğru Temizlik Sırası",
         "Lens ve sensör temizliğinde her zaman önce hava üfleyici ile gevşek toz uzaklaştırılmalı, ardından fırça veya karbon uçlu kalem kullanılmalı, en son gerekirse temizlik sıvısı ve çubuk/bez ile leke alınmalıdır. Sensör temizliğinde sensör boyutuna uygun (APS-C veya Full Frame) çubuk seçilmesi önemlidir; temizlik çubuğu sensör yüzeyinde tek yönde ve hafif baskıyla kullanılmalıdır."),
  kullanim=["Lens ve filtre camı temizliği", "Sensör ve vizör bakımı", "Ekran ve gövde temizliği", "Çekim öncesi ve sonrası rutin bakım"],
  ipucu=["Hava üfleyiciyi kullanırken kamerayı yere doğru tutun; toz aşağı düşsün.",
         "Temizlik sıvısını doğrudan cama değil, bez veya çubuğa uygulayın.",
         "Sensör temizliği yapmadan önce bataryanın tam dolu olduğundan emin olun.",
         "Kullanılmış temizlik çubuğunu tekrar kullanmayın."],
  sss=[("Sensör temizliğini kendim yapabilir miyim?", "Uygun boyutta çubuk ve sıvıyla dikkatli şekilde yapılabilir; emin değilseniz mağazamızdan destek alabilirsiniz."),
       ("Hava üfleyici neden önemli?", "Toz parçacıklarını yüzeye dokunmadan uzaklaştırdığı için çizilme riskini azaltır.")]),
 "durbun": dict(
  tanim=["doğa gözlemi, seyahat, spor ve etkinliklerde uzaktaki detayları net ve parlak şekilde görmeniz için tasarlanmış bir dürbündür"],
  ek="Prizma ve çok katmanlı lens kaplaması ışık geçirgenliğini artırarak daha parlak ve kontrastlı bir görüntü sunar. Ergonomik gövdesi uzun süreli kullanımda bile rahat tutuş sağlar.",
  bilgi=("Dürbün Değerleri Ne Anlama Gelir?",
         "Dürbünlerde yazan 10x42 gibi değerlerde ilk sayı büyütme oranını, ikinci sayı ise objektif lens çapını (mm) gösterir. Büyütme arttıkça görüş alanı daralır ve el titremesi daha çok hissedilir; objektif çapı büyüdükçe dürbün daha fazla ışık toplar ve alacakaranlıkta daha parlak görüntü verir. BAK4 prizmalar BK7'ye göre daha net ve kenarlara kadar parlak görüntü sunar."),
  kullanim=["Kuş ve doğa gözlemi", "Seyahat, kamp ve doğa yürüyüşleri", "Spor müsabakaları ve konserler", "Deniz ve sahil gözlemi"],
  ipucu=["Göz bebekleri arası mesafeyi dürbünü katlayarak tek bir daire görecek şekilde ayarlayın.",
         "Önce orta netleme tekerleğini, sonra sağ göz diyoptri ayarını yapın.",
         "Yüksek büyütmeli modellerde uzun gözlem için tripod adaptörü kullanın."],
  sss=[("Gözlükle kullanılabilir mi?", "Göz kapakları katlanabilir/çevrilebilir modellerde gözlükle rahatça kullanılabilir."),
       ("Telefonla fotoğraf çekilebilir mi?", "Telefon adaptörlü modellerde dürbün üzerinden telefonla fotoğraf ve video çekilebilir.")]),
 "softbox": dict(
  tanim=["sert stüdyo ışığını yumuşak ve homojen bir ışığa dönüştüren, Bowens bağlantılı bir softbox modelidir",
         "portre ve ürün çekimlerinde ışığı yumuşatıp yönlendirmek için tasarlanmış, Bowens bağlantılı bir softboxtur"],
  ek="Hızlı açılır (QR) yapısı sayesinde dakikalar içinde kurulur ve katlanarak taşınır. İç ve dış difüzörler ışığı iki kademede yayarak gölgeleri yumuşatır; petek grid ise ışığın dağılmasını kontrol ederek daha dramatik ve yönlü bir aydınlatma sağlar.",
  bilgi=("Softbox Şekli ve Boyutu Nasıl Seçilir?",
         "Softbox büyüdükçe ışık daha yumuşak olur. Sekizgen (oktagon) softboxlar gözde doğal ve yuvarlak ışık yansıması verdiği için portrede tercih edilir; dikdörtgen ve şerit (strip) softboxlar ürün çekimlerinde kenar ışığı ve uzun yansımalar için idealdir. Balon (küre) softboxlar ışığı her yöne yayarak ortam aydınlatmasında ve videoda doğal bir dolgu ışığı oluşturur."),
  kullanim=["Portre ve moda çekimleri", "Ürün ve e-ticaret fotoğrafçılığı", "YouTube, röportaj ve video prodüksiyonu", "Stüdyo ve ev stüdyosu kurulumları"],
  ipucu=["Softboxu konuya ne kadar yaklaştırırsanız ışık o kadar yumuşak olur.",
         "Grid kullanarak ışığın arka plana taşmasını önleyebilirsiniz.",
         "Yüksek güçlü sürekli ışıklarda softboxun ısı dayanımına dikkat edin ve ışığı uzun süre tam güçte kapalı alanda bırakmayın."],
  sss=[("Hangi ışıklarla uyumlu?", "Bowens bağlantısına sahip sürekli ışıklar ve paraflaşlarla doğrudan kullanılır."),
       ("Grid ne işe yarar?", "Işığın yayılma açısını daraltarak ışığın sadece hedeflenen bölgeye düşmesini sağlar.")]),
 "reflektor": dict(
  tanim=["ışığı yansıtarak gölgeleri doldurmanızı ve ışığın rengini kontrol etmenizi sağlayan katlanabilir bir reflektördür"],
  ek="Farklı yüzeyleri sayesinde tek bir ürünle ışığı yansıtabilir, yumuşatabilir veya kesebilirsiniz. Katlandığında küçük bir boyuta inerek çantada kolayca taşınır.",
  bilgi=("Reflektör Yüzeyleri Ne İşe Yarar?",
         "Beyaz yüzey doğal ve yumuşak bir dolgu ışığı verir; gümüş yüzey daha parlak ve kontrastlı yansıtır; altın yüzey cilde sıcak bir ton katar (gün batımı etkisi); siyah yüzey ışığı keserek gölgeyi derinleştirir; yarı saydam difüzör ise sert güneş ışığını yumuşatır. Büyük reflektörler daha geniş alanı aydınlatır ve boy portrelerinde avantaj sağlar."),
  kullanim=["Dış mekan portre çekimleri", "Ürün ve yemek fotoğrafçılığı", "Video ve röportaj çekimleri", "Stüdyo dolgu ışığı"],
  ipucu=["Reflektörü konunun yüz hizasının biraz altında tutarak göz altı gölgelerini doldurun.",
         "Katlarken reflektörü iki elle tutup içe doğru büküp halkaları üst üste getirin.",
         "Tek başınıza çekim yapıyorsanız bir reflektör tutucu kol kullanın."],
  sss=[("Nasıl katlanır?", "Kenarları tutup içe doğru büküp halkaları üst üste getirerek katlanır; birkaç denemede kolayca alışılır.")]),
 "stand": dict(
  tanim=["stüdyo ışıklarını, flaşları ve aksesuarları güvenle taşımak için tasarlanmış bir ışık ve montaj standıdır"],
  ek="Sağlam gövdesi ve kilit mekanizması sayesinde ekipmanınızı istediğiniz yükseklikte güvenle sabitler. 1/4\" ve 3/8\" bağlantı seçenekleri ile ışıklar, softboxlar, monitörler ve diğer aksesuarlarla uyumlu çalışır.",
  bilgi=("Işık Standı Seçerken Nelere Dikkat Edilmeli?",
         "Standın taşıma kapasitesi, üzerine takacağınız ışık ve şekillendiricinin toplam ağırlığından fazla olmalıdır. Hava yastıklı (air cushion) standlar kilit açıldığında yavaşça inerek ekipmanınızı darbeye karşı korur. C-stand ve boom kollu modellerde mutlaka kum torbası ile denge sağlanmalıdır. Duvar ve masa tipi montajlar küçük alanlarda zemini boş bırakarak kalıcı kurulum sağlar."),
  kullanim=["Stüdyo ışık kurulumları", "Softbox, reflektör ve flaş taşıma", "Video ve canlı yayın setleri", "Küçük alan ve ev stüdyoları"],
  ipucu=["Standı açarken önce bacakları, sonra en kalın bölümden başlayarak gövdeyi uzatın.",
         "Ağır ekipmanı bacaklardan birinin üzerine gelecek şekilde konumlandırın.",
         "Boom veya yüksek kurulumlarda kum torbası kullanmayı ihmal etmeyin."],
  sss=[("Hangi ışıklarla kullanılır?", "Standart 1/4\" veya 3/8\" bağlantıya sahip ışık, flaş ve aksesuarlarla kullanılabilir.")]),
 "isik": dict(
  tanim=["fotoğraf ve video çekimlerinde kontrollü ve kaliteli aydınlatma sağlayan dahili bataryalı bir LED ışıktır",
         "içerik üreticileri ve video çekenler için tasarlanmış kompakt ve taşınabilir bir LED video ışığıdır"],
  ek="Ayarlanabilir parlaklık ve renk seçenekleri sayesinde farklı ortamlara hızla uyum sağlar. Dahili bataryası ile prize bağlı kalmadan sahada çalışır; kamera kızağına, tripoda veya ışık standına kolayca bağlanır.",
  bilgi=("LED Işık Seçerken Bilmeniz Gerekenler",
         "Bi-color ışıklarda renk sıcaklığı sıcak (yaklaşık 3200K) ile soğuk (5600K ve üzeri) arasında ayarlanabilir; RGB ışıklarda ise istenilen renk ve efektler oluşturulabilir. CRI ve TLCI değerleri ışığın renkleri ne kadar doğru gösterdiğini belirtir; 95 ve üzeri değerler cilt tonları ve ürün renkleri için idealdir. Batarya kapasitesi (mAh) ise tam güçte ne kadar süre çalışılabileceğini belirler."),
  kullanim=["Vlog, YouTube ve sosyal medya içerikleri", "Ürün ve yemek çekimleri", "Röportaj ve canlı yayın", "Gece çekimlerinde dolgu ve efekt ışığı"],
  ipucu=["Işığı konuya çok yakın kullanmak yerine difüzör veya softbox ile yumuşatın.",
         "Ortam ışığıyla aynı renk sıcaklığını seçerek doğal bir görüntü elde edin.",
         "Uzun süre kullanmayacaksanız bataryayı %50 civarında şarjlı olarak saklayın."],
  sss=[("Şarj olurken kullanılabilir mi?", "USB-C ile beslenen modellerin çoğu şarj olurken de kullanılabilir."),
       ("Kameraya nasıl takılır?", "1/4\" vida veya soğuk kızak (cold shoe) bağlantısı ile kameraya, tripoda veya standa takılır.")]),
 "flas": dict(
  tanim=["fotoğraf çekimlerinde güçlü ve kontrollü flaş ışığı sağlamak için tasarlanmış bir flaş ürünüdür"],
  ek="Uyumlu fotoğraf makineleriyle TTL ölçüm desteği sayesinde pozlama otomatik ayarlanır; manuel modda ise ışık gücünü tam olarak siz kontrol edersiniz.",
  bilgi=("TTL ve Manuel Flaş Farkı",
         "TTL modunda fotoğraf makinesi ön flaş patlatarak sahneyi ölçer ve doğru flaş gücünü otomatik belirler; hızlı değişen ortamlarda büyük kolaylık sağlar. Manuel modda ise flaş gücü sabittir ve tekrarlanan stüdyo çekimlerinde tutarlı sonuç verir. Flaşınızın marka uyumluluğu ürün adında belirtilmiştir; satın almadan önce fotoğraf makinenizin markasıyla eşleştiğinden emin olun."),
  kullanim=["Portre ve etkinlik çekimleri", "Makro ve dental (diş hekimliği) fotoğrafçılığı", "Ürün çekimleri", "İç mekan ve düşük ışık"],
  ipucu=["Duvar veya tavana yansıtarak (bounce) daha yumuşak ışık elde edin.",
         "Seri çekimlerde flaşın soğuması için kısa aralar verin.",
         "Uzun süre kullanmayacaksanız pilleri flaşın içinden çıkarın."],
  sss=[("Fotoğraf makineme uyumlu mu?", "Ürün adında belirtilen marka (Canon, Nikon, Sony, Fujifilm vb.) ile uyumludur.")]),
 "difuzor": dict(
  tanim=["tepe flaşının sert ışığını yumuşatarak daha doğal ve dengeli bir aydınlatma sağlayan bir difüzördür"],
  ek="Flaş kafasına hızlıca takılır, katlanabilir yapısı sayesinde çantada yer kaplamaz. Işığı geniş bir alana yayarak sert gölgeleri ve parlamaları azaltır.",
  bilgi=("Flaş Difüzörü Neden Kullanılır?",
         "Doğrudan patlatılan flaş ışığı küçük bir kaynaktan çıktığı için sert gölgeler ve ciltte parlama oluşturur. Difüzör ışık kaynağını büyüterek ışığı yumuşatır; özellikle iç mekan portre, etkinlik ve ürün çekimlerinde daha profesyonel sonuçlar verir. Uyumlu flaş modelleri ürün adında belirtilmiştir."),
  kullanim=["Etkinlik ve düğün çekimleri", "İç mekan portreleri", "Ürün ve makro çekimleri"],
  ipucu=["Difüzörle birlikte flaş gücünü bir miktar artırmanız gerekebilir.",
         "Tavana yansıtma ile birlikte kullanıldığında daha doğal bir ışık elde edilir."],
  sss=[("Hangi flaşlarla uyumlu?", "Ürün adında belirtilen flaş modelleriyle uyumludur.")]),
 "cadir": dict(
  tanim=["ürün fotoğraflarını homojen ve gölgesiz bir ışıkla çekmeniz için hazırlanmış ışıklı bir ürün çekim çadırıdır"],
  ek="Dahili LED aydınlatması ve farklı renkte fonları sayesinde ek ışık kurmadan profesyonel görünümlü e-ticaret fotoğrafları çekebilirsiniz. Katlanabilir yapısı ile kurulumu ve saklaması kolaydır.",
  bilgi=("Ürün Çekim Çadırı ile Daha İyi Fotoğraf",
         "Çadırın içindeki beyaz yüzeyler ışığı her yönden yansıtarak sert gölgeleri yok eder. Ürünü fonun ortasına ve fondan biraz uzağa yerleştirmek arka planın daha temiz görünmesini sağlar. Telefonla çekimlerde üst açıklık kullanılarak tepeden (flat lay) fotoğraflar da çekilebilir."),
  kullanim=["E-ticaret ve pazar yeri ürün fotoğrafları", "Takı, kozmetik ve küçük ürün çekimleri", "Yemek ve hobi ürünleri", "Sosyal medya içerikleri"],
  ipucu=["Beyaz fonda pozlamayı bir miktar artırarak fonu tam beyaz yapabilirsiniz.",
         "Parlak ürünlerde yansımaları azaltmak için çekim açısını hafifçe değiştirin."],
  sss=[("Telefonla kullanılabilir mi?", "Evet, ön ve üst açıklıklardan telefonla rahatça çekim yapılabilir.")]),
 "kartkutu": dict(
  tanim=["hafıza kartlarınızı toz, nem ve darbelere karşı koruyarak düzenli şekilde saklamanızı sağlayan bir kart saklama kutusudur"],
  ek="Her kart için ayrı yuvası olduğundan kartlar birbirine sürtünmez ve kaybolmaz. Kompakt yapısıyla kamera çantasında kolayca taşınır; çekim gününde dolu ve boş kartları ayırmanızı kolaylaştırır.",
  bilgi=("Hafıza Kartlarınızı Nasıl Korursunuz?",
         "Hafıza kartları çoğu zaman temas noktalarının kirlenmesi, kırılma veya kaybolma nedeniyle zarar görür. Kartları kutuda taşımak bu riskleri büyük ölçüde azaltır. Dolu kartları ters çevirerek yerleştirmek gibi basit bir sistemle hangi kartın boş olduğunu çekim sırasında hızlıca ayırt edebilirsiniz."),
  kullanim=["Saha ve seyahat çekimleri", "Düğün ve etkinlik çekimleri", "Drone ve aksiyon kamera kullanıcıları", "Kart arşivleme"],
  ipucu=["Dolu kartları etiketli yüzü aşağı bakacak şekilde yerleştirerek boş kartlardan ayırın.",
         "Kutuyu doğrudan güneş altında bırakmayın."],
  sss=[("Hangi kart tiplerini taşır?", "Ürün adında belirtilen kart tipleri (SD, microSD, CFexpress, XQD vb.) için yuvalara sahiptir.")]),
 "ekran": dict(
  tanim=["fotoğraf makinenizin ekranını veya lens camını çizik ve darbelere karşı koruyan yüksek sertlikte bir koruyucu settir"],
  ek="Temperli cam yapısı yüksek şeffaflık sunduğu için ekran netliğini ve dokunmatik hassasiyetini korur. Kolay uygulanır, kabarcık bırakmaz ve gerektiğinde iz bırakmadan çıkarılabilir.",
  bilgi=("Ekran Koruyucu Nasıl Uygulanır?",
         "Uygulamadan önce ekranı paketteki ıslak ve kuru mendille temizleyin, kalan tozu toz alma etiketi ile alın. Koruyucuyu kenarlardan hizalayıp ortadan bastırarak yapıştırın; kalan küçük kabarcıklar birkaç saat içinde kendiliğinden kaybolur. Uyumlu kamera modelleri ürün adında belirtilmiştir."),
  kullanim=["Yeni kameranın ekranını ilk günden koruma", "Seyahat ve saha çekimleri", "Aksiyon kamera ve vlog kameraları"],
  ipucu=["Uygulamayı tozsuz bir ortamda, örneğin banyoda buhar sonrası yapın.",
         "Yedek koruyucuyu çanta içinde saklayarak gerektiğinde değiştirin."],
  sss=[("Dokunmatik ekranda sorun yaratır mı?", "Hayır, ince temperli cam yapısı dokunmatik hassasiyeti korur.")]),
 "kilif": dict(
  tanim=["kameranızı günlük kullanımda çizik ve darbelere karşı koruyan özel kesimli bir koruma kılıfıdır"],
  ek="Tam oturan kesimi sayesinde tüm düğmelere, portlara ve ekrana erişimi engellemez. Yumuşak dokusu kavrayışı iyileştirir, kameranın elden kaymasını zorlaştırır.",
  bilgi=("Koruma Kılıfı Neden Önemli?",
         "Kompakt ve vlog kameraları çoğu zaman cepte veya çantada başka eşyalarla birlikte taşınır. Kılıf, gövde ve ekranı bu temaslardan korur, kameranızın ikinci el değerini de yüksek tutar. Uyumlu modeller ürün adında belirtilmiştir."),
  kullanim=["Günlük kullanım ve seyahat", "Vlog ve içerik üretimi", "Çanta içinde taşıma"],
  ipucu=["Kılıfı ara sıra çıkarıp gövdeyi kuru bir bezle temizleyin."],
  sss=[("Kılıf takılıyken şarj edilebilir mi?", "Evet, port açıklıkları sayesinde kılıf takılıyken şarj ve bağlantı yapılabilir.")]),
 "kafes": dict(
  tanim=["kameranızı darbelere karşı korurken mikrofon, ışık ve monitör gibi aksesuarlar için çok sayıda bağlantı noktası sunan bir kamera kafesidir"],
  ek="Alüminyum alaşımlı gövdesi hafif ama sağlamdır. Kameranın port ve düğmelerine erişimi engellemeyen tasarımı sayesinde kafes takılıyken de şarj, kart değişimi ve ayar işlemleri rahatça yapılır.",
  bilgi=("Kamera Kafesi Ne İşe Yarar?",
         "Kafes (cage), kamerayı bir video platformuna dönüştürür. 1/4\" ve 3/8\" yuvalar, soğuk kızaklar (cold shoe) ve Arca-Swiss tabanı sayesinde mikrofon, LED ışık, monitör, tutacak ve tripodu tek gövdede toplarsınız. Aynı zamanda düşme ve çarpmalarda gövdeyi korur. Uyumlu kamera modelleri ürün adında belirtilmiştir."),
  kullanim=["Vlog ve video prodüksiyonu", "Aksiyon ve spor çekimleri", "Röportaj ve belgesel kurulumları", "Kamera koruma"],
  ipucu=["Kafesi takarken alt vidayı tam sıkmadan önce kameranın düzgün oturduğunu kontrol edin.",
         "Aksesuar eklerken ağırlığı kafesin iki yanına dengeli dağıtın."],
  sss=[("Kafes takılıyken batarya değiştirilebilir mi?", "Uyumlu modellerde batarya ve kart kapağına erişim açık bırakılmıştır.")]),
 "kafesaks": dict(
  tanim=["kamera kafesi veya rig kurulumunuza ek tutuş ve bağlantı noktası kazandıran bir rig aksesuarıdır"],
  ek="Standart 1/4\" ve 3/8\" vida bağlantıları sayesinde farklı marka kafes ve riglerle uyumlu çalışır; elde çekimlerde daha dengeli ve ergonomik bir kullanım sağlar.",
  bilgi=("Rig Aksesuarlarıyla Kurulum",
         "Yan tutacaklar ve üst kollar kameranın ağırlığını iki elinize dağıtarak titremeyi azaltır. Ek montaj yuvaları sayesinde monitör, mikrofon veya ışık gibi aksesuarları istediğiniz noktaya konumlandırabilirsiniz."),
  kullanim=["Elde video çekimi", "Kamera kafesi ve rig kurulumları", "Monitör ve aksesuar montajı"],
  ipucu=["Vida bağlantılarını çekim öncesi mutlaka kontrol edin.", "Ağır aksesuarları gövdeye yakın konumlandırın."],
  sss=[("Hangi kafeslerle uyumlu?", "Standart 1/4\" veya 3/8\" yuvaya sahip kamera kafesleri ve riglerle uyumludur.")]),
 "aksiyon": dict(
  tanim=["aksiyon kameranızı farklı açılarda ve hareket halinde güvenle kullanabilmeniz için tasarlanmış bir montaj aksesuarıdır",
         "aksiyon kamera çekimlerinizi çeşitlendirmek ve kameranızı güvenle sabitlemek için hazırlanmış pratik bir aksesuardır"],
  ek="Hafif ve dayanıklı yapısı sayesinde spor, seyahat ve outdoor kullanımda güvenle çalışır. Hızlı bağlantı yapısı kamerayı saniyeler içinde takıp çıkarmanıza imkân verir.",
  bilgi=("Aksiyon Kamera Montaj Aksesuarları",
         "Göğüs, kafa ve kask montajları birinci şahıs (POV) bakış açısı yakalamanızı sağlar; manyetik hızlı bağlantı plakaları ise kamerayı farklı montajlar arasında hızla değiştirmenize imkân verir. Kafes ve koruma setleri kameranızı darbelere karşı korurken ek aksesuar bağlantısı sunar. Uyumlu kamera modelleri ürün adında belirtilmiştir."),
  kullanim=["Bisiklet, motosiklet ve kayak çekimleri", "Seyahat ve outdoor vlog", "Su sporları ve dalış", "Birinci şahıs (POV) çekimler"],
  ipucu=["Kamerayı hareketli kullanımlarda mutlaka kilit vidasıyla sabitleyin.",
         "Montaj öncesi bağlantı noktalarında kum veya toz olmadığından emin olun.",
         "Uzun sürüşlerde bağlantıları belirli aralıklarla kontrol edin."],
  sss=[("Kameram ile uyumlu mu?", "Ürün adında belirtilen aksiyon kamera modelleriyle uyumludur; standart montaj yapısına sahip modellerin çoğuyla kullanılabilir.")]),
 "dalis": dict(
  tanim=["aksiyon kameranızı su altında güvenle kullanabilmeniz için tasarlanmış bir su geçirmez dalış kabıdır"],
  ek="Sızdırmazlık contası ve sağlam kilit mekanizması, kamerayı belirtilen derinliğe kadar sudan korur. Şeffaf ön camı görüntü kalitesini korurken düğmeler kap üzerinden kullanılabilir.",
  bilgi=("Dalış Kabı Kullanırken Dikkat Edilmesi Gerekenler",
         "Her dalıştan önce contanın temiz ve yerinde olduğunu kontrol edin, ilk kullanımda kabı kamera olmadan suya batırarak sızdırmazlık testi yapın. Tuzlu suda kullandıktan sonra kabı tatlı suyla durulayıp kurutun. İçeride buğulanmayı önlemek için buğu önleyici kağıt kullanılması önerilir."),
  kullanim=["Dalış ve şnorkel", "Sörf ve su sporları", "Havuz ve deniz çekimleri", "Yağmurlu ve zorlu hava koşulları"],
  ipucu=["Kabı kapatmadan önce contada saç veya kum olmadığından emin olun.",
         "Her kullanım sonrası tatlı suyla durulayın ve gölgede kurutun."],
  sss=[("Hangi kameraya uygun?", "Ürün adında belirtilen kamera modeline özel üretilmiştir.")]),
 "pocket": dict(
  tanim=["DJI Osmo Pocket kameranızın kullanım alanını genişleten pratik bir aksesuardır"],
  ek="Pocket serisinin kompakt yapısına uygun tasarımı sayesinde kameranızın taşınabilirliğini bozmaz; vlog, seyahat ve günlük çekimlerde size ek esneklik kazandırır.",
  bilgi=("Osmo Pocket Aksesuarları ile Daha Fazlası",
         "Manyetik standlar ve tripodlar kamerayı elinizden bağımsız sabitlemenizi, filtreler parlak ortamlarda sinematik hareket bulanıklığı yakalamanızı, ışık ve kılıflar ise farklı koşullarda daha rahat çekim yapmanızı sağlar. Uyumlu modeller ürün adında belirtilmiştir."),
  kullanim=["Vlog ve sosyal medya içerikleri", "Seyahat çekimleri", "Masa üstü ve canlı yayın kurulumları"],
  ipucu=["Manyetik bağlantılı ürünlerde kamerayı takmadan önce temas yüzeyinin temiz olduğundan emin olun."],
  sss=[("Pocket 3 ve Pocket 4 ile uyumlu mu?", "Uyumlu modeller ürün adında belirtilmiştir.")]),
 "telefon": dict(
  tanim=["akıllı telefonunuzu çekim ve kullanım sırasında güvenle sabitleyen pratik bir telefon tutucu aksesuarıdır"],
  ek="Ayarlanabilir yapısı sayesinde telefonu yatay veya dikey konumda istediğiniz açıda sabitleyebilirsiniz. İçerik üretimi, canlı yayın ve görüntülü görüşmelerde ellerinizi serbest bırakır.",
  bilgi=("Telefonla Daha Stabil Çekim",
         "Telefonla çekilen videolarda en büyük sorun el titremesi ve sabit olmayan kadrajdır. Sağlam bir tutucu, telefonu doğru yükseklik ve açıda sabitleyerek daha profesyonel görünen içerikler üretmenizi sağlar. MagSafe uyumlu modellerde uyumlu telefonlar ve manyetik kılıflar ile hızlı bağlantı yapılabilir."),
  kullanim=["Canlı yayın ve sosyal medya içerikleri", "Görüntülü görüşme ve online dersler", "Tarif, ürün ve masa üstü çekimler"],
  ipucu=["Kalın kılıflı telefonlarda tutucunun kavrama aralığını kontrol edin."],
  sss=[("Her telefonla uyumlu mu?", "Ürünün tutucu aralığına uyan akıllı telefonlarla uyumludur; MagSafe modellerde manyetik kılıf gerekebilir.")]),
 "aski": dict(
  tanim=["fotoğraf makinenizi rahat ve güvenli şekilde taşımanızı sağlayan şık bir kamera askısıdır"],
  ek="Dayanıklı malzemesi ve sağlam bağlantı uçları sayesinde kameranızı gün boyu güvenle taşırsınız. Klasik görünümü özellikle aynasız ve retro tasarımlı kameralara yakışır.",
  bilgi=("Boyun mu, Bilek Askısı mı?",
         "Boyun askıları kamerayı gün boyu taşımak ve iki elinizi serbest bırakmak için idealdir; bilek askıları ise kompakt ve hafif kameralarda hızlı ve çevik kullanım sağlar. Ağır gövde ve lens kombinasyonlarında geniş ve yastıklı askılar daha konforludur."),
  kullanim=["Sokak ve seyahat fotoğrafçılığı", "Günlük kullanım", "Etkinlik çekimleri"],
  ipucu=["Askının bağlantı uçlarını kullanım öncesi düzenli kontrol edin."],
  sss=[("Hangi kameralara takılır?", "Askı halkasına sahip fotoğraf makinelerinin çoğuna takılabilir.")]),
 "kol": dict(
  tanim=["fotoğraf makinenizin tutuşunu iyileştiren ve daha güvenli bir kavrama sağlayan bir kamera kolu (grip) aksesuarıdır"],
  ek="Kameranın altına sabitlenerek gövdeye ek bir tutma yüzeyi kazandırır; uzun süreli çekimlerde el yorgunluğunu azaltır. Retro görünümü kameranızın tasarımıyla uyum içindedir.",
  bilgi=("Kamera Kolu Ne Sağlar?",
         "Kompakt gövdeli kameralarda parmakların tutunacağı yüzey sınırlıdır. Kamera kolu kavramayı derinleştirerek kameranın elden kayma riskini azaltır ve tek elle çekimi kolaylaştırır. Uyumlu modeller ürün adında belirtilmiştir."),
  kullanim=["Sokak fotoğrafçılığı", "Seyahat ve günlük çekimler", "Tek elle hızlı çekim"],
  ipucu=["Kolu takarken alt vidayı kamerayı yormadan, elle sıkılık hissedilene kadar çevirin."],
  sss=[("Batarya kapağına erişim engellenir mi?", "Uyumlu modellerde tasarım, batarya ve kart erişimini dikkate alarak yapılmıştır.")]),
 "sarj": dict(
  tanim=["fotoğraf makinesi bataryalarınızı hızlı ve güvenli şekilde şarj etmeniz için tasarlanmış çok portlu bir şarj cihazıdır"],
  ek="Birden fazla bataryayı aynı anda şarj ederek çekim öncesi hazırlık süresini kısaltır. USB-C PD girişi sayesinde adaptör, powerbank veya araç şarjından beslenebilir; sahada büyük kolaylık sağlar.",
  bilgi=("Batarya Şarjında Doğru Kullanım",
         "Lityum iyon bataryalar tamamen boşalmadan şarj edilebilir; hafıza etkisi yoktur. Uzun süre kullanılmayacak bataryaların %40-60 doluluk oranında saklanması ömürlerini uzatır. Şarj cihazının ekranı veya ışıkları her bataryanın doluluk durumunu ayrı ayrı göstererek takibi kolaylaştırır. Uyumlu batarya modelleri ürün adında belirtilmiştir."),
  kullanim=["Düğün ve etkinlik gibi uzun çekim günleri", "Seyahat ve saha çekimleri", "Birden fazla bataryalı kullanıcılar"],
  ipucu=["Yüksek güçlü bir USB-C PD adaptör kullanarak en hızlı şarj süresini elde edin.",
         "Şarj sırasında cihazı havalandırmalı bir yüzeyde tutun."],
  sss=[("Orijinal bataryaları şarj eder mi?", "Evet, ürün adında belirtilen modellerin orijinal ve uyumlu bataryalarını şarj eder.")]),
 "batarya": dict(
  tanim=["fotoğraf makinenizin veya video kameranızın çalışma süresini uzatmak için tasarlanmış uyumlu bir bataryadır"],
  ek="Yüksek kaliteli hücreleri ve koruma devreleri sayesinde aşırı şarj, aşırı deşarj ve kısa devreye karşı güvenli kullanım sunar. Yedek batarya olarak çantanızda bulundurarak çekimi yarıda bırakmadan devam edebilirsiniz.",
  bilgi=("Yedek Batarya Kullanımı",
         "Özellikle aynasız gövdelerde ve video çekimlerinde batarya tüketimi yüksektir; en az bir yedek batarya bulundurmak profesyonel kullanımda standarttır. Bataryayı soğuk havada iç cebinizde taşımak performans kaybını azaltır. Uyumlu modeller ürün adında belirtilmiştir."),
  kullanim=["Yedek batarya olarak uzun çekimler", "Seyahat ve saha çekimleri", "Video ve etkinlik çekimleri"],
  ipucu=["İlk kullanımda bataryayı tam şarj edin.", "Bataryaları metal eşyalarla aynı cepte taşımayın."],
  sss=[("Orijinal batarya yerine kullanılır mı?", "Evet, ürün adında belirtilen modellerle uyumludur.")]),
 "powerbank": dict(
  tanim=["kamera bataryalarınızı ve mobil cihazlarınızı sahada şarj edebilmeniz için tasarlanmış taşınabilir bir güç çözümüdür"],
  ek="Çoklu çıkışları sayesinde telefon, kamera ve aksesuarları aynı anda besleyebilir. Kompakt yapısıyla çantada taşınır, prize erişimin olmadığı çekimlerde ekipmanınızı çalışır durumda tutar.",
  bilgi=("Sahada Güç Yönetimi",
         "Uzun çekim günlerinde ve seyahatte batarya yönetimi en kritik konulardan biridir. Powerbank kapasitesi (mAh) ve çıkış gücü (W) ne kadar yüksekse cihazlarınızı o kadar hızlı ve çok sayıda şarj edebilirsiniz. USB-C PD destekli modeller uyumlu cihazları hızlı şarj eder."),
  kullanim=["Saha ve seyahat çekimleri", "LED ışık, monitör ve telefon besleme", "Uzun süreli vlog ve canlı yayın"],
  ipucu=["Uçak yolculuğunda powerbanki kabin bagajında taşıyın.", "Uzun süre kullanmayacaksanız yarı dolu halde saklayın."],
  sss=[("Uçakta taşınabilir mi?", "Kapasitesi havayolu sınırları içindeki powerbankler kabin bagajında taşınabilir.")]),
 "aktarici": dict(
  tanim=["kameranızın görüntüsünü kablosuz olarak telefon, tablet veya monitöre aktarmanızı sağlayan bir görüntü aktarım cihazıdır"],
  ek="Kurulumu kolaydır ve düşük gecikmeli aktarım sayesinde kadrajı uzaktan kontrol edebilir, müşteri veya yönetmen ile görüntüyü anlık paylaşabilirsiniz.",
  bilgi=("Kablosuz Görüntü Aktarımı Ne Sağlar?",
         "Kameranın uzakta, yüksekte veya araç üzerinde olduğu çekimlerde kadrajı görmek zordur. Görüntü aktarıcı ile kadraj ve netlik kontrolünü bir ekrandan yapabilir, canlı yayın kurulumlarında kamerayı yayın sistemine kablosuz bağlayabilirsiniz. Uyumlu cihazlar ürün adında belirtilmiştir."),
  kullanim=["Vlog ve içerik üretimi", "Canlı yayın kurulumları", "Araç ve uzak noktadan çekimler"],
  ipucu=["En iyi bağlantı için verici ve alıcı arasında engel bırakmamaya çalışın."],
  sss=[("Hangi kameralarla çalışır?", "Ürün adında belirtilen kamera modelleriyle uyumludur.")]),
 "aksiyonkam": dict(
  tanim=["spor, seyahat ve günlük anılarınızı yüksek çözünürlükte kaydetmeniz için tasarlanmış kompakt bir aksiyon kamerasıdır"],
  ek="Küçük ve hafif gövdesi sayesinde kask, bisiklet gidonu veya göğüs askısı gibi farklı montajlarla kullanılabilir. Geniş açılı lensi hareketli sahneleri kadraja sığdırmanızı kolaylaştırır.",
  bilgi=("Aksiyon Kamerası ile Çekim",
         "Aksiyon kameraları zorlu koşullar için tasarlanmıştır; doğru montaj aksesuarlarıyla birinci şahıs bakış açısı yakalamak mümkündür. Yüksek kare hızında çekim yaparak sonradan ağır çekim videolar oluşturabilirsiniz. Su altı kullanımında uyumlu bir koruma kabı tercih edilmelidir."),
  kullanim=["Bisiklet, motosiklet ve outdoor sporlar", "Seyahat ve tatil videoları", "Vlog ve günlük çekimler"],
  ipucu=["Yüksek hızlı (V30 ve üzeri) bir microSD kart kullanın.", "Uzun çekimlerde yedek batarya bulundurun."],
  sss=[("Hangi hafıza kartını kullanmalıyım?", "Yüksek çözünürlüklü video için U3/V30 sınıfı bir microSD kart önerilir.")]),
 "montaj": dict(
  tanim=["kamera, monitör, ışık ve aksesuarlarınızı güvenle bağlamanızı sağlayan bir montaj aksesuarıdır",
         "rig ve stüdyo kurulumlarında ekipmanlarınızı istediğiniz noktaya sabitlemek için tasarlanmış bir bağlantı aksesuarıdır"],
  ek="Hassas işlenmiş metal yapısı uzun süreli kullanımda bile güvenli bağlantı sağlar. Standart vida ve bağlantı ölçüleri sayesinde farklı marka ekipmanlarla birlikte kullanılabilir.",
  bilgi=("Doğru Bağlantı Aparatı Seçimi",
         "Kamera ve aksesuar dünyasında en yaygın bağlantı ölçüleri 1/4\"-20 ve 3/8\"-16 vidalardır; ARRI tipi konumlandırma pimleri ise bağlantının dönmesini engeller. 15 mm çubuk (rod) sistemleri sinema kurulumlarında monitör, follow focus ve matte box gibi ekipmanları taşır. Uyumlu modeller ürün adında belirtilmiştir."),
  kullanim=["Kamera rig ve kafes kurulumları", "Monitör, ışık ve mikrofon montajı", "Stüdyo ve saha prodüksiyonları"],
  ipucu=["Vidaları aşırı sıkmayın; diş hasarını önlemek için elle sıkılık hissedilene kadar çevirmek yeterlidir.",
         "Çekim öncesi tüm bağlantıları kontrol edin."],
  sss=[("Hangi ekipmanlarla uyumlu?", "Standart 1/4\" ve 3/8\" vida bağlantısına sahip ekipmanlarla uyumludur.")]),
 "reftutucu": dict(
  tanim=["reflektörü ışık standına sabitleyerek istediğiniz açıda tutmanızı sağlayan bir reflektör tutucu klipsidir"],
  ek="Bir asistana ihtiyaç duymadan reflektörü konumlandırmanızı sağlar; 1/4\" ve 3/8\" vida adaptörleri sayesinde farklı aksesuarların montajında da kullanılabilir.",
  bilgi=("Tek Başına Çekimde Reflektör",
         "Reflektörü elde tutmak hem açıyı sabit tutmayı zorlaştırır hem de bir yardımcı gerektirir. Tutucu klips reflektörü standa sabitleyerek her karede aynı dolgu ışığını elde etmenizi sağlar."),
  kullanim=["Portre ve ürün çekimleri", "Tek kişilik stüdyo kurulumları", "Fon ve difüzör sabitleme"],
  ipucu=["Rüzgarlı havada standa kum torbası koymayı unutmayın."],
  sss=[("Hangi standlara takılır?", "5/8\" (16 mm) uçlu standart ışık standlarına takılır.")]),
 "aksesuar": dict(
  tanim=["fotoğraf ve video ekipmanlarınızı tamamlayan, kullanımı kolaylaştıran pratik bir aksesuardır"],
  ek="Dayanıklı yapısı ve kullanışlı tasarımı sayesinde günlük çekimlerde ve sahada güvenle kullanılabilir.",
  bilgi=("Ekipmanınızı Tamamlayın",
         "Doğru aksesuarlar ekipmanınızın kullanım alanını genişletir ve çekim sürecini hızlandırır. Uyumlu modeller ve ölçüler ürün adında ve teknik özelliklerde belirtilmiştir."),
  kullanim=["Fotoğraf ve video çekimleri", "Stüdyo ve saha kurulumları"],
  ipucu=["Kullanım öncesi uyumluluk bilgisini kontrol edin."],
  sss=[]),
}


# ------------------------------------------------------------------ addan olgu
def ad_olgulari(ad):
    o = []
    m = re.search(r"(\d{2,3}(?:[.,]\d)?)\s?cm", ad)
    if m:
        o.append(("Boy/ölçü", m.group(1) + " cm"))
    m = re.search(r"(\d{2,3}(?:\.\d)?)\s?mm\b", ad)
    if m and not re.search(r"\d+x\d+mm", ad):
        o.append(("Çap", m.group(1) + " mm"))
    m = re.search(r"(\d{1,2})\s?(L|lt|Litre)\b", ad)
    if m:
        o.append(("Hacim", m.group(1) + " litre"))
    m = re.search(r"(\d{3,5})\s?mAh", ad)
    if m:
        o.append(("Batarya kapasitesi", m.group(1) + " mAh"))
    m = re.search(r"(\d{1,3})\s?W\b", ad)
    if m:
        o.append(("Güç", m.group(1) + " W"))
    m = re.search(r"(\d{1,2}x\d{2})\s?mm", ad)
    if m:
        o.append(("Büyütme x objektif çapı", m.group(1) + " mm"))
    m = re.search(r"(\d{1,2})\s?(kg|Kg)\b", ad)
    if m:
        o.append(("Taşıma kapasitesi", m.group(1) + " kg"))
    return o


def model_kodu(ad):
    m = re.search(r"\b(KF\d{2}\.\d{2,4}[A-Z0-9]*|SKU\.\d{3,5}|\d{4}[A-Z]?)\b", ad)
    return m.group(1) if m else ""


def kisa_ad(ad, marka):
    """Kutu içeriği için kısa ürün adı (ilk 6-8 kelime)."""
    k = ad.split(" ")
    return " ".join(k[:8])


# ------------------------------------------------------------------ açıklama
def yaz(ad, marka, details):
    ad = ad_temizle(ad)
    tip = tip_bul(ad)
    t = T.get(tip, T["aksesuar"])
    ozellik, teknik, uyum, kutu = olgular(details, ad)
    anahtar = ad
    out = [f'<div style="{STYLE}">', f"<div><strong>{esc(ad)}</strong></div>", BOS]
    out.append(f"<div>{esc(ad)}, {sec(anahtar, t['tanim'])}.</div>")
    out.append(f"<div>{esc(t['ek'])}</div>")
    out.append(f"<div>Foto Ekspres olarak {esc(marka)} ürünlerini Resmi Türkiye Garantili ve güvenli alışveriş imkânıyla sunuyoruz.</div>")
    out.append(BOS)
    if len(ozellik) >= 2:
        out.append("<div><strong>Öne Çıkan Özellikler</strong></div>")
        out += [f"<div>{esc(x)}</div>" for x in ozellik]
        out.append(BOS)
    b, metin = t["bilgi"]
    out += [f"<div><strong>{esc(b)}</strong></div>", f"<div>{esc(metin)}</div>", BOS]
    if uyum:
        out.append("<div><strong>Uyumluluk</strong></div>")
        out += [f"<div>{esc(x)}</div>" for x in uyum]
        out.append(BOS)
    out.append("<div><strong>Kullanım Alanları</strong></div>")
    out += [f"<div>{esc(x)}</div>" for x in t["kullanim"]]
    out.append(BOS)
    tek = list(teknik)
    if not tek:
        tek = [("Marka", marka)] + ([("Model", model_kodu(ad))] if model_kodu(ad) else []) + ad_olgulari(ad)
    elif not any(re.search(r"(?i)marka", k) for k, _ in tek):
        tek.insert(0, ("Marka", marka))
    out.append("<div><strong>Teknik Özellikler</strong></div>")
    out += [f"<div><strong>{esc(k)}:</strong> {esc(v)}</div>" for k, v in tek]
    out.append(BOS)
    out.append("<div><strong>Kutu İçeriği</strong></div>")
    if kutu:
        out += [f"<div>{esc(x)}</div>" for x in kutu]
    else:
        out.append(f"<div>1 x {esc(kisa_ad(ad, marka))}</div>")
    out.append(BOS)
    out.append("<div><strong>Kullanım İpuçları</strong></div>")
    out += [f"<div>{esc(x)}</div>" for x in t["ipucu"]]
    out.append(BOS)
    sss = list(t["sss"]) + [("Ürün garantili mi?", "Evet, Foto Ekspres'te satılan tüm ürünler Resmi Türkiye Garantili olarak gönderilir."),
                            ("Mağazanızda görebilir miyim?", "Sirkeci'deki mağazamızda ürünleri yakından inceleyebilir, uzman ekibimizden destek alabilirsiniz.")]
    out.append("<div><strong>Sık Sorulan Sorular</strong></div>")
    for i, (q, c) in enumerate(sss):
        out += [f"<div><strong>{esc(q)}</strong></div>", f"<div>{esc(c)}</div>"]
        if i < len(sss) - 1:
            out.append(BOS)
    out += [BOS, "<div><strong>Neden Foto Ekspres?</strong></div>"] + [f"<div>{x}</div>" for x in NEDEN] + ["</div>"]
    return ad, tip, "\n".join(out)
