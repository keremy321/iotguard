# IoTGuard — Konuşma metni: Muhammet Burak Asarcıklı

Sunum dosyası: `IoTGuard_sunum.pptx` (PDF önizleme: `IoTGuard_sunum.pdf`).
Burak'ın slaytları: **6–11, 17, 21–23**. Slayt 18'deki canlı demoda bilgisayarı Burak kullanır, Kerem anlatır.
Burak'ın toplam konuşma süresi yaklaşık **9 dk** + demo kullanımı (~3 dk). Sunumun tamamı ~23 dk + sorular.

Metin, okunacak bir metin değil; doğal konuşma için bir rehber. **Kalın** yazılan sayılar slaytta da var,
hepsi `results/` altındaki dosyalardan alınmıştır. Hiçbir sayı tahminle veya yuvarlayarak "güzelleştirilmez".

---

*(Slayt 1–5: Kerem — giriş)*

---

## Slayt 6 — İlgili çalışmalar (~1:00)

> Teşekkürler Kerem. Önce bizi literatürde nereye koyduğumuzu göstereyim.
>
> Veri seti olarak CICIoT2023'ü seçtik. Kanada Siber Güvenlik Enstitüsü bu veri setini 105 cihazlı bir
> laboratuvarda üretti: 33 saldırı, 7 kategori. Makalenin kendi temel çalışması, rastgele bölmeyle Random Forest
> için **0,9968** ikili doğruluk raporluyor. Biz bu sayıyla yarışmıyoruz, yalnızca referans olarak anıyoruz.
>
> MQTT'ye özgü veri setleri de var: MQTT-IoT-IDS2020 ve MQTTset. Yöntem tarafında Isolation Forest, Random Forest
> ve XGBoost kullanıyoruz.
>
> Bizim için en önemli kaynaklar metodolojik uyarılar. Sommer ve Paxson, ağ güvenliğinde makine öğrenmesinin
> "kapalı dünya" varsayımını eleştiriyor. Arp ve arkadaşları güvenlikte en sık yapılan hataları listeliyor:
> rastgele bölme, kopya satırlar ve yanıltıcı metrikler.
>
> Katkımız yeni bir algoritma değil. Bu tuzaklara karşı dikkatli bir değerlendirme ve çalışan, uçtan uca bir
> sistem.

## Slayt 7 — Veri hattı (~1:15)

> CICIoT2023'ün CSV sürümünde 309 dosyada yaklaşık **46,6 milyon** satır var. Hepsini kullanmak yerine tek bir
> tekdüze oranla, sınıf kotası koymadan, seed'li olarak yaklaşık **1 milyon** satır örnekledik. Böylece doğal sınıf
> dağılımı korunuyor.
>
> En önemli adım kopyaları temizlemek. **402.665** satır başka satırlarla birebir aynıydı. Bunları bölmeden önce
> kaldırmazsak aynı satır hem eğitimde hem testte olur ve test kümesi ezberle kazanılır. Bu yüzden her kopya
> grubunu tek satıra indirdik.
>
> Ayrıca aynı öznitelik vektörüne farklı etiket verilmiş **32.215** grup bulduk. Bunların çoğu aynı taşkının
> DDoS ve DoS versiyonu. Doğru etiket belirsiz olduğu için bu grupları tamamen sildik.
>
> Sonuçta **661.831** benzersiz satır kaldı. Bölmeler arasında birebir örtüşme sıfır ve bunu kod içinde
> kontrol ediyoruz. Yakın kopyaları da dürüstçe raporluyoruz: doğrulama ve test satırlarının **%39–43**'ünün
> eğitimde, üç anlamlı basamağa yuvarlandığında aynı olan bir eşi var. Bunu tamamen gideremiyoruz.

## Slayt 8 — Bölme stratejileri ve kısayol denetimi (~1:15)

> İki bölme stratejisi kullandık. S1 klasik rastgele katmanlı bölme: %70 eğitim, %15 doğrulama, %15 test. Sorunu
> şu: aynı kaydın komşu pencereleri hem eğitimde hem testte olabiliyor.
>
> S2 hibrit bir bölme. En az üç dosyası olan sınıflarda dosyaları bütün olarak ayırıyoruz. Az dosyalı 17 sınıfta
> ise her kaydı zaman sırasına göre bloklara bölüyoruz. S2 yeni cihazlara veya yeni ağlara genellemeyi ölçmüyor;
> aynı laboratuvarın yeni kayıtlarına genellemeyi ölçüyor.
>
> Sağda kısayol denetimi var. CICIoT2023'te pencere boyutu sınıfa bağlı: benign ve bazı saldırılar 10 paket,
> DDoS, DoS ve Mirai 100 paket. Bu yüzden "Number" gibi pencere sayaçları etiketi sızdırabilir. Her özniteliği
> tek başına, derinliği 3 olan bir ağaçla deniyoruz. En güçlü tekil öznitelik Number, **0,876** ile 0,95
> eşiğinin altında kaldı. Bu yüzden F2 seti F1 ile aynı çıktı.
>
> Kritik nokta: bütün öznitelik setleri, test sonuçlarını görmeden önce, yalnızca eğitim ve doğrulama verisiyle
> donduruldu.

## Slayt 9 — Sonuçlar (~1:00)

> Modelleri doğrulama kümesindeki macro-F1'e göre seçtik ve test kümesinde yalnızca bir kez değerlendirdik.
> En iyi sonuç Random Forest: S1'de **0,914**, S2'de **0,937**. XGBoost çok yakın.
>
> Neden doğruluğu göstermiyoruz? Saldırı sınıfı çoğunlukta olduğu için hiçbir şey öğrenmeyen, her şeye "saldırı"
> diyen Dummy model bile **%96,5** doğruluk alıyor. Macro-F1'i ise 0,49. Doğruluk burada yanıltıcı.
>
> Pencere sayacı özniteliklerini çıkardığımızda macro-F1 en fazla **0,006** değişiyor. Yani modeller bu bilinen
> kısayola dayanmıyor; ama bu, hiçbir kısayol öğrenmedikleri anlamına gelmiyor.
>
> Son olarak, S2'nin daha yüksek çıkması daha iyi genelleme demek değil. S2'nin test kümesindeki benign payı farklı:
> %6,2'ye karşı %3,5. Bu da macro-F1'i etkiliyor.

## Slayt 10 — Kategori bazında ödünleşim (~1:00)

> Kategori bazında baktığımızda hacimsel saldırılar, yani DDoS, DoS ve Mirai, iki modelde de neredeyse %100
> yakalanıyor. Farklar düşük hacimli saldırılarda çıkıyor: Recon, Web ve BruteForce'ta Random Forest belirgin
> şekilde daha iyi.
>
> Bunun bedeli yanlış alarm. Random Forest benign trafiğin **%7**'sini saldırı sayıyor, XGBoost ise **%2,5**'ini.
> Bir güvenlik operasyon merkezinde bu ödünleşim önemli: hangi model seçileceği operasyonel önceliğe bağlı.
>
> Web ve BruteForce test kümesinde yalnızca 84 ve 41 örnek. Bu oranlar gürültülü, aşırı yorumlamıyoruz. Çıkarım
> süreleri 1.000 satır için yaklaşık 1 milisaniye ama tek çalıştırmadan, gösterge niteliğinde.

## Slayt 11 — Deney A neyi göstermiyor? (~0:45)

> Bu slaydı bilerek ayrı tuttuk, çünkü sonuçlarımızın neyi göstermediğini söylemek, ne gösterdiğini söylemek kadar
> önemli.
>
> Satırlarda kayıt kimliği ve zaman damgası yok; kayıt seviyesindeki sızıntıyı tamamen dışlayamıyoruz. Ablasyon
> yalnızca bilinen, tek öznitelikli kısayolları test ediyor. Veri tek bir laboratuvardan geliyor. Kullandığımız
> 39 öznitelikli revize sürüm ve kopya temizliği yüzünden makaleyle birebir karşılaştırma yapmıyoruz.
>
> Ve tekrar: Deney A, Deney B'yi doğrulamaz.
>
> **Geçiş:** "Şimdi Kerem, kendi MQTT test ortamımızı, yani Deney B'yi anlatacak."

---

*(Slayt 12–16: Kerem — Deney B)*

---

## Slayt 17 — Dashboard (~0:45)

> Burada Streamlit ile yaptığımız güvenlik izleme panelini görüyorsunuz. Bu ekran görüntüleri 11 Aralık'taki bir
> demo oturumundan; değerlendirme verisi değil, sadece arayüzü gösteriyor.
>
> Solda canlı monitör: sim02 cihazında yüksek hız senaryosu çalışıyor. Mesaj hızı saniyede 20'ye çıkmış; z-skor ve
> Isolation Forest eşiği aşmış ve hibrit politika ALARM durumuna geçmiş. Diğer iki cihaz normal.
>
> Sağda olay geçmişi var: hangi dedektörün, hangi cihazda, ne kadar süre alarm verdiğini gösteriyor ve CSV olarak
> dışa aktarılabiliyor. Panel veritabanını salt okunur açıyor ve yalnızca bu bilgisayardan
> erişilebiliyor.
>
> Şimdi canlı demoya geçiyoruz.

## Slayt 18 — Canlı demo: Burak kullanır, Kerem anlatır (~3:00)

**Sunumdan önce (en az 5 dk önce):**

```powershell
.\scripts\demo.ps1 status      # başka demo çalışmıyor olmalı
.\scripts\demo.ps1 start       # broker + monitör + simülatör + dashboard (yalnızca 127.0.0.1)
```

Dashboard tarayıcıda açık ve **Live Security Monitor** sayfasında olmalı; alarm yeşil görünmeli.

**Demo adımları (Kerem anlatırken):**

1. Live Security Monitor'ü göster: SİMÜLASYON rozeti, alarm yeşil, üç cihaz normal.
2. Senaryo kontrolünden **high_rate** senaryosunu **sim02** için başlat.
3. Bekle: önce sarı, birkaç saniye sonra kırmızı. Cihaz kartında sim02'nin ALARM'a geçtiğini ve olay zaman
   çizelgesini göster.
4. Senaryo 20 saniye sürer; son kırmızı tetiklemeden 10 s sonra (kırmızı kilit) alarmın yeşile döndüğünü göster.
5. **Event History** sayfasına geç; yeni olayın dedektörünü ve süresini göster.
6. Hata durumu: terminalde `.\scripts\demo.ps1 stop` → alarmın STALE / OFFLINE olduğunu göster.

**Bir şey ters giderse:** paniğe gerek yok. Kayıtlı demo videosuna geç (video donanım gününden sonra bu slayttaki
yer tutucuya eklenecek). Video yoksa Event History'de önceki oturumu göster.

---

*(Slayt 19–20: Kerem — fiziksel kurulum ve sonuçlar)*

---

## Slayt 21 — Sınırlılıklar ve güvenlik önlemleri (~0:45)

> Deney B'nin sınırlılıklarını da açıkça sayalım. Senaryolar sentetik ve önceden biliniyor. Değerlendirme 24 olayla
> küçük. Abone seviyesinde cihaz kimliği konu adına dayandığı için taklit edilebilir. Simülasyondaki zamanlama
> oynaması gerçek Wi-Fi'dakinden küçük. %95 yeşil süre hedefini kaçırdık, ve donanım deneyi tek bir ESP32 ile.
>
> Güvenlik tarafında: bütün senaryolar sınırlı ve yalnızca kendi yalıtılmış ağımızda çalışıyor; hiçbir üçüncü
> taraf sisteme trafik gönderilmiyor. Broker yalnızca yerel ve test arayüzünde, parolayla çalışıyor. Parolalar
> repoda tutulmuyor. Ve hiçbir sonucu uydurmuyoruz: ölçülmeyen her şey açıkça işaretli.

## Slayt 22 — Sonuç ve gelecek çalışmalar (~1:00)

> Üç cümleyle bitiriyorum.
>
> **Ne yaptık:** iki ayrı deney yaptık ve çalışan, uçtan uca bir sistem kurduk.
>
> **Ne bulduk:** Deney A'da kopya temizliği ve sızıntıya duyarlı bölmeyle en iyi macro-F1 **0,937** oldu; ama
> kısayolları tamamen dışlayamıyoruz. Deney B'de simülasyonda hibrit politika **24 senaryonun hepsini** kırmızıya
> taşıdı ve yanlış alarmları üçte bire indirdi. En güçlü dedektör basit z-skordu.
>
> **Neyi iddia etmiyoruz:** %95 yeşil hedefini **%92,8** ile tutturamadık, Deney A Deney B'yi doğrulamıyor ve
> donanım sonuçları ayrı raporlanıyor.
>
> Gelecekte broker seviyesinde istemci kimliği, daha uzun kayıtlar, gerçek cihaz çeşitliliği ve tamamen
> kayıt-ayrık bir değerlendirme yapmak istiyoruz.

## Slayt 23 — Kaynakça (~0:10)

> Kaynaklarımız burada; her birini yayıncının kaydına karşı kontrol ettik.

## Slayt 24 — Teşekkürler (birlikte)

> Dinlediğiniz için teşekkür ederiz. Sorularınızı alabiliriz. Deney A ile ilgili soruları ben, Deney B ve donanımla
> ilgili soruları Kerem yanıtlayacak.

---

## Soru-cevap hazırlığı (Deney A soruları Burak'ta)

**Makaledeki 0,9968 doğrulukla neden karşılaştırmıyorsunuz?**
Farklı koşullar: makale rastgele bölme ve doğruluk kullanıyor; biz kopya temizliği yaptık, 39 öznitelikli revize
CSV sürümünü kullandık ve macro-F1 raporluyoruz. Ayrıca bu veri setinde doğruluk yanıltıcı: Dummy bile %96,5 alıyor.

**Kopyaları kaldırmak sonucu ne kadar değiştirdi?**
Son veriyle kopyalar kaldırılmadan bir karşılaştırma koşmadık, bu yüzden bir fark sayısı veremiyoruz. Kopyaları
kaldırmamızın nedeni metodolojik: aynı satırın hem eğitimde hem testte olması testi geçersiz kılar.

**Neden yalnızca ikili sınıflandırma?**
Proje kapsamını ikili (benign / saldırı) olarak sınırladık. Çok sınıflı değerlendirme yapmadık; gelecek iş olarak
kalıyor.

**Neden 1 milyon satır, tamamı değil?**
Bellek ve süre sınırları yüzünden. Seed'li tekdüze örnekleme sınıf dağılımını koruyor. Tüm hattı ikinci kez
çalıştırdığımızda metrikler birebir aynı çıktı; zirve bellek kullanımı 2,2 GB.

**Hiperparametreleri nasıl seçtiniz?**
Her model için en fazla 6 konfigürasyonluk küçük, önceden yazılmış bir ızgara. Seçim yalnızca doğrulama
macro-F1'iyle yapıldı; test kümesi her model için bir kez kullanıldı.

**S2 neden S1'den yüksek? Bu, S2 daha kolay demek mi?**
S2'nin test kümesinde benign payı farklı (%6,2'ye karşı %3,5) ve sınıf karışımı değişiyor. Bu yüzden iki
bölmenin skorlarını doğrudan "hangisi daha iyi genelleme" diye karşılaştırmıyoruz.

**RF mi XGBoost mu seçerdiniz?**
Operasyonel önceliğe bağlı. Düşük hacimli saldırıları kaçırmamak önemliyse RF, analist yükünü azaltmak için daha az
yanlış alarm isteniyorsa XGBoost. S2'de RF'in FPR'ı 0,070, XGBoost'unki 0,025.

**Yakın kopya oranı bu kadar yüksekken sonuçlara güvenebilir miyiz?**
Sonuçlar aynı laboratuvar verisi için iyimser olabilir; bunu sınırlılık olarak açıkça yazıyoruz. Başka ağlara
genelleme bu deneyle gösterilmiyor.
