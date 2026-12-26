# Patimleç'e katkı

En kolay ve en çok beklediğimiz katkı: **kendi karakterin**. Tek bir küçük dosya, kod yok.

## Karakter eklemek

### Tarayıcıdan, git kurmadan

1. Sitedeki **atölyede** karakterini tasarla.
2. **GitHub'da PR aç** düğmesine bas. Dosya hazır doldurulmuş olarak açılır; GitHub projeyi senin hesabına çatallar.
3. **Propose new file**, ardından **Create pull request** de.

Otomatik kontrol bir iki dakika içinde alanları denetler ve karakterinin altı pozluk resmini PR'ın **Checks > onizleme** ekine koyar.

### Kendi bilgisayarında

```bash
git clone https://github.com/KULLANICI-ADIN/patimlec      # önce projeyi çatalla (Fork)
cd patimlec
git checkout -b karakter/tarcin
cp karakterler/zerdali.json karakterler/tarcin.json       # düzenle
python3 tests/test_characters.py karakterler/tarcin.json  # denetle
git add karakterler/tarcin.json
git commit -m "Karakter: Tarçın"
git push -u origin karakter/tarcin
```

GitHub'ın verdiği bağlantıdan PR'ı aç. Denemek için dosyayı Linux'ta `~/.config/patimlec/karakterler/`, Windows'ta
`%APPDATA%\patimlec\karakterler\`, macOS'ta `~/Library/Application Support/patimlec/karakterler/` klasörüne koyman yeterli;
Patimleç'i yeniden açınca ayarlarda görünür.

### Dosyanın içi

```json
{
  "ad": "Tarçın",
  "slogan": "Tarçın kokusuna geri döner.",
  "yapan": "github-adin",
  "renkler": {
    "tuy": "#c9764a", "golge": "#ad5d36", "acik": "#ffe9d2", "desen": "#7d3a22",
    "tasma": "#3aa39a", "goz": "#3b2620", "zemin": "#2c4a7c"
  },
  "bicim": { "kulak_boy": 1.1, "kuyruk_kabarik": 0.7 },
  "desen": { "maske": 0.8, "kuyruk_ucu": "acik" }
}
```

Dosya adı karakterin kısa adıdır: küçük harf, rakam, tire (`tarcin.json`). `bicim` ve `desen` isteğe bağlı; yazmadığın alan varsayılanını alır.

| Renk | Nerede |
|---|---|
| `tuy`, `golge` | Gövde ve gövdenin gölgede kalan yanı |
| `acik` | Karın, burun çevresi, çorap, maske |
| `desen` | Çizgiler, benekler, kuyruk halkaları |
| `tasma`, `goz` | Tasma ve göz bebeği |
| `zemin` | Sitedeki sahnesinin rengi; tüyden belirgin farklı olmalı |

| `bicim` | Varsayılan | Aralık | Ne yapar |
|---|---|---|---|
| `bas` | 1 | 0.85 - 1.15 | Baş büyüklüğü |
| `govde` | 1 | 0.85 - 1.3 | Tombulluk |
| `kulak_boy` | 1 | 0.5 - 1.8 | 1.8 tavşan kulağı gibi uzun |
| `kulak_en` | 1 | 0.7 - 1.3 | Kulak genişliği |
| `kulak_yuvarlak` | 0 | 0 - 1 | 0 sivri, 1 yusyuvarlak |
| `kuyruk_boy` | 1 | 0.2 - 1.25 | 0.2 ponpon |
| `kuyruk_kalin` | 1 | 0.7 - 1.6 | Kalınlık |
| `kuyruk_kabarik` | 0 | 0 - 1 | Ortası şişkin, tilki gibi |

| `desen` | Varsayılan | Aralık |
|---|---|---|
| `cizgi`, `halka`, `corap` | 1 | 0 - 1 |
| `benek`, `maske` | 0 | 0 - 1 |
| `kuyruk_ucu` | `"desen"` | `"yok"`, `"desen"`, `"acik"` |

### Kabul ölçütleri

- **Özgün olmalı.** Film, dizi, oyun, çizgi roman ve marka karakterleri, onların renk ve adla tanınan benzerleri kabul edilmez. Gerçek bir kişiyi hedef alan karakterler de.
- Adı ve huyu herkesin yanında okunabilir olmalı.
- Bir PR'da bir karakter. Başkasının karakterini değiştiren PR için önce sahibine sor.
- PR açarak dosyanın sana ait olduğunu ve MIT lisansıyla yayımlanmasını kabul ettiğini söylemiş olursun. Karakterin altında hep senin adın görünür.

## Kod katkısı

```bash
python3 tests/test_engine.py        # davranış ve fizik, Qt gerekmez
python3 tests/test_characters.py
python3 tests/test_site.py          # sitedeki motor masaüstüyle aynı mı (node ister)
python3 site/derle.py --sun         # siteyi http://localhost:8123 adresinde aç
```

| Ne değişecek | Nerede |
|---|---|
| Davranış, yürüyüş, zamanlama | `patimlec/engine.py` |
| İskelet, oranlar | `patimlec/rig.py` |
| Yüzey, çizgi, desen, yüz | `shader/cat.frag`, sonra `shader/derle.sh` |
| Yeni işletim sistemi ya da masaüstü | `patimlec/platforms/` |
| Site | `site/` (`motor.js` elle yazılmaz, Python'dan çevrilir) |

- `engine.py` ve `rig.py` sitede de çalışır. `site/cevir.py`'nin bilmediği bir Python özelliği kullanırsan derleme durur ve hangi satır olduğunu söyler.
- Davranışı değiştiren PR'a kısa bir video ya da ekran kaydı ekle. Hareket anlatmakla görülmüyor.
- Hiçbir poz bir karede sıçramamalı; bunun için test var.
- Büyük bir değişikliğe başlamadan önce konu (issue) aç, boşa emek harcanmasın.

Davranış kuralları: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
