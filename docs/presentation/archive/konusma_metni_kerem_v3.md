# IoTGuard — Konuşma metni: Kerem Yılmaz (10 dk sürüm)

Sunum dosyası: `IoTGuard_sunum.pptx` (PDF: `IoTGuard_sunum.pdf`). Ana sunum 10 slayt; 11–22 yedek (sorular için).
Kerem'in slaytları: **1, 2, 5, 6, 7** ve **8'deki demo anlatımı**. Kerem ~5 dk + demo ~2 dk. Toplam sunum ~10 dk.

Okunacak bir metin değil, doğal konuşma için rehber. Sayıların hepsi `results/` altındaki dosyalardan.
Donanım için **sayı söylemiyoruz**: ESP32 yalnızca canlı gösterim.

---

## Slayt 1 — Başlık (~0:20)

> Merhaba, ben Kerem Yılmaz, bu da Muhammet Burak Asarcıklı. Projemiz IoTGuard: IoT ağlarında saldırı ve
> anomali tespiti. Sağdaki üç ışık birazdan canlı göreceğiniz alarm: yeşil normal, sarı uyarı, kırmızı alarm.

## Slayt 2 — Problem ve iki deney (~1:00)

> IoT cihazları zayıf parolalarla geliyor, yazılımları güncellenmiyor; Mirai botnet'i bunları büyük DDoS
> saldırılarında kullandı. Cihazların üzerinde güvenlik yazılımı çalıştıramadığımız için izlemeyi ağa ve MQTT
> broker'ına taşıyoruz. Bir de metodolojik sorun var: literatürdeki çok yüksek doğruluklar veri sızıntısıyla şişebiliyor.
>
> Bu yüzden iki ayrı deney yaptık. Deney A: hazır bir laboratuvar veri setinde, sızıntıyı kontrol ederek klasik
> makine öğrenmesi. Deney B: kendi MQTT ortamımızda, yalnızca normal trafikle eğitilen dedektörlerle canlı anomali
> tespiti. Veri, katman ve öğrenme farklı; Deney A'nın skorları Deney B'yi doğrulamaz. Deney A'yı Burak anlatacak.

*(Burak: slayt 3–4, ~2:15)*

## Slayt 5 — Mimari (~1:00)

> Soldan sağa: ölçülen sonuçlar için 3 sanal cihazlı bir simülatör, canlı demo için ESP32; ikisi de aynı formatta
> yayın yapıyor. Mosquitto broker yalıtılmış ağda, parolayla çalışıyor. Monitör her cihaz için 5 saniyelik
> pencerelerde 8 öznitelik hesaplıyor (mesaj sayısı, yük boyutu, mesajlar arası süre, konu çeşitliliği), üç dedektörü
> çalıştırıyor ve hibrit alarm politikasını uyguluyor. Alarm dashboard'daki sanal alarmda görünüyor; fiziksel alarm cihazımız yok.
>
> Dört sınırlı senaryomuz var: yüksek hız, büyük yük, izinsiz konu, düzensiz aralık. Hepsi en fazla saniyede 50
> mesaj, 4 KB ve 60 saniye, yalnızca kendi broker'ımızda. Senaryo etiketleri modele hiç girmiyor.

## Slayt 6 — Dedektörler (~1:00)

> Bunlar simülasyon sonuçları. Dedektörler 20 dakikalık normal trafikle eğitildi, eşikler ayrı bir 20 dakikalık
> oturumda kalibre edildi. En güçlüsü en basiti çıktı: z-skor dört senaryonun hepsinde pencere recall **1,00**,
> yanlış pozitif **%0,03**; 24 olayın **24'ünü** yaklaşık 1 saniyede yakaladı. Konu kuralı kesin ama sadece izinsiz
> konuyu görüyor. Isolation Forest büyük yükü tamamen kaçırdı: ağaçlar bölme noktalarını eğitim aralığından seçtiği
> için 20 kat mesaj bile skoru eşiğin hemen üstünde bırakıyor. Bu bir ayar hatası değil, yöntemin özelliği.

## Slayt 7 — Hibrit alarm politikası (~1:15)

> İlk sürümde her tekil uyarı alarmı kırmızıya çeviriyordu; normal çalışmada alarm sadece %82 yeşildi. Hibrit
> politikada tek uyarı sadece kaydediliyor; aynı cihazda aynı dedektörden art arda 2 pencere sarı, 3 ve fazlası
> kırmızı. Politikayı yeni oturumları kaydetmeden önce dondurduk.
>
> Sonuç: yanlış alarmlar cihaz-saat başına **18,7'den 6,2'ye** indi, kırmızıya ulaşan olaylar **24/24**; bedeli 2
> saniyelik ek gecikme. Dürüstçe: %95 yeşil hedefini tutturamadık, **%92,8**'de kaldık. Şimdi bunu canlı gösterelim.

## Slayt 8 — Canlı demo (~2:00, Kerem anlatır, Burak yürütür)

**Hazırlık (sunumdan önce):** ESP32 USB'de, hotspot açık, `.\scripts\demo_hw.ps1` çalışıyor, dashboard açık,
alarm yeşil. (22.12 provası: komuttan ~2 s sonra sarı, ~1 s sonra kırmızı, senaryo bitince ~14 s sonra yeşil —
tek prova, ölçüm değil; slaytta sayı olarak verilmez.)

> 1. Dashboard'da node02 kartı: ESP32 saniyede bir mesajı gerçek Wi-Fi ve MQTT üzerinden gönderiyor, alarm yeşil.
>    Açıkça söyle: DHT22 sensörümüz okuma vermedi; bu yüzden sıcaklık/nem değerlerini ESP32 kendisi sentetik olarak
>    üretiyor (mesajda `err: 3`). Tespit bu değerleri kullanmıyor; sadece mesaj sayısına, boyutuna, zamanlamasına ve
>    konusuna bakıyor.
> 2. Burak ESP32'ye USB seri porttan "1" komutunu gönderiyor (fiziksel düğme yerine; firmware'de aynı senaryo):
>    ESP32 20 saniye boyunca saniyede 20 mesaj gönderiyor (yüksek hız senaryosu).
> 3. Birkaç saniye içinde sarı, sonra kırmızı; olay zaman çizelgesinde z-skor olayı görünüyor.
> 4. Senaryo bitiyor; son kırmızıdan 10 saniye sonra alarm yeşile dönüyor.
>
> Donanımda bu bir canlı gösterim; 24 olaylık nicel değerlendirmeyi donanımda yapmadık, bu yüzden donanım için
> sayı vermiyoruz.

**Aksarsa:** `.\scripts\demo.ps1 stop`, sonra `.\scripts\demo.ps1 start` (simülasyon) → dashboard'dan sim02 için
high_rate. "Bu simülasyon modu" diye açıkça söyle. O da olmazsa yedek slayt 18'deki (dashboard) ekran görüntüleri.

*(Burak: slayt 9 kapanış)*

---

## Olası sorular (Deney B / donanım)

- **Neden donanımda sayı yok?** Donanım için ayrı model eğittik ama değerlendirme oturumlarını (3 × 8 = 24 olay)
  yapmadık. Ölçmediğimiz şeyi raporlamıyoruz; simülasyon sonuçlarını donanıma da taşımıyoruz.
- **Sıcaklık/nem neden sentetik?** DHT22 modülü kablolama kontrolünden sonra da hiç geçerli okuma vermedi. Firmware'e
  açıkça işaretli bir sentetik mod ekledik (yavaş değişen değerler, `err: 3`). Mesaj formatı ve uzunluğu (99 bayt)
  aynı; Wi-Fi, MQTT, zamanlama, senaryolar ve tespit gerçek. Dedektörler sensör değerlerini zaten kullanmıyor.
- **Neden Isolation Forest kullandınız, z-skor daha iyiyse?** IF yeni kombinasyonlarda (izinsiz konu, recall 0,89)
  işe yarıyor; hibrit politika ikisini birlikte kullanıyor. Hacimsel anomalilerde doyması önemli bir bulgu.
- **Bir saldırgan cihaz taklidi yapabilir mi?** Evet; abone seviyesinde cihaz kimliği konu adına dayanıyor.
  Gelecek iş: broker seviyesinde istemci kimliği.
- **%95 hedefi neden tutmadı?** Pencereler örtüştüğü için tek bir tuhaf mesaj 5 pencerede birden görünebiliyor;
  "art arda" kuralı beklenenden zayıf bir filtre. Hedefi sonradan değiştirmedik.
