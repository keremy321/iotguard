# IoTGuard — Konuşma metni: Kerem Yılmaz

Sunum dosyası: `IoTGuard_sunum.pptx` (PDF önizleme: `IoTGuard_sunum.pdf`).
Kerem'in slaytları: **1–5, 12–16, 19–20**. Demo sırasında (slayt 18) anlatıcı Kerem'dir, bilgisayarı Burak kullanır.
Kerem'in toplam konuşma süresi yaklaşık **11,5 dk** + demo anlatımı. Sunumun tamamı ~23 dk + sorular.

Metin, okunacak bir metin değil; doğal konuşma için bir rehber. **Kalın** yazılan sayılar slaytta da var,
hepsi `results/` altındaki dosyalardan alınmıştır. Köşeli parantezli yer tutucular ([DONANIM SONUCU] vb.) donanım
gününden sonra doldurulur; doldurulmadıysa olduğu gibi "henüz ölçülmedi" denir. Hiçbir sayı tahminle söylenmez.

---

## Slayt 1 — Başlık (~0:30)

> Herkese merhaba. Ben Kerem Yılmaz, bu da proje arkadaşım Muhammet Burak Asarcıklı; İstanbul Medeniyet
> Üniversitesi Bilgisayar Mühendisliği öğrencileriyiz. Bu sunum Nesnelerin İnterneti dersi projemiz. Projemizin
> adı IoTGuard: IoT ağlarında saldırı ve anomali tespiti.
>
> Projemiz iki ayrı deneyden oluşuyor. Birincisi, CICIoT2023 veri setinde çevrimdışı bir saldırı tespit çalışması.
> İkincisi, kendi kurduğumuz MQTT test ortamında canlı davranışsal izleme. Sağda gördüğünüz üç ışık, sunumun
> sonunda canlı göreceğiniz alarm göstergesini, yani dashboard'daki sanal alarmı temsil ediyor: yeşil normal, sarı uyarı,
> kırmızı alarm.
>
> Baştan bir şeyin altını çiziyorum: bu iki deneyin sonuçlarını birbirine karıştırmıyoruz. Bu, sunumun ana
> mesajlarından biri.

## Slayt 2 — Sunum akışı (~0:40)

> Dört bölümden geçeceğiz. Önce problemi ve neden iki ayrı deney yaptığımızı anlatacağım. Sonra Burak Deney A'yı,
> yani CICIoT2023 üzerindeki çevrimdışı çalışmayı sunacak. Ardından ben Deney B'yi, yani kendi MQTT test ortamımızı
> ve alarm politikamızı anlatacağım. Son bölümde canlı demo, fiziksel donanım kurulumu ve sınırlılıklar var.

## Slayt 3 — Problem (~1:00)

> IoT cihazları genellikle zayıf parolalarla geliyor ve yazılımları güncellenmiyor. Mirai botnet'i tam da bunu
> kullandı: binlerce kamerayı ve yönlendiriciyi ele geçirip büyük DDoS saldırıları yaptı.
>
> İkinci nokta: bu cihazların çoğunda işlemci ve bellek kısıtlı olduğu için üzerlerinde güvenlik yazılımı
> çalıştıramıyoruz. Bu yüzden izlemeyi ağa ve MQTT broker'ına taşıyoruz.
>
> Üçüncü nokta metodolojik. Literatürde çok yüksek doğruluk değerleri görüyoruz; ama Arp ve arkadaşlarının
> gösterdiği gibi veri sızıntısı ve kısayol öğrenme bu sayıları şişirebiliyor.
>
> Buradan iki araştırma sorusu çıkıyor. Birincisi: hazır bir veri setinde, sızıntıyı kontrol ettiğimizde klasik
> makine öğrenmesi saldırıyı ne kadar iyi ayırt ediyor? Bu Deney A. İkincisi: kendi ortamımızda, yalnızca normal
> trafikle eğitilmiş dedektörler anomalileri canlı yakalayıp fiziksel bir alarmı güvenilir şekilde sürebilir mi?
> Bu da Deney B.

## Slayt 4 — İki ayrı deney (~1:00)

> Bu tabloyu sunumun pusulası olarak düşünebilirsiniz. Deney A hazır bir laboratuvar veri setinde, ağ katmanında
> çalışıyor; paket penceresi istatistikleriyle denetimli ikili sınıflandırma yapıyoruz.
>
> Deney B bizim kurduğumuz ortamda, uygulama katmanında çalışıyor. MQTT mesajlarını broker'ın abonesi olarak
> görüyoruz ve modeller yalnızca normal trafikle eğitiliyor; yani bu bir anomali tespiti.
>
> Veri, katman ve öğrenme düzeni farklı olduğu için Deney A'daki yüksek skorlar Deney B'deki modeli doğrulamaz.
> Deney B'nin içinde de simülasyon ve fiziksel donanım için ayrı modeller eğitiyoruz ve sonuçlarını hiçbir zaman
> birleştirmiyoruz.

## Slayt 5 — MQTT ve tehdit modeli (~1:00)

> MQTT'yi kısaca özetleyeyim: cihazlar bir broker'a konu adlarıyla mesaj yayınlıyor, aboneler de bu konuları
> dinliyor.
>
> Bizim şemamızda bir cihaz yalnızca kendi telemetry ve status konularına yazabilir. control konusu sadece
> deneylerde senaryonun başlangıç ve bitişini kaydetmek için var; modele hiçbir zaman girmiyor ve bunun birim testi
> var. Alarm durumu iki saniyede bir kalp atışıyla yayınlanıyor. Monitörün bağlantısı koparsa broker, Last Will
> mekanizmasıyla "offline" mesajını kendisi yayınlıyor.
>
> Sağda dört tehdit tipimiz var: aşırı mesaj hızı, büyük yük, izinsiz konuya yazma ve düzensiz zamanlama.
>
> Sınırımızı açıkça söylüyorum: paketleri değil, broker'dan gelen mesajları görüyoruz. Bu bir paket seviyesi
> saldırı tespit sistemi değil, ve cihaz kimliği konu adına dayanıyor.
>
> **Geçiş:** Şimdi sözü Burak'a bırakıyorum; ilgili çalışmalarla başlayıp Deney A'yı anlatacak.

---

*(Slayt 6–11: Burak — Deney A)*

---

## Slayt 12 — Mimari (~1:15)

> Teşekkürler Burak. Şimdi Deney B'ye geçiyoruz. Diyagramı soldan sağa gezeceğim.
>
> Mesajlar iki kaynaktan gelebiliyor. Geliştirme ve tekrarlanabilir deneyler için seed'li bir simülatörümüz var;
> üç sanal cihazı taklit ediyor. Fiziksel deney için de bir ESP32 kullanıyoruz. İkisi de aynı konu ve yük
> formatını kullanıyor.
>
> Mosquitto broker yalnızca yalıtılmış test ağında ve parolayla çalışıyor. Monitör her mesajı SQLite veritabanına
> yazıyor. Her cihaz için 5 saniyelik kayan pencerelerde 8 öznitelik hesaplıyor, üç dedektörü çalıştırıyor ve
> sonucu hibrit alarm politikasına veriyor.
>
> Alarm durumu MQTT üzerinden yayınlanıyor. Dashboard'daki sanal alarm bu konuya abone oluyor ve durumu kalp
> atışı, bayatlama ve Last Will kurallarıyla gösteriyor. Fiziksel bir alarm cihazımız yok. Dashboard ayrıca
> veritabanını yalnızca okuyor.
>
> Önemli bir tasarım kararı: senaryo etiketleri yalnızca değerlendirme için kaydediliyor ve hiçbir zaman öznitelik
> olarak kullanılmıyor.

## Slayt 13 — Test ortamı (~1:00)

> Her cihaz için 5 saniyelik pencereler 1 saniye kayıyor ve her pencerede 8 öznitelik hesaplıyoruz: mesaj sayısı,
> yük boyutları, mesajlar arası süreler, konu çeşitliliği ve izinsiz konu oranı.
>
> Bir tasarım dersi paylaşayım. İlk sürümde sıra numarasının basamak sayısı arttıkça mesajın boyutu da büyüyordu
> ve model bunu normal davranış sanıyordu. Bu yüzden artık tüm alanları sabit uzunlukta gönderiyoruz; firmware de
> aynı kuralı uyguluyor.
>
> Dört senaryomuz var: yüksek hız, büyük yük, beklenmeyen konu ve düzensiz aralık. Hepsi sınırlı: saniyede en
> fazla 50 mesaj, en fazla 4 KB ve en fazla 60 saniye. Hepsi yalnızca kendi yalıtılmış broker'ımızda çalışıyor.
>
> Dedektörler 20 dakikalık normal trafikle eğitiliyor. Eşikler ayrı bir 20 dakikalık normal oturumda, %99'luk
> dilime göre kalibre ediliyor. Hiçbir aşamada anomali verisi kullanmıyoruz. Değerlendirmede üç oturumda sekizer
> senaryo, toplam **24 olay** var.

## Slayt 14 — Dedektör karşılaştırması (~1:15)

> Bunlar simülasyon sonuçları; donanım sonuçları ayrı raporlanacak.
>
> En güçlü dedektör en basiti çıktı. z-skor tabanı dört senaryonun hepsinde pencere recall'ünde **1,00** aldı ve
> normal pencerelerde yanlış pozitif oranı **%0,03**'te kaldı. **24 olayın 24'ünü** medyan **0,8–1,05 saniyede**
> yakaladı.
>
> Konu kuralı kesin çalışıyor: yanlış alarmı sıfır. Ama yalnızca beklenmeyen konu senaryosunu görebiliyor.
>
> Isolation Forest ise büyük yük senaryosunu tamamen kaçırdı: **0/6**. Bu bir ayar hatası değil, yöntemin bir
> özelliği. Ağaçlar bölme noktalarını eğitim verisinin aralığından seçiyor. Bu yüzden 20 kat fazla mesaj bile
> skoru **0,715** civarında, eşiğin (0,712) hemen üstünde bırakıyor. Yani yüksek hız senaryosunu yakalaması bir
> eşik tesadüfü: doymuş skor eşiği yalnızca 0,003 aşıyor ve normal trafikte görülen en yüksek skorun (0,754)
> altında kalıyor. z-skor ise sınırsız büyüyebiliyor.
>
> Bir uyarı daha: IF normal trafikte de sık uyarı veriyor. Olay seviyesindeki başarısının bir kısmı tesadüfi
> olabilir; şans düzeyi 0,20–0,26 civarında. Bu da bizi hibrit politikaya götürdü.

## Slayt 15 — Hibrit alarm politikası (~1:30)

> İlk sürümde her tekil IF uyarısı alarmı doğrudan kırmızıya çeviriyordu. Normal çalışmada alarm zamanın ancak
> **%81,6**'sında yeşildi.
>
> Hibrit politikada tek bir z-skor veya IF uyarısı yalnızca kaydediliyor. Aynı cihazda, aynı dedektörden art arda
> iki pencere uyarı verirse sarı, üç ve fazlası kırmızı yakıyor. "Art arda" bir saniye aralıklı ardışık
> pencereler demek; eksik ya da ısınma penceresi sayacı sıfırlıyor. Konu kuralı hemen sarı yakıyor ama tek başına asla kırmızı yakmıyor. Kırmızı 10 saniye, sarı 5 saniye
> kilitli kalıyor.
>
> Önemli: politikayı yeni değerlendirme oturumlarını kaydetmeden önce dondurduk ve dosyanın SHA-256 özetini
> kaydettik. Eski oturumları yeniden kullanmadık.
>
> Sonuçlar: yanlış alarm bölümleri cihaz-saat başına **18,7**'den **6,2**'ye indi, yani üçte bire düştü. Kırmızıya
> ulaşan olaylar 18/24'ten **24/24**'e çıktı. Bunun bedeli gecikme: medyan **0,8 saniye** yerine **2,8 saniye**,
> çünkü iki pencere daha kanıt bekliyoruz.
>
> Dürüstçe söylüyorum: %95 yeşil süre hedefimize ulaşamadık. Çevrimdışı hesapta **%93,2**, canlı monitörün
> yayınladığı durumda **%92,8**. Pencereler örtüştüğü için tek bir tuhaf mesaj beş pencerede birden görünebiliyor;
> bu yüzden "art arda" kuralı beklediğimizden zayıf bir filtre.

## Slayt 16 — Zaman çizelgesi (~0:45)

> Bu şekil bir değerlendirme oturumunun tamamını gösteriyor. Üstteki şerit hibrit alarmın durumu. Alttaki üç panel
> her sanal cihazın Isolation Forest skoru; kesikli çizgi kalibre edilmiş eşik, gri alanlar ise enjekte ettiğimiz
> senaryolar.
>
> Gördüğünüz gibi IF skoru normal dönemlerde de sık sık eşiği aşıyor. Tek bir IF uyarısının kırmızı yakmaması bu
> yüzden önemli. Senaryolar kırmızıya ulaşıyor; ama örneğin 40. saniye civarında senaryo dışı kısa bir kırmızı da
> var. %95 hedefini tutturamamamızın nedeni bu tür bölümler.
>
> **Geçiş:** Şimdi Burak dashboard'u gösterecek ve canlı demoya geçeceğiz.

---

*(Slayt 17: Burak — dashboard)*

---

## Slayt 18 — Canlı demo: Kerem anlatır, Burak kullanır (~3:00)

Burak ekranı kullanırken Kerem şunları anlatır:

1. **Başlangıç:** "Şu anda broker, monitör, simülatör ve dashboard bu bilgisayarda, yalnızca 127.0.0.1 üzerinde
   çalışıyor. Ekranın üstünde SİMÜLASYON rozetini görüyorsunuz; bu sonuçlar donanım sonuçlarıyla karışmıyor."
2. **Normal:** "Alarm yeşil; kalp atışı iki saniyede bir geliyor. Üç cihaz da normal."
3. **Senaryo:** "Şimdi sim02 cihazında yüksek hız senaryosu başlatıyoruz: 20 saniye boyunca saniyede 20 mesaj.
   Bu bilgi modele verilmiyor; yalnızca değerlendirme için kaydediliyor."
4. **Alarm:** "Aynı dedektörün art arda ikinci uyarı penceresinde sarı, üçüncüsünde kırmızı. Olay zaman çizelgesinde z-skor ve Isolation Forest
   olaylarını görüyorsunuz."
5. **Geri dönüş:** "Senaryo bitti; son kırmızı tetiklemeden 10 saniye sonra, yani kırmızı kilit dolunca alarm
   yeşile dönüyor. Olay Geçmişi'nde olayın süresi ve
   kapandığı görünüyor."
6. **Hata durumu:** "Şimdi sistemi durduruyoruz. Alarm STALE / OFFLINE durumuna geçiyor. Yani monitör çökse bile
   alarm yanlışlıkla yeşil göstermiyor."

**Aksarsa:** "Canlı demo yerine kaydettiğimiz videoyu gösteriyoruz" → video slayttaki yer tutucuya donanım
gününden sonra eklenecek. Video yoksa Olay Geçmişi'ndeki önceki oturum gösterilir.

## Slayt 19 — Fiziksel kurulum (~0:45)

> Fiziksel deney için elimizde tek bir ESP32 var, bu yüzden deney tek cihazlı. ESP32 node02 rolünde çalışıyor:
> DHT sensöründen saniyede bir sıcaklık ve nem gönderiyor, düğmeye basınca da tek bir sınırlı senaryo
> çalıştırıyor.
>
> Alarm göstergesi fiziksel değil: dashboard'daki sanal alarm, fiziksel bir alarm düğümüyle aynı abone kurallarını
> uyguluyor ve bu kuralların birim testleri var. Yani donanımda cihaz, broker ve tespit yolunu gerçekten gösteriyoruz;
> alarm yolunu ise yazılım olarak.
>
> Durum: node02 firmware'i derleniyor. [Donanım günü yapıldıysa: "Kartları flaşladık
> ve kurduk; fotoğraflar burada."] [Yapılmadıysa: "Kartlar henüz flaşlanmadı; ölçüm bekliyor."]

## Slayt 20 — Fiziksel deney sonuçları (~0:45)

**Donanım günü yapıldıysa:** değerleri `results/testbed/hw/` dosyalarından olduğu gibi okuyun.

> Donanım modeli simülasyondan tamamen ayrı eğitildi: 20 dakika normal eğitim, ayrı bir 20 dakikalık kalibrasyon
> ve üç oturumda sekizer düğme senaryosu, toplam 24 olay. Olayların [DONANIM SONUCU]/24'ü alarm verdi,
> [DONANIM SONUCU]/24'ü kırmızıya ulaştı; medyan gecikme [DONANIM SONUCU] saniye. Senaryo olmayan sürede yanlış
> alarm bölümü cihaz-saat başına [DONANIM SONUCU]. Tek cihaz olduğu için bu oran daha az kesin. Bu sayıları
> simülasyon sonuçlarıyla birleştirmiyoruz.

**Donanım günü yapılmadıysa:**

> Bu slayt bilerek boş. Yazılım ve firmware hazır, prosedür `hardware_day.md` dosyasında; ama ölçümü henüz
> yapmadık ve sayı uydurmuyoruz.

**Geçiş:** "Burak sınırlılıkları ve sonucu özetleyecek."

---

## Soru-cevap hazırlığı (Deney B ve donanım soruları Kerem'de)

**IF neden bu kadar zayıf? Neden kullandınız?**
Hacimsel anomalilerde doyuyor, çünkü bölme noktaları eğitim aralığından seçiliyor. Ama tek bir özniteliğin uç
değeri olmayan, yeni kombinasyonlardan oluşan anomalilerde işe yarayabilir. Bu yüzden onu tek başına kırmızı
yakan bir dedektör olarak değil, hibrit politikanın bir parçası olarak tutuyoruz.

**%95'e ulaşmak için eşiği değiştirseniz olmaz mıydı?**
Değerlendirme verisini gördükten sonra eşiği ya da politikayı ayarlamak, sonucu değerlendirme verisine uydurmak
olur. Politikayı ve eşikleri yeni oturumları kaydetmeden önce dondurduk. Bir iyileştirme denenirse yeni oturumlarla
yeniden değerlendirilmesi gerekir.

**Senaryo etiketleri modele sızıyor mu?**
Hayır. Etiketler yalnızca control konusunda kaydediliyor. Öznitelik hesabı bu konuyu ve alarm konusunu hariç
tutuyor; bunu bir birim testi kontrol ediyor.

**Gerçek bir saldırı mı yaptınız?**
Hayır. Senaryolar sentetik ve sınırlı: saniyede en fazla 50 mesaj, 4 KB ve 60 saniye. Yalnızca kendi yalıtılmış
broker'ımızda çalıştılar; hiçbir üçüncü taraf sisteme trafik gönderilmedi.

**Bir saldırgan başka bir cihazın konusuna yazarsa?**
Abone seviyesinde cihaz kimliği konu adına dayandığı için bunu ayırt edemeyiz. Bu bir sınırlılık. Gelecekte
broker seviyesinde istemci kimliği ve ACL gerekir.

**Canlı skorlar ile çevrimdışı yeniden oynatma aynı mı?**
Evet. Değerlendirme oturumlarında üç dedektörün skor farkı en fazla 0 ve uyarı uyuşmazlığı 0. Canlı alarm
yayınındaki medyan gecikme yaklaşık 15 ms (`evaluation_summary.json`).

**Alarm neden sanal?**
Elimizde fiziksel bir alarm düğümü (ikinci ESP32 ya da LED paneli) yok. Dashboard'daki sanal alarm aynı abone
kurallarını uyguluyor (kalp atışı, 6 saniye sonra bayatlama, Last Will); bağlantı koparsa STALE / OFFLINE gösterip
güvenli tarafta kalıyor. Fiziksel bir alarm cihazının davranışını test etmedik, bunu sınırlılıklarda söylüyoruz.

**Neden tek ESP32?**
Elimizde bir tane var. Bu nedenle donanım deneyi tek cihazlı; yanlış alarm oranı daha az cihaz-saatten hesaplanacak
ve daha az kesin olacak. Bunu slaytta ve sınırlılıklarda açıkça belirtiyoruz.
