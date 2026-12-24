<p align="center">
  <img src="docs/media/banner.jpg" alt="Fresh Aisle" width="100%">
</p>

<h1 align="center">Fresh Aisle</h1>

<p align="center">
  <b>Run the corner supermarket. Every day. Every season.</b><br>
  <i>Mahallenin marketini işlet. Her gün, her mevsim.</i>
</p>

<p align="center">
  <a href="https://github.com/furkhangul/Fresh-Aisle/releases/latest"><img alt="Download" src="https://img.shields.io/github/v/release/furkhangul/Fresh-Aisle?label=download&color=2e7d4f"></a>
  <img alt="Godot 4.8" src="https://img.shields.io/badge/Godot-4.8-478cbf?logo=godotengine&logoColor=white">
  <img alt="Platforms" src="https://img.shields.io/badge/platforms-macOS%20%7C%20Windows-555">
  <img alt="Status" src="https://img.shields.io/badge/status-early%20prototype-f0a020">
  <img alt="License" src="https://img.shields.io/badge/license-All%20rights%20reserved-b03030">
</p>

<p align="center">
  <a href="#-türkçe">🇹🇷 Türkçe</a> ·
  <a href="#-english">🇬🇧 English</a> ·
  <a href="docs/media/video/fresh_aisle_trailer.mp4">🎬 Fragman / Trailer</a> ·
  <a href="#️-ekran-görüntüleri--screenshots">🖼️ Görseller / Screenshots</a>
</p>

<table>
  <tr>
    <td width="50%"><img src="docs/media/gif/timelapse.gif" alt="Dusk to night timelapse"><br><sub>Gün batımından geceye · <i>Dusk to night timelapse</i></sub></td>
    <td width="50%"><img src="docs/media/gif/store.gif" alt="Customers shopping"><br><sub>Alışveriş yapan müşteriler · <i>Customers shopping</i></sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/media/gif/checkout.gif" alt="A hired cashier at work"><br><sub>İşe alınan kasiyer çalışıyor · <i>A hired cashier at work</i></sub></td>
    <td width="50%"><img src="docs/media/gif/stocking.gif" alt="Stocking a shelf"><br><sub>Koliden rafa ürün dizme · <i>Stocking a shelf from a case</i></sub></td>
  </tr>
</table>

> 🎬 **Fragman / Trailer (52 sn, müzikli · with music):** [`fresh_aisle_trailer.mp4`](docs/media/video/fresh_aisle_trailer.mp4)
> Tek tek klipler / single clips: [timelapse](docs/media/video/timelapse.mp4) · [store](docs/media/video/store.mp4) · [checkout](docs/media/video/checkout.mp4) · [stocking](docs/media/video/stocking.mp4)

---

## 🇹🇷 Türkçe

### Fresh Aisle nedir?

Fresh Aisle, birinci şahıs kameradan oynanan 3D bir **süpermarket işletme simülasyonu**. Üstüne bir de **zaman boyutu** ekliyor, yani "3D + zaman".

Mahalledeki küçük bir marketi devralıyorsun. Günlük işler senin elinde:
- koliler gelir, rafları dizersin;
- fiyat etiketlerini basarsın;
- kasada ürün okutup para üstü verirsin;
- toptancıdan ertesi güne sipariş geçersin.

Zaman da işin içinde. Günler, haftalar ve mevsimler geçer; fiyatlar enflasyonla artar, ürünlerin son kullanma tarihi dolar, hava durumu ve maaş günleri talebi değiştirir. Mahallenin 380 sakini de onlara nasıl davrandığını hatırlar.

> **Durum:** Erken prototip (v0.3). Baştan sona oynanabilir, ama Steam sürümü için denge ve içerik çalışması sürüyor. Oyun 11 dilde: İngilizce, Türkçe, Almanca, Fransızca, İspanyolca, İtalyanca, Brezilya Portekizcesi, Rusça, Japonca, Çince (sadeleştirilmiş) ve Korece. Dil, ayarlardan değiştirilir; ilk açılışta işletim sisteminin dili seçilir.

### İndir ve oyna

| Platform | Dosya | Nasıl açılır |
|---|---|---|
| **macOS** (Apple Silicon ve Intel) | [`Fresh-Aisle-macOS.zip`](https://github.com/furkhangul/Fresh-Aisle/releases/latest) | Zip'i aç. İlk açılışta `Fresh Aisle.app` → **sağ tık → Aç → Aç** (uygulama imzasız olduğu için macOS uyarı verir). |
| **Windows** (64 bit) | [`Fresh-Aisle-Windows.zip`](https://github.com/furkhangul/Fresh-Aisle/releases/latest) | Zip'i bir klasöre aç, `FreshAisle.exe`'yi çalıştır. SmartScreen uyarısında **Ek bilgi → Yine de çalıştır**. |

Önerilen sistem: 8 GB RAM, Vulkan veya Metal destekleyen bir ekran kartı (2016 sonrası çoğu kart, Apple M1 ve üstü).

> Windows sürümü dışa aktarıldı ama gerçek bir Windows bilgisayarda henüz denenmedi. Sorun yaşarsan lütfen [issue aç](https://github.com/furkhangul/Fresh-Aisle/issues).

#### Steam kütüphanende oynamak
Steam → sol altta **Oyun Ekle → Steam Dışı Bir Oyun Ekle…** → **Gözat** → `Fresh Aisle.app` (veya `FreshAisle.exe`) → **Seçili Programları Ekle**. Oyun kütüphanende görünür; Steam arayüzü ve ekran görüntüsü tuşu da çalışır.

### v0.2 ve v0.3'te yeni olanlar

- **158 ürün** (önceki 62'den): yeni reyonlar, Türk ürünleri dahil.
- **Mağaza genişletme** aşamaları ve ikinci kasa hattı.
- **Çalışanlar:** kasiyerin yanında stokçu, temizlikçi ve güvenlik görevlisi.
- **Olaylar:** tatil ve etkinlik takvimi, haber başlıkları, mevsimlik süslemeler, indirim kampanyaları.
- **Rekabet ve sözleşmeler:** rakip zincirin kampanyaları, tedarikçi sözleşmeleri, sadakat kartı, telefonla sipariş.
- **Riskler:** dökülen ürünler, hırsızlık, banka kredisi, iflas.
- **25 başarım**, haftalık istatistik grafikleri.
- **Yeni Oyun ekranı:** mağaza adı, Rahat / Normal / Zor, sandbox modu ve 3 kayıt yuvası.
- **Araçlar:** alışveriş arabası, palet transpaleti, fiyat etiketi tabancası.
- **Dekorasyon ve fotoğraf modu** (F2).
- **Arayüz:** ok işaretli eğitim, gamepad desteği, renk körlüğü paleti, yazı boyutu, tuş atama.
- **30'dan fazla müşteri modeli**, uyarlanabilir müzik, zemine göre ayak sesleri.
- **Işık ve görüntü:** yansımalar, ışık huzmeleri, ıslak sokaklar; ayrıca düşük donanım için "Performans" kalite seviyesi.

- **İlk kez ipuçları:** ilk kez bir şey yaptığında küçük bir kart çıkar; ayarlardan kapatılır ya da yeniden oynatılır.
- **Günlük görevler, gün özeti, düşük stok uyarısı, "dünkü siparişi tekrarla", önerilen fiyat ve istek listesi.**

> Not: yeni görünüm ve arayüz İngilizce ekran görüntüleriyle gözle kontrol edildi (aşağıdaki görüntüler bu sürümden). Diğer 10 dildeki ekranlar yalnızca otomatik yerleşim kontrolünden geçti.

### Kontroller

| Tuş | İş |
|---|---|
| **WASD** / fare | Yürü / etrafa bak |
| **Shift** | Koş (koli taşırken koşulmaz) |
| **E** / sol tık | Koliyi al · rafa ürün koy (basılı tut) · fiyat etiketine bakıp fiyatı değiştir · kasaya geç · bilgisayarı kullan |
| **Sağ tık** | Raftaki ürünü koliye geri al |
| **G** | Koliyi yere bırak |
| **Tab** | Telefon: bugünün kasası, stok ve fiyatlar, yorumlar, hava durumu, personel, uyku |
| **Esc** | Menü, kaydet, ayarlar |
| **F5** | Hızlı kayıt |

### Bir günün akışı

1. **07:00:** Dün gece verdiğin sipariş arka depodaki palete gelir.
2. Kolileri raflara dizersin. Her ürünün yeri bellidir:
   - kuru gıda rafa,
   - süt ürünleri soğuk dolaba (2. seviyede açılır),
   - dondurulmuşlar dondurucuya.
3. Bir fiyat etiketine bakıp **E**'ye basınca ürünün maliyetini, piyasa fiyatını ve kâr marjını görürsün. Fiyatı çok yüksek koyarsan müşteri ürünü rafa geri bırakır ve kötü yorum yazar.
4. **08:00:** Kapılar açılır, müşteriler alışveriş listeleriyle gelir. Aradığını bulamayan ya da kuyrukta fazla bekleyen sinirlenip çıkar.
5. Kasada banttaki ürünlere tıklayıp okutursun.
   - Kartla ödeyen müşteride tutarı terminale girersin.
   - Nakit ödeyene doğru para üstünü verirsin. Yanlış verirsen fark senin kasandan çıkar.
   - Kasada durmak istemezsen telefondan günlük maaşla **kasiyer işe alabilirsin**.
6. Arka ofisteki bilgisayardaki **SupplyNet** uygulamasından ertesi sabah için sipariş geçersin. Hızlı teslimat da var, ama pahalı.
7. **22:00:** Mağaza kapanır. Telefondan **Lock up and sleep** seçip gün sonu raporunu okursun. Raporda şunlar var:
   - ciro ve maliyet,
   - kira ve elektrik,
   - bozulup atılan ürünler,
   - kaçan satışlar,
   - en çok satanlar,
   - puandaki değişim.

Ciro arttıkça **mağaza seviyesi** yükselir ve yeni ürün grupları açılır: süt ürünleri (2. seviye), manav (3), ekmek (4), dondurulmuş (5), ev ürünleri (6).

### Simülasyonun içinde neler var

- **Zaman:**
  - 1 gerçek saniye = 1 oyun dakikası.
  - Mağaza pazartesi–cumartesi 08–22, pazar 10–18 açık.
  - Mevsimler 14 gün, bir yıl 56 gün sürüyor.
  - Gece–gündüz ışığı, sokak lambaları, neon tabela, yağmur, kar ve mevsimlik posterler zamanla değişir.
- **Ekonomi:**
  - giderler: kira, faturalar, soğutucuların elektriği, vergi;
  - muhasebe kuruşu kuruşuna tutulur;
  - haftalık enflasyon var;
  - toptan fiyatlar arz ve talebe tepki verir.
- **Talep:**
  - Satın alma olasılığı, fiyatın piyasa fiyatına oranına bağlı bir S eğrisiyle hesaplanır.
  - Fiyat hassasiyeti ve bütçe müşteri tipine göre değişir.
  - Mevsim ve hava etkiler: sıcakta içecek ve dondurma, yağmurda şemsiye ve çorba, karda çay ve kahve satar; kötü havada müşteri azalır.
  - Maaş günleri ve mahalle etkinlikleri talebi değiştirir.
- **Mahalle:**
  - 150 hanede 380 sakin yaşar; 7 farklı alışveriş tipi var.
  - Sadakat ve ağızdan ağıza yayılma işler.
  - Müşteriler yazılı yorum bırakır.
  - Mahalle büyüyebilir ya da göç verebilir.
- **Stok:**
  - Her ürün tek tek, kendi son kullanma tarihiyle tutulur.
  - Raftan önce eski ürün alınır (ilk giren ilk çıkar).
  - Tarihi geçen ürün çöpe gider ve itibarı düşürür.
- **Müşteriler:**
  - 30'dan fazla karakter modeli var.
  - Mağazada yol bularak dolaşırlar.
  - Alışveriş listesi, bütçe ve sabır her müşteride ayrıdır.
  - Sırada beklerler; kızınca sepetlerini bırakıp giderler.
- **Ses:**
  - 130'dan fazla ses dosyası var.
  - Ortam sesi mağazanın doluluğuna göre değişir.
  - Mağazada çalan bir radyo var.

### Kaynak koddan çalıştırma

```bash
git clone https://github.com/furkhangul/Fresh-Aisle.git
cd Fresh-Aisle
godot --path .                 # Godot 4.8 gerekli: https://godotengine.org/download
```

Geliştirici komutları:

| Komut | Ne yapar |
|---|---|
| `godot --headless --path . -s tests/run_tests.gd` | Simülasyon birim testleri (26 test) |
| `godot --headless --path . -- --autostart --itest` | Uçtan uca etkileşim testi (31 kontrol: koli, raf, fiyat, kasa, kasiyer, kayıt) |
| `godot --headless --path . -- --autostart --bot --days=1` | Bir oyun gününü otomatik oynayan bot ve gün sonu raporu |
| `godot --path . -- --autostart --shots=/mutlak/klasör` | 16 ekran görüntüsünden oluşan görsel tur |
| `godot --path . --write-movie out.avi --fixed-fps 30 -- --autostart --cine=timelapse` | Fragman çekimi (`timelapse`, `store`, `checkout`, `stocking`) |
| `godot --headless --path . --export-release "macOS" "build/macos/Fresh Aisle.zip"` | macOS paketi (`"Windows"` ön ayarı da hazır) |

### Proje yapısı

```
assets/      3D modeller, karakterler, dokular, sesler, 2D sanat
data/        ürünler, ayarlar, müşteri tipleri, hava, etkinlikler (JSON)
docs/        tasarım belgesi (GDD), teknik sözleşmeler (TECH), geliştirme günlüğü, medya
scenes/      ana sahne
scripts/
  autoload/  saat, ekonomi, envanter, sipariş, nüfus, itibar, kayıt
  sim/       sahneden bağımsız saf simülasyon mantığı
  game/      3D dünya: oyuncu, raflar, kasa, müşteriler, gece-gündüz
  ui/        HUD, telefon, SupplyNet, menüler
tests/       birim testleri ve 56 günlük yıl simülasyonu
tools/       Blender ve ses üretim betikleri
```

### Yol haritası

- [x] Oynanabilir gün döngüsü, ekonomi, mahalle, mevsimler
- [x] macOS ve Windows paketleri
- [x] 11 dilde çeviri
- [x] Mağaza genişletme, çalışanlar, dökülen ürünler, hırsızlık, 25 başarım
- [ ] Steam başarımları ve bulut kaydı (GodotSteam)
- [ ] Diğer 10 dilde gözle kontrol ve gerçek Windows testi
- [ ] Bir haftalık ve bir yıllık oyun dengesi
- [ ] Steam mağaza sayfası ve imzalı macOS sürümü

### Geliştirme

Fresh Aisle, [furkhangul](https://github.com/furkhangul) tarafından geliştiriliyor.

**Yapay zekâ beyanı:** Oyunun kodunun, 2D görsellerinin (logo, tabelalar, posterler, menü görselleri) ve bazı prosedürel modellerinin üretiminde yapay zekâ destekli araçlar kullanıldı. Üretilen görsellerin listesi [`assets/art/MANIFEST.md`](assets/art/MANIFEST.md) dosyasında. Sesler ve müzik gerçek kayıtlardır; kaynakları aşağıda.

### Kaynakça ve teşekkür

Projede yalnızca ücretsiz ve ticari kullanıma izin veren lisanslı varlıklar kullanıldı: CC0, CC-BY 4.0, SIL OFL 1.1 ve Sonniss GDC lisansı.

- **3D karakterler ve animasyonlar:** [Quaternius](https://quaternius.com) (CC0)
- **Manav ve fırın modelleri:** [Kenney](https://kenney.nl) (CC0)
- **Dokular:** [Poly Haven](https://polyhaven.com), [ambientCG](https://ambientcg.com) (CC0)
- **Font:** Poppins, Indian Type Foundry (SIL OFL 1.1)
- **Müzik:** Kevin MacLeod, [incompetech.com](https://incompetech.com) (CC-BY 4.0)
- **Ses efektleri ve ortam sesleri:** [Sonniss #GameAudioGDC](https://sonniss.com/gameaudiogdc) (telifsiz ticari lisans), Kenney, OpenGameArt ve Freesound sanatçıları (CC0)

Her dosyanın yazarı, kaynağı ve lisansı şu dosyalarda tek tek listeleniyor:
- [`CREDITS.md`](CREDITS.md)
- [`docs/SOURCES.md`](docs/SOURCES.md)
- [`assets/audio/SOURCES.md`](assets/audio/SOURCES.md)

Tasarımda yararlanılan modeller:
- fiyat tepkisi için lojistik (sigmoid) talep eğrisi,
- müşteri sadakati için üstel hareketli ortalama,
- stok için FIFO raf dönüşü ve son kullanma takibi.

Ayrıntılar: [`docs/GDD.md`](docs/GDD.md).

### Lisans

© 2026 furkhangul. **Tüm hakları saklıdır.** Kaynak kod incelemeye açıktır, ancak izin almadan kopyalanamaz, değiştirilemez ve dağıtılamaz. Üçüncü taraf varlıklar kendi lisanslarına tabidir. Ayrıntılar: [`LICENSE`](LICENSE).

---

## 🇬🇧 English

### What is Fresh Aisle?

Fresh Aisle is a first-person 3D **supermarket management sim** with a **time dimension** on top: 3D plus time.

You take over a small corner store, and the day-to-day work is yours:
- cases arrive and you stock the shelves;
- you print the price labels;
- you scan items at the till and count out change;
- you order from the wholesaler for the next morning.

Time matters too. Days, weeks and seasons pass, prices inflate, food expires, and weather and paydays change demand. The neighbourhood's 380 residents remember how you treated them.

> **Status:** early prototype (v0.3). It is playable end to end; balance and content work for a Steam release is ongoing. The game is available in 11 languages: English, Turkish, German, French, Spanish, Italian, Brazilian Portuguese, Russian, Japanese, Simplified Chinese and Korean. Change it in Settings; the first launch follows your system language.

### Download and play

| Platform | File | How to open |
|---|---|---|
| **macOS** (Apple Silicon and Intel) | [`Fresh-Aisle-macOS.zip`](https://github.com/furkhangul/Fresh-Aisle/releases/latest) | Unzip. On first launch, **right-click `Fresh Aisle.app` → Open → Open** (the app is not signed yet). |
| **Windows** (64-bit) | [`Fresh-Aisle-Windows.zip`](https://github.com/furkhangul/Fresh-Aisle/releases/latest) | Unzip to a folder and run `FreshAisle.exe`. On the SmartScreen warning, choose **More info → Run anyway**. |

Recommended: 8 GB RAM and a Vulkan- or Metal-capable GPU (most cards from 2016 onwards, Apple M1 and later).

> The Windows build was exported but has not been tested on a real Windows PC yet. If it does not work for you, please [open an issue](https://github.com/furkhangul/Fresh-Aisle/issues).

#### Play it from your Steam library
Steam → **Add a Game → Add a Non-Steam Game…** (bottom left) → **Browse** → `Fresh Aisle.app` (or `FreshAisle.exe`) → **Add Selected Programs**. The game then shows in your library, with the Steam overlay and screenshot key.

### New in v0.2 and v0.3

- **158 products** (up from 62): new aisles, including Turkish goods.
- **Store expansion** stages and a second checkout lane.
- **Staff:** a stocker, a cleaner and a security guard alongside the cashier.
- **Events:** a holiday and event calendar, news headlines, seasonal decorations, sales campaigns.
- **Competition and contracts:** rival chain campaigns, supplier contracts, a loyalty card, phone orders.
- **Risks:** spills, shoplifting, bank loans, bankruptcy.
- **25 achievements** and weekly statistics charts.
- **New Game screen:** store name, Relaxed / Normal / Hard, sandbox mode and 3 save slots.
- **Tools:** shopping trolley, pallet jack, price gun.
- **Decoration and photo mode** (F2).
- **Interface:** arrow-guided tutorial, gamepad support, colour-blind palette, text size, key rebinding.
- **30+ shopper models**, adaptive music, surface-aware footsteps.
- **Look:** reflections, light shafts, wet streets, plus a "Performance" quality tier for older hardware.

- **First-time tips:** a small card the first time you do something; switch off or replay them in Settings.
- **Daily challenges, day highlights, low-stock alerts, "reorder yesterday", suggested price and a wish list.**

> Note: the new look and interface were checked by eye in English screenshots (the images below are from this version). The other 10 languages have only passed the automated layout check.

### Controls

| Key | Action |
|---|---|
| **WASD** / mouse | Walk / look around |
| **Shift** | Run (not while carrying a case) |
| **E** / left click | Pick up a case · stock a shelf (hold) · look at a price tag to change the price · take the till · use the computer |
| **Right click** | Take an item back from the shelf into the case |
| **G** | Drop the case |
| **Tab** | Phone: today's takings, stock and prices, reviews, weather, staff, sleep |
| **Esc** | Menu, save, settings |
| **F5** | Quick save |

### A day in the store

1. **07:00:** last night's order arrives on the pallet in the back room.
2. You stock the shelves. Every product has its place:
   - dry goods on shelves,
   - dairy in the fridges (unlocks at level 2),
   - frozen food in the freezer.
3. Look at a price tag and press **E** to see the product's cost, market price and margin. If you price too high, customers put the item back and write bad reviews.
4. **08:00:** the doors open and customers arrive with shopping lists. Anyone who can't find what they came for, or waits too long in the queue, leaves angry.
5. At the till you click the items on the belt to scan them.
   - Card payers: type the amount into the terminal.
   - Cash payers: hand back the right change. Mistakes come out of your own till.
   - Don't want to stand at the till? **Hire a cashier** for a daily wage from your phone.
6. Order tomorrow's stock in **SupplyNet**, on the back-office computer. Express delivery is available, at a price.
7. **22:00:** closing time. Choose **Lock up and sleep** on your phone and read the end-of-day report:
   - revenue and cost of goods,
   - rent and electricity,
   - spoiled stock,
   - lost sales,
   - best sellers,
   - change in your rating.

As revenue grows, your **store level** rises and new departments unlock: dairy (level 2), produce (3), bakery (4), frozen (5) and household (6).

### What's inside the simulation

- **Time:**
  - 1 real second = 1 game minute.
  - The store is open Monday–Saturday 08–22 and Sunday 10–18.
  - Seasons last 14 days; a year is 56 days.
  - Daylight, street lamps, the neon sign, rain, snow and the seasonal posters all change over time.
- **Economy:**
  - costs: rent, utilities, power for the refrigerators, tax;
  - books kept to the cent;
  - weekly inflation;
  - wholesale prices that react to supply and demand.
- **Demand:**
  - The chance of a purchase follows a logistic curve of your price against the market price.
  - Price sensitivity and budget depend on the shopper type.
  - Seasons and weather matter: drinks and ice cream sell in a heatwave, umbrellas and soup in the rain, tea and coffee in the snow; bad weather keeps shoppers home.
  - Paydays and neighbourhood events shift demand.
- **Neighbourhood:**
  - 380 residents live in 150 households, with 7 kinds of shopper.
  - Loyalty and word of mouth carry over.
  - Customers leave written reviews.
  - The neighbourhood can grow or shrink.
- **Stock:**
  - Every unit is tracked on its own, with its own expiry date.
  - Shelves are picked oldest-first (FIFO).
  - Expired items are thrown away and hurt your reputation.
- **Customers:**
  - 30+ shopper character models.
  - They find their way around the store.
  - Each one has their own shopping list, budget and patience.
  - They queue at the till, and abandon their basket when they lose patience.
- **Sound:**
  - 130+ sound files.
  - Crowd ambience follows how busy the store is.
  - An in-store radio.

### Run from source

```bash
git clone https://github.com/furkhangul/Fresh-Aisle.git
cd Fresh-Aisle
godot --path .                 # requires Godot 4.8: https://godotengine.org/download
```

Developer commands:

| Command | What it does |
|---|---|
| `godot --headless --path . -s tests/run_tests.gd` | Simulation unit tests (26 tests) |
| `godot --headless --path . -- --autostart --itest` | End-to-end interaction test (31 checks: cases, shelves, prices, till, cashier, save/load) |
| `godot --headless --path . -- --autostart --bot --days=1` | A bot plays one game day and prints the day report |
| `godot --path . -- --autostart --shots=/absolute/dir` | Visual tour of 16 screenshots |
| `godot --path . --write-movie out.avi --fixed-fps 30 -- --autostart --cine=timelapse` | Trailer shots (`timelapse`, `store`, `checkout`, `stocking`) |
| `godot --headless --path . --export-release "macOS" "build/macos/Fresh Aisle.zip"` | macOS package (a `"Windows"` preset is included too) |

### Project layout

```
assets/      3D models, characters, textures, audio, 2D art
data/        products, config, shopper types, weather, events (JSON)
docs/        game design doc (GDD), technical contracts (TECH), dev log, media
scenes/      main scene
scripts/
  autoload/  clock, economy, inventory, orders, population, reputation, save
  sim/       pure simulation logic, independent of scenes
  game/      3D world: player, shelves, till, customers, day/night
  ui/        HUD, phone, SupplyNet, menus
tests/       unit tests and a 56-day year simulation
tools/       Blender and audio build scripts
```

### Roadmap

- [x] Playable day loop, economy, neighbourhood, seasons
- [x] macOS and Windows builds
- [x] Translation into 11 languages
- [x] Store expansion, staff, spills, shoplifting, 25 achievements
- [ ] Steam achievements and Steam Cloud saves (GodotSteam)
- [ ] Visual review in the other 10 languages and a real Windows test
- [ ] Week-long and year-long balance
- [ ] Steam store page and a signed macOS build

### Development

Fresh Aisle is developed by [furkhangul](https://github.com/furkhangul).

**AI disclosure:** AI-assisted tools were used to produce the game's code, its 2D art (logo, signs, posters, menu art) and some procedural models. The generated images are listed in [`assets/art/MANIFEST.md`](assets/art/MANIFEST.md). The sound effects and music are real recordings, credited below.

### Credits and sources

Only free assets whose licences allow commercial use are included: CC0, CC-BY 4.0, SIL OFL 1.1 and the Sonniss GDC licence.

- **3D characters and animations:** [Quaternius](https://quaternius.com) (CC0)
- **Produce and bakery models:** [Kenney](https://kenney.nl) (CC0)
- **Textures:** [Poly Haven](https://polyhaven.com), [ambientCG](https://ambientcg.com) (CC0)
- **Font:** Poppins by Indian Type Foundry (SIL OFL 1.1)
- **Music:** Kevin MacLeod, [incompetech.com](https://incompetech.com) (CC-BY 4.0)
- **Sound effects and ambience:** [Sonniss #GameAudioGDC](https://sonniss.com/gameaudiogdc) (royalty-free commercial licence), plus Kenney, OpenGameArt and Freesound artists (CC0)

Every file's author, source and licence is listed one by one in:
- [`CREDITS.md`](CREDITS.md)
- [`docs/SOURCES.md`](docs/SOURCES.md)
- [`assets/audio/SOURCES.md`](assets/audio/SOURCES.md)

The design draws on:
- a logistic (sigmoid) demand curve for price response,
- an exponential moving average for customer loyalty,
- FIFO shelf rotation with expiry tracking.

Details are in [`docs/GDD.md`](docs/GDD.md).

### License

© 2026 furkhangul. **All rights reserved.** The source code is available to read, but it may not be copied, modified or redistributed without permission. Third-party assets remain under their own licences. See [`LICENSE`](LICENSE).

---

## 🖼️ Ekran görüntüleri / Screenshots

<table>
  <tr>
    <td><img src="docs/media/screenshots/02_aisle.jpg" alt="Aisle"></td>
    <td><img src="docs/media/screenshots/10_customers_aisle.jpg" alt="Customers in the aisles"></td>
  </tr>
  <tr>
    <td><sub>Reyonlar · <i>The aisles</i></sub></td>
    <td><sub>Öğle saatinde müşteriler · <i>Lunchtime customers</i></sub></td>
  </tr>
  <tr>
    <td><img src="docs/media/screenshots/06_street_day.jpg" alt="Street by day"></td>
    <td><img src="docs/media/screenshots/08_street_night.jpg" alt="Street at night"></td>
  </tr>
  <tr>
    <td><sub>Gündüz sokak · <i>The street by day</i></sub></td>
    <td><sub>Gece neon tabela yanar · <i>The neon sign at night</i></sub></td>
  </tr>
  <tr>
    <td><img src="docs/media/screenshots/03_checkout.jpg" alt="Checkout"></td>
    <td><img src="docs/media/screenshots/04_fridges.jpg" alt="Fridges"></td>
  </tr>
  <tr>
    <td><sub>Kasa · <i>The till</i></sub></td>
    <td><sub>Soğuk dolaplar ve kilitli dondurucu · <i>Fridges and a locked freezer</i></sub></td>
  </tr>
  <tr>
    <td><img src="docs/media/screenshots/13_supply_order.jpg" alt="SupplyNet wholesale ordering"></td>
    <td><img src="docs/media/screenshots/12_phone.jpg" alt="Phone"></td>
  </tr>
  <tr>
    <td><sub>SupplyNet toptan sipariş · <i>SupplyNet wholesale ordering</i></sub></td>
    <td><sub>Telefon: günün kasası, personel · <i>Phone: today's takings, staff</i></sub></td>
  </tr>
  <tr>
    <td><img src="docs/media/screenshots/14_price_editor.jpg" alt="Price editor"></td>
    <td><img src="docs/media/screenshots/15_day_report.jpg" alt="Day report"></td>
  </tr>
  <tr>
    <td><sub>Fiyat etiketi ve kâr marjı · <i>Price label and margin</i></sub></td>
    <td><sub>Gün sonu raporu · <i>End-of-day report</i></sub></td>
  </tr>
  <tr>
    <td><img src="docs/media/screenshots/07_street_dusk.jpg" alt="Dusk"></td>
    <td><img src="docs/media/screenshots/05_backroom.jpg" alt="Back room"></td>
  </tr>
  <tr>
    <td><sub>Akşam üstü · <i>Dusk</i></sub></td>
    <td><sub>Arka depo ve teslimat paleti · <i>Back room and delivery pallet</i></sub></td>
  </tr>
  <tr>
    <td><img src="docs/media/screenshots/11_customers_queue.jpg" alt="Queue"></td>
    <td><img src="docs/media/screenshots/16_main_menu.jpg" alt="Main menu"></td>
  </tr>
  <tr>
    <td><sub>Kasa sırası · <i>The queue</i></sub></td>
    <td><sub>Ana menü · <i>Main menu</i></sub></td>
  </tr>
  <tr>
    <td><img src="docs/media/screenshots/29_new_game.jpg" alt="New store screen"></td>
    <td><img src="docs/media/screenshots/31_stats.jpg" alt="Statistics charts"></td>
  </tr>
  <tr>
    <td><sub>Yeni mağaza: zorluk, sandbox ve kayıt yuvaları · <i>New store: difficulty, sandbox and save slots</i></sub></td>
    <td><sub>Günlük ve haftalık istatistik grafikleri · <i>Daily and weekly statistics charts</i></sub></td>
  </tr>
  <tr>
    <td><img src="docs/media/screenshots/39_hud_tips.jpg" alt="First-time tip and key hint bar"></td>
    <td><img src="docs/media/screenshots/40_trolley.jpg" alt="Shopping trolley"></td>
  </tr>
  <tr>
    <td><sub>İlk kez ipucu kartı ve tuş ipucu çubuğu · <i>First-time tip card and key hint bar</i></sub></td>
    <td><sub>Alışveriş arabasıyla koli taşıma · <i>Moving a case with the trolley</i></sub></td>
  </tr>
  <tr>
    <td><img src="docs/media/screenshots/43_decor_inside.jpg" alt="Inside the store"></td>
    <td><img src="docs/media/screenshots/34_store_rain.jpg" alt="Rain outside"></td>
  </tr>
  <tr>
    <td><sub>Dekore edilmiş mağaza içi, çalışanlarla · <i>A decorated store with staff</i></sub></td>
    <td><sub>Yağmurlu gün · <i>A rainy day</i></sub></td>
  </tr>
</table>

<p align="center"><img src="docs/media/icon.png" width="96" alt="Fresh Aisle icon"></p>
