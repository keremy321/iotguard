# IoTGuard — Sunum taslağı (TR, 14 slayt)

Sunanlar: **Kerem Yılmaz (K)** ve **Muhammet Burak Asarcıklı (B)**. Süre hedefi: ~15 dk + canlı demo.
Tüm sayılar `results/` altındaki dosyalardan alınmıştır. **[DONANIM SONUCU]** ve **[FOTOĞRAF]**
ile işaretli yerler donanım gününde ölçülecek; o güne kadar boş kalır ve sunulmaz.

---

## Slayt 1 — Başlık
**IoTGuard: IoT Ağlarında Saldırı ve Anomali Tespiti**
- İki deney: CICIoT2023 üzerinde çevrimdışı NIDS · kendi MQTT test ortamımızda canlı davranışsal izleme
- Kerem Yılmaz · Muhammet Burak Asarcıklı — IoT dersi projesi, Aralık 2026

> **Konuşmacı notu (K):** Kendimizi tanıtıyoruz. Projenin iki ayrı deneyden oluştuğunu en baştan
> söylüyorum; ikisini birbirine karıştırmamamız sunumun ana mesajlarından biri.

## Slayt 2 — Problem ve motivasyon
- IoT cihazları: zayıf kimlik doğrulama, güncellenmeyen yazılım, büyük sayılar → botnet ve DDoS kaynağı (Mirai) [Kolias2017]
- Cihazların üzerinde güvenlik yazılımı çalıştırmak çoğu zaman mümkün değil → ağ ve broker tarafında izleme
- Soru 1: Hazır bir IoT saldırı veri setinde klasik ML ne kadar iyi ayırt ediyor ve sonuçlar ne kadar güvenilir?
- Soru 2: Kendi MQTT ortamımızda, yalnızca normal trafikle eğitilen dedektörler sınırlı anomalileri canlı yakalayabilir mi?

> **Konuşmacı notu (B):** Mirai örneğiyle başlıyorum: yüz binlerce kamera ve router. Cihaz kısıtlı
> olduğu için izlemeyi ağa veya broker'a taşıyoruz. İki sorumuzu tahtaya yazar gibi okuyorum.

## Slayt 3 — IoT güvenliği ve MQTT
- MQTT 3.1.1 (OASIS standardı) [MQTT311]: yayınla/abone ol, broker merkezli, konu (topic) hiyerarşisi
- Bizim konu şemamız: `iotguard/dev/<cihaz>/telemetry|status` (izinli) · `iotguard/control/...` (yalnızca etiket) · `iotguard/alarm/state`
- Tehdit örnekleri: aşırı mesaj hızı, büyük yükler, izinsiz konulara yazma, düzensiz zamanlama
- Sınır: abone seviyesinde **uygulama katmanı** izleme — paket seviyesinde saldırı tespiti değil

> **Konuşmacı notu (K):** MQTT'yi bir dakikada anlatıyorum. Retained mesaj, QoS 1 ve Last Will
> kavramlarını burada tanıtıyorum, çünkü alarm tasarımında tekrar kullanacağız. Sınırı açıkça
> söylüyorum: paketleri değil, broker'dan gelen mesajları görüyoruz.

## Slayt 4 — İlgili çalışmalar
- CICIoT2023: 105 cihaz, 33 saldırı, 7 kategori; makalede rastgele bölmeyle RF ikili doğruluğu 0.9968 [Neto2023]
- MQTT veri setleri: MQTT-IoT-IDS2020 [Hindy2021], MQTTset [Vaccari2020]
- Isolation Forest [Liu2008]; anomali tespiti taraması [Chandola2009]
- Metodolojik uyarılar: kapalı dünya varsayımı [Sommer2010], veri sızıntısı ve kısayol öğrenme [Arp2022]

> **Konuşmacı notu (B):** Neden yalnızca yüksek doğruluk sayısına güvenmediğimizi Arp ve
> arkadaşlarının listesiyle bağlıyorum: rastgele bölme, kopya satırlar, yanıltıcı metrikler. Bizim
> katkımız yeni bir algoritma değil, dikkatli bir değerlendirme ve çalışan bir uçtan uca sistem.

## Slayt 5 — Genel mimari
- (Şekil: `docs/architecture.md` §1) Cihazlar → Mosquitto → Monitör (pencere öznitelikleri → 3 dedektör → hibrit alarm politikası) → SQLite → Dashboard; alarm durumu → dashboard'daki sanal alarm (MQTT abonesi)
- Simülasyon ve fiziksel donanım aynı yazılımı kullanır, ama ayrı oturum, ayrı model, ayrı sonuç
- Deney A tamamen ayrıdır (çevrimdışı)

> **Konuşmacı notu (K):** Diyagramı soldan sağa geziyorum. Senaryo etiketlerinin (control konusu)
> hiçbir zaman modele girmediğini vurguluyorum; bunun için birim testimiz var.

## Slayt 6 — Deney A: CICIoT2023 metodolojisi
- 309 CSV dosyası, 46,6 M satır → seed'li tekdüze örnekleme 1.000.862 satır (sınıf kotası yok)
- Temizlik + birebir kopya kaldırma + çelişkili etiket gruplarını silme → **661.831 benzersiz satır** (%3,53 benign)
- İki bölme: S1 rastgele katmanlı · S2 **hibrit yakalama-farkında** (dosya ya da blok ayrık); bölmeler arası birebir örtüşme = 0
- Kısayol denetimi yalnızca train/val üzerinde; F0 (39) / F1 (33, pencere sayacı yok) / F2 öznitelik setleri testten önce donduruldu
- Dummy, DT, RF, XGBoost; hiperparametre seçimi doğrulama macro-F1 ile; test bir kez

> **Konuşmacı notu (B):** En önemli nokta: 402.665 satır başka bir satırın birebir kopyası. Bunları
> bölmeden önce kaldırmazsak test kümesi eğitimi ezberlemekle başarılı olur. Yakın kopya oranını
> da raporluyoruz (yuvarlanmış eşleşme ~%39–43); bu tamamen giderilemiyor.

## Slayt 7 — Deney A: sonuçlar
| Bölme | En iyi macro-F1 (RF) | XGB FPR | RF FPR | Dummy macro-F1 |
|---|---|---|---|---|
| S1 rastgele | 0,916 | 0,033 | 0,066 | 0,491 |
| S2 hibrit | 0,937 | 0,023 | 0,069 | 0,484 |
- Hacimsel saldırılar (DDoS, DoS, Mirai) ≈ %100 tespit; Recon %41–66, Web %33–69, BruteForce %24–71 (çok az örnek)
- F0 → F1 (pencere sayacı öznitelikleri çıkarıldı): macro-F1 değişimi ≤ 0,006
- Çıkarım süresi: 1.000 satır için DT 0,03 ms, XGB ~0,7–1,0 ms, RF ~0,9–1,3 ms (CPU)
- (Şekil: `results/offline/final/figures/dark/macro_f1.png`, `per_category_F1_no_window_count.png`)

> **Konuşmacı notu (K):** Doğruluğu göstermiyoruz, çünkü hiçbir şey öğrenmeyen Dummy bile %96,5
> doğruluk alıyor. RF ile XGB arasındaki ödünleşimi anlatıyorum: RF düşük hızlı saldırıları daha iyi
> yakalıyor ama benign trafiğin ~%7'sini alarm sayıyor. S2'nin daha yüksek macro-F1'i daha iyi
> genelleme anlamına gelmiyor; test kümesindeki benign payı farklı.

## Slayt 8 — Veri setinin sınırlılıkları
- Satırlar paket penceresi ortalamaları; yakalama/cihaz kimliği ve zaman damgası yok → yakalama seviyesinde sızıntı tamamen dışlanamaz
- Çelişkili etiketler: 32.215 grup (çoğu DDoS↔DoS aynı taşkın)
- Ablasyon kısayolları azaltır ama ortadan kaldırdığını iddia etmiyoruz
- Makaleyle birebir karşılaştırma yok (farklı öznitelik sürümü, kopya temizliği, metrik)
- **Deney A, Deney B'yi doğrulamaz**: farklı veri, katman ve öğrenme düzeni

> **Konuşmacı notu (B):** Bu slaydı bilerek ayrı tuttuk: sonuçlarımızın neyi göstermediğini
> söylemek, ne gösterdiğini söylemek kadar önemli.

## Slayt 9 — Deney B: MQTT test ortamı
- 1 ESP32 (node02): DHT sıcaklık/nem telemetrisi + düğmeyle sınırlı senaryo · alarm göstergesi: dashboard'daki sanal alarm (fiziksel alarm cihazı yok) · laptopta Mosquitto, yalıtılmış hotspot, kullanıcı/parola
- Sanal alarm = alarm/state abonesi, fiziksel panelle aynı kurallar (kalp atışı, 6 s sonra STALE, Last Will); kurallar birim testli
- Simülatör: 3 sanal cihaz, seed'li, aynı konu ve yük formatı (sabit uzunluklu alanlar)
- 4 sınırlı senaryo (≤50 msg/s, ≤4 KB, ≤60 s, yalnızca kendi broker'ımız): yüksek hız (20 msg/s), büyük yük (1,5–3 KB), beklenmeyen konu, düzensiz aralık
- 5 s pencere / 1 s adım, cihaz başına 8 öznitelik; ham mesajdan yeniden hesaplama canlı pencerelerle birebir aynı
- [FOTOĞRAF: ESP32 + DHT + düğme]

> **Konuşmacı notu (K):** Önemli bir tasarım kararını anlatıyorum: ilk sürümde sıra numarasının
> basamak sayısı arttıkça yük boyutu da büyüyordu ve model bunu "normal" sanıyordu. Bu yüzden
> tüm alanları sabit uzunlukta gönderiyoruz; firmware de aynı kuralı uyguluyor. Elimizde tek ESP32
> olduğunu ve alarm göstergesinin sanal (dashboard) olduğunu açıkça söylüyorum.

## Slayt 10 — Isolation Forest vs. istatistiksel tespit
- Yalnızca normal trafikle eğitim; eşik = ayrı 20 dk normal kalibrasyon oturumunda %99'luk dilim
- Topic kuralı: izinsiz konu → kesin, ama yalnızca o senaryo için
- z-skor tabanı (sim_eval_04–06): pencere recall **1,00** (4 senaryonun hepsinde), FPR **%0,03**; 24/24 olay, medyan gecikme 0,8–1,05 s
- Isolation Forest: pencere recall 0,42, FPR %0,87; büyük yük **0/6** — hacimsel anomalilerde **doyuyor**: bölmeler eğitim aralığında seçildiği için 20× mesaj bile ~0,715 skorunda kalıyor (yüksek hızı yakalaması skorun eşiği yalnızca 0,003 aşmasına bağlı, gerçek bir kazanım değil)
- Topic kuralı: yalnızca beklenmeyen konu senaryosu, ama kesin (precision 1, FPR 0)
- (Şekil: `results/testbed/sim/figures/dark/window_recall.png`, `event_detection_rate.png`)

> **Konuşmacı notu (B):** IF'in neden büyük yükleri kaçırdığını açıklıyorum; bu bir ayar hatası
> değil, yöntemin özelliği. z-skor sınırsız büyüyor, IF büyümüyor. IF ise kombinasyon
> anomalilerinde (yeni konu birleşimleri, düzensiz zamanlama) işe yarıyor.

## Slayt 11 — Hibrit alarm politikası
- Sorun (ilk sürüm): her tekil IF uyarısı kırmızı → normal çalışmada alarm yalnızca %72,7 yeşil
- Hibrit politika (yeni oturumlar kaydedilmeden önce donduruldu, sha256 `2583802a…`):
  - topic kuralı → hemen sarı (tek başına asla kırmızı değil)
  - z-skor / IF: 1 uyarı → yalnızca kayıt · aynı cihaz ve aynı dedektörde art arda 2 pencere → sarı · art arda 3 → kırmızı
  - kilit: kırmızı 10 s, sarı 5 s · kalp atışı 2 s · Last Will → "offline"
- Yeni oturumlarda (sim_eval_04–06, aynı pencereler): senaryosuz yeşil süre **%81,6 → %93,2** (canlı monitörün yayınladığı durum: %92,8) — **%95 hedefine ulaşılamadı**
- Yanlış alarm bölümü / cihaz-saat: **18,7 → 6,2** · kırmızıya ulaşan olay: 18/24 → **24/24** · medyan kırmızıya gecikme: 0,8 s → 2,8 s (2 pencere daha kanıt)
- (Şekil: `results/testbed/sim/figures/dark/policy_comparison.png`)

> **Konuşmacı notu (K):** Politikayı sonuçları görmeden dondurduğumuzu, eski oturumları
> yeniden kullanmadığımızı söylüyorum. %95 hedefine ulaşıp ulaşmadığımızı dürüstçe gösteriyorum.
> Örtüşen pencereler yüzünden tek bir tuhaf mesajın 5 pencerede birden görünebildiğini, bu yüzden
> "art arda" kuralının beklenenden zayıf bir filtre olduğunu açıklıyorum.

## Slayt 12 — Yazılım demosu (canlı)
- `.\scripts\demo.ps1 start` → broker + monitör + simülatör servisi + dashboard (yalnızca 127.0.0.1)
- Dashboard: SİMÜLASYON rozeti, cihaz kartları, IF / z-skor skorları ve eşikler, sanal alarm, olay zaman çizelgesi
- Dashboard'dan bir senaryo başlat (ör. high_rate, sim02) → sarı → kırmızı → kilit sonrası yeşil
- Event History: olayın dedektörü, süresi, "recovered"; CSV dışa aktarma
- Hata senaryosu: `demo.ps1 stop` → alarm "STALE / OFFLINE"

> **Konuşmacı notu (B):** Demoyu ben yürütüyorum, Kerem anlatıyor. Bir şey ters giderse yedek:
> önceden kaydedilmiş oturum Event History'de ve Offline Experiments sayfasında duruyor.

## Slayt 13 — Fiziksel deney
- ESP32 düğmesi → sınırlı senaryo → dashboard'daki sanal alarmda sarı → kırmızı; monitör durursa alarm STALE / OFFLINE gösterir
- Donanım modeli ayrı ve tek cihazlı: 20 dk normal eğitim + ayrı 20 dk kalibrasyon + 3 değerlendirme oturumu × 8 senaryo = 24 olay
- Sonuçlar: **[DONANIM SONUCU: olay tespiti, gecikme, yanlış alarm/cihaz-saat, yeşil süre]**
- [FOTOĞRAF: kırmızı sanal alarm + ESP32]
- Simülasyon ve donanım sonuçları **birleştirilmez**

> **Konuşmacı notu (K):** Donanım günü yapılmadıysa bu slaydı "yazılım hazır, ölçüm bekliyor"
> olarak sunuyoruz: firmware derleniyor, prosedür `docs/hardware_day.md` içinde; sayı uydurmuyoruz.
> Tek cihazla yanlış alarm oranının daha az kesin olduğunu da belirtiyorum.

## Slayt 14 — Sınırlılıklar ve sonuç
- Deney A: veri setine özgü; yakalama seviyesi sızıntı ve kısayollar tamamen dışlanamaz; az örnekli kategoriler gürültülü
- Deney B: senaryolar sentetik ve önceden biliniyor; küçük değerlendirme (24 olay); abone seviyesi, konu tabanlı cihaz kimliği taklit edilebilir; simülasyon jitter'ı Wi-Fi'dan küçük; donanım deneyi tek ESP32 ile
- Sonuç: simülasyonda hibrit politika 24 senaryonun hepsini ~3 s içinde kırmızıya taşıdı ve yanlış alarmları üçte bire indirdi; en güçlü dedektör basit z-skor tabanıydı, Isolation Forest hacimsel anomalilerde doydu; %95 yeşil hedefi %92,8 ile kaçırıldı
- Gelecek iş: broker seviyesinde istemci kimliği, daha uzun normal kayıtlar, gerçek cihaz çeşitliliği

> **Konuşmacı notu (B):** Kapanışı ben yapıyorum. Üç cümle: ne yaptık, ne bulduk, neyi
> iddia etmiyoruz. Sorulara geçiyoruz.

---

### Yedek slaytlar (sorular için)
- Karışıklık matrisleri (`confusion_S2_capture_F1_no_window_count.png`), kısayol denetimi, gecikme grafiği (`detection_latency.png`), zaman çizelgesi (`timeline_sim_eval_04.png`), alarm abonesi durum diyagramı (`docs/architecture.md` §3).
