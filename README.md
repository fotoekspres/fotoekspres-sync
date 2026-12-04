# fotoekspres-sync
Foto Ekspres stok ve fiyat senkronizasyonu

## Rakibe göre fiyat (KLAS KART)
`rakip_fiyat.csv` içindeki ürünlerde (sku + Nova / Ak Elektronik / Fotografium ürün linkleri) fiyat, `sync.py` her çalıştığında `rakip_fiyat.py` ile belirlenir:
- Stokta olan satıcılar (Klas, Nova, Ak, Fotografium) ucuzdan pahalıya sıralanır.
- Fiyat = 2. ucuz satıcı − 1 TL; ama en ucuz satıcı × 1,06'nın altına inmez.
- Tek satıcı stokta: Klas ise Klas + grup marjı, başka firmaysa o fiyat × 1,06. Hiç stok yoksa stok 0.
- Klas'ın %50'sinden ucuz rakip fiyatı şüpheli sayılır, kullanılmaz. Okunamayan rakip sayfası o turda hesaba katılmaz.
- Rapor: `rapor/rakip_fiyat.txt`. Bir ürünü kuraldan çıkarmak için satırını `rakip_fiyat.csv`'den silmek yeterli.
