# Fresh Aisle

Birinci şahıs, 3D **süpermarket işletme simülasyonu**, üstüne bir de **zaman boyutu** var (3D + zaman = "4D"). Mahalledeki küçük bir marketi devralıyorsun. Koliler gelir, rafları dizersin, fiyat etiketlerini basarsın, kasada ürün okutup para üstü verirsin, toptancıdan sipariş geçersin. Günler, haftalar ve mevsimler geçer: fiyatlar enflasyonla artar, ürünlerin son kullanma tarihi dolar, hava durumu ve maaş günleri talebi değiştirir. Mahallenin 380 sakini de onlara nasıl davrandığını hatırlar.

> Oyunun dili şimdilik İngilizce (Steam'de uluslararası satış için). Türkçe çeviri sonraki adımlardan biri.

## Hemen oyna (macOS)

1. `build/macos/Fresh Aisle.zip` dosyasını aç. İçinden `Fresh Aisle.app` çıkar.
2. İlk açılışta macOS "geliştiricisi doğrulanamadı" uyarısı verebilir: uygulamaya **sağ tık → Aç → Aç**.
3. Ana menüden **New store** ile başla.

Kaynak koddan çalıştırmak istersen: `godot --path "~/Desktop/Fresh Aisle"`.

### Kontroller

| Tuş | İş |
|---|---|
| WASD / fare | Yürü / bak |
| Shift | Koş (koli taşırken koşulmaz) |
| **E** / sol tık | Koliyi al · rafa ürün koy (basılı tut) · fiyat etiketine bak → fiyatı değiştir · kasaya geç · bilgisayarı kullan |
| Sağ tık | Raftan ürünü koliye geri al |
| G | Koliyi yere bırak |
| **Tab** | Telefon: bugünün kasası, stok ve fiyat listesi, yorumlar, hava durumu, uyku |
| Esc | Menü, kaydet, ayarlar |
| F5 | Hızlı kayıt |

### Bir günün akışı

1. **07:00** Dün gece verdiğin sipariş arka depodaki palete gelir.
2. Kolileri raflara diz. Kuru gıda rafa, süt ürünleri dolaba, dondurulmuşlar dondurucuya gider.
3. Fiyat etiketine bakıp **E**'ye bas. Maliyeti, piyasa fiyatını ve kâr marjını görürsün. Çok pahalıya koyarsan müşteri ürünü rafa geri bırakır ve kötü yorum yazar.
4. **08:00** Kapılar açılır. Müşteriler alışveriş listeleriyle gelir. Aradığını bulamayan ya da kuyrukta fazla bekleyen, sinirlenip çıkar.
5. Kasada bant üzerindeki ürünlere tıklayıp okut. Kartla ödeyende tutarı terminale gir, nakit ödeyene doğru para üstünü ver. Yanlış verirsen fark senin kasandan çıkar.
6. Arka ofisteki bilgisayardan (**SupplyNet**) ertesi sabah için sipariş geç. Hızlı teslimat da var, ama pahalı.
7. **22:00** Kapanış. Telefondan **Lock up and sleep** seç ve gün sonu raporunu oku: ciro, maliyet, kira, elektrik, fire, kaçan satışlar, en çok satanlar, puan değişimi.

Ciro arttıkça **mağaza seviyesi** yükselir ve yeni ürün grupları açılır: manav (3), ekmek (4), dondurulmuş (5), ev ürünleri (6).

### Simülasyonun içinde neler var

- **Zaman:** 1 gerçek saniye = 1 oyun dakikası. Pazartesi–cumartesi 08–22, pazar 10–18 açık. 14 günlük mevsimler, 56 günlük yıl. Mevsim posteri, gece–gündüz ışığı, sokak lambaları, neon tabela ve yağmur/kar zamanla değişir.
- **Ekonomi:** kira, faturalar, soğutucu elektriği, vergi; kuruş hassasiyetinde muhasebe; haftalık enflasyon; toptan fiyatlarda arz–talep tepkisi.
- **Talep:** fiyat/piyasa oranına göre lojistik satın alma olasılığı, müşteri tipine göre fiyat hassasiyeti ve bütçe, mevsim çarpanları, hava durumu (sıcakta soğuk içecek, yağmurda şemsiye), maaş günleri, etkinlikler.
- **Mahalle:** 150 hanede 380 sakin, 7 alışveriş tipi, sadakat, ağızdan ağıza yayılma, yazılı yorumlar, nüfus artışı ya da göç.
- **Stok:** her ürün tek tek son kullanma tarihiyle tutulur; raflar önden alınır (FIFO), tarihi geçen ürün fire olur ve itibarı düşürür.

## Ekip ve iş bölümü

| Ajan | Yaptığı |
|---|---|
| **Claude** (Claude Code) | Tasarım (`docs/GDD.md`), teknik sözleşmeler (`docs/TECH.md`), 3D dünya, oyuncu, kasa, müşteri yapay zekâsı, arayüz, entegrasyon, testler, paketleme |
| **Codex** (gpt-6.3-astra) | Simülasyon çekirdeği (`scripts/autoload`, `scripts/sim`, `data`), 26 birim testi, 56 günlük yıl simülasyonu; 2D sanat (`assets/art`: logo, tabelalar, posterler, menü, Steam taslakları) |
| **Antigravity** (agy, Gemini) | 62 ürün modeli, raflar, dolaplar, kasa ve bina parçaları (Blender betikleriyle), dokular, karakterler, tüm ses ve müzik |

Ajanların geliştirme günlüğü: `docs/LOG.md`.

## Steam'de oynamak

### Şimdi, kendi bilgisayarında
Steam → sol altta **Oyun Ekle → Steam Dışı Bir Oyun Ekle…** → **Gözat** → `Fresh Aisle.app` seç → **Seçili Programları Ekle**. Oyun kütüphanende görünür ve Steam üzerinden açılır (Steam arayüzü ve ekran görüntüsü tuşu dahil).

### Steam'de satışa çıkarmak

1. **Steamworks hesabı:** https://partner.steamgames.com adresinden kayıt ol. Kimlik, vergi (Türkiye'den W-8BEN formu) ve banka bilgisi istenir; onay birkaç gün ile birkaç hafta sürebilir.
2. **Steam Direct ücreti:** oyun başına **100 ABD doları**. Oyun 1.000 dolar brüt satış yapınca geri ödenir. Ödemeden sonra yayına çıkmadan önce zorunlu bir bekleme süresi var.
3. **Mağaza sayfası:**
   - kapsül görselleri: `assets/art/steam/` klasöründeki taslaklar ölçülere uygun, ancak son hâli insan elinden çıkmalı;
   - en az 5 ekran görüntüsü;
   - fragman;
   - açıklama;
   - **yapay zekâ içerik beyanı**: bu oyunda kod, görseller ve bazı sesler yapay zekâyla üretildi; `assets/art/MANIFEST.md` hangi görselin hangi komutla üretildiğini listeliyor.

   Sayfa, yayından en az birkaç hafta önce "Yakında" olarak açık olmalı ki istek listesi toplasın.
4. **Yapı yükleme:** Godot'dan macOS ve Windows dışa aktarımı yapılır (`export_presets.cfg` hazır), sonra SteamPipe ile yüklenir. Başarımlar ve bulut kayıt için **GodotSteam** eklentisi kullanılır.
5. **İnceleme:** Valve önce mağaza sayfasını, sonra yapıyı inceler. Her biri genellikle birkaç iş günü sürer.
6. **macOS sürümü için:** Apple Developer hesabı (yıllık 99 ABD doları) ile imzalama ve notarization önerilir. Steam'de satışın büyük kısmı Windows'ta olduğu için Windows dışa aktarımını da yükle.

> Ücretler ve süreler değişebilir; başvurmadan önce Steamworks belgelerinden güncel hâlini kontrol et.

## Kaynakça

Projede yalnızca ücretsiz ve ticari kullanıma izin veren lisanslar var (CC0, CC-BY 4.0, SIL OFL). Her dosyanın yazarı, kaynağı ve lisansı aşağıdaki listelerde:

- **`docs/SOURCES.md`:** 3D modeller, dokular, karakter iskeleti ve animasyonlar (Quaternius), dokular (ambientCG, Poly Haven), font (Poppins, OFL).
- **`assets/audio/SOURCES.md`:** ses efektleri (Kenney, OpenGameArt) ve müzik (Kevin MacLeod / incompetech.com, CC-BY 4.0; oyunun "Credits" ekranında atıf yapılıyor).
- **`assets/art/MANIFEST.md`:** yapay zekâyla üretilen tüm 2D görseller ve komutları.
- **`CREDITS.md`:** oyunun içindeki Credits ekranında gösterilen atıflar.

Tasarımda yararlanılan modeller:
- Fiyat tepkisi için lojistik (sigmoid) talep eğrisi: GDD §5.
- Müşteri sadakati için üstel ortalama (EMA).
- Stok için FIFO raf dönüşü ve son kullanma takibi.

## Proje yapısı

```
docs/        GDD (tasarım), TECH (sözleşmeler), LOG, ajan görevleri
scripts/     autoload + sim (simülasyon) · game (3D dünya) · ui (arayüz)
data/        ürünler, ayarlar, arketipler, hava, etkinlikler (JSON)
assets/      modeller, dokular, sesler, 2D sanat
tests/       birim testleri + 56 günlük yıl simülasyonu
build/       dışa aktarılmış oyun (git'e girmez)
```

Testler:
- birim testleri: `godot --headless --path . -s tests/run_tests.gd`
- bir oyun gününü oynayan bot: `godot --headless --path . -- --autostart --bot --days=1`
- ekran görüntüsü turu: `godot --path . -- --autostart --shots=/klasör`
