# IoTGuard — Konuşma metni: Muhammet Burak Asarcıklı (10 dk sürüm)

Sunum dosyası: `IoTGuard_sunum.pptx` (PDF: `IoTGuard_sunum.pdf`). Ana sunum 10 slayt; 11–22 yedek (sorular için).
Burak'ın slaytları: **3, 4, 9** ve **8'deki demoda düğmeye basmak / bilgisayarı kullanmak**. Burak ~3 dk + demo.

Okunacak bir metin değil, doğal konuşma için rehber. Sayıların hepsi `results/` altındaki dosyalardan.

---

*(Slayt 1–2: Kerem — giriş)*

## Slayt 3 — Veri hattı (~1:00)

> Teşekkürler Kerem. CICIoT2023, 105 cihazlı bir laboratuvarda üretilmiş bir IoT saldırı veri seti: 309 dosyada
> **46,6 milyon** satır. Sınıf kotası koymadan, seed'li olarak yaklaşık **1 milyon** satır örnekledik.
>
> En önemli adım kopyalar: **402.665** satır başka satırlarla birebir aynıydı. Bölmeden önce kaldırmazsak aynı satır
> hem eğitimde hem testte olur ve test ezberle kazanılır. Aynı vektöre farklı etiket verilmiş **32.215** grubu da
> sildik. Sonuçta **661.831** benzersiz satır kaldı.
>
> İki bölme kullandık: rastgele ve dosya/zaman bloğu ayrık. Kısayol denetimini ve öznitelik setlerini test
> sonuçlarını görmeden dondurduk.

## Slayt 4 — Sonuçlar (~1:15)

> Modeller doğrulama macro-F1'ine göre seçildi, test kümesinde bir kez değerlendirildi. En iyi Random Forest:
> S1'de **0,914**, S2'de **0,937**; XGBoost çok yakın.
>
> Doğruluğu göstermiyoruz: hiçbir şey öğrenmeyen, her şeye "saldırı" diyen Dummy bile **%96,5** doğruluk alıyor.
>
> Ödünleşim: Random Forest düşük hacimli saldırıları (Recon, Web, BruteForce) daha iyi yakalıyor ama benign trafiğin
> **%7**'sini alarm sayıyor; XGBoost **%2,5**. DDoS, DoS, Mirai ikisinde de neredeyse %100.
>
> Sınır: bu laboratuvar verisi; kayıt seviyesindeki sızıntıyı ve kısayolları tamamen dışlayamıyoruz.
>
> **Geçiş:** "Şimdi Kerem, kendi MQTT test ortamımızı, yani Deney B'yi anlatacak."

*(Slayt 5–7: Kerem — Deney B)*

## Slayt 8 — Canlı demo: Burak yürütür, Kerem anlatır (~2:00)

**Sunumdan önce (en az 10 dk önce):** ESP32 USB'ye takılı, Mobile hotspot açık (2.4 GHz, güç tasarrufu kapalı),
proje klasöründe PowerShell:

```powershell
.\scripts\demo_hw.ps1    # hotspot/firewall kontrolü + şifre + broker + monitör (donanım modeli) + dashboard
```

ESP32 takıldıktan ~15 s sonra hotspot'a ve broker'a kendiliğinden bağlanır. Bitince: `.\scripts\demo.ps1 stop`.

Dashboard tarayıcıda açık, **Live Security Monitor** sayfası, rozet FİZİKSEL DONANIM, node02 kartı canlı, alarm yeşil.

**Adımlar (Kerem anlatırken):**

1. node02 kartını göster (saniyede 1 mesaj; sıcaklık/nem sentetik, Kerem bunu söyler).
2. İkinci PowerShell penceresinde (proje klasöründe) **bir kez** çalıştır:
   `.\scripts\esp32_scenario.ps1` → çıktı: `[scenario] START high_rate for 20 s` (fiziksel düğme yok; seri komut "1").
3. Sarı → kırmızı; olay zaman çizelgesini göster.
4. Yaklaşık 30 s sonra alarm yeşile döner. (30 s soğuma süresinde yeni komut kabul edilmez; ikinci kez çalıştırma.)
   Arduino IDE'nin seri monitörü açıksa port meşgul olur: demodan önce kapat.

**Aksarsa:** `.\scripts\demo.ps1 stop` → `.\scripts\demo.ps1 start` (simülasyon) → dashboard'dan **sim02** için
**high_rate**. Kerem bunun simülasyon olduğunu söyler. O da olmazsa yedek slayt 18 (dashboard ekran görüntüleri).

## Slayt 9 — Sonuç (~1:00)

> Üç cümleyle bitiriyorum. Deney A'da kopya temizliği ve sızıntı farkında bölmeyle en iyi macro-F1 **0,937**.
> Deney B'de simülasyonda hibrit politika **24 senaryonun hepsini** kırmızıya taşıdı ve yanlış alarmları üçte bire
> indirdi; en güçlü dedektör basit z-skordu.
>
> Neyi iddia etmiyoruz: %95 yeşil hedefini **%92,8** ile tutturamadık; Deney A, Deney B'yi doğrulamıyor; donanımda
> yalnızca canlı gösterim yaptık, sayı vermiyoruz.
>
> Gelecekte broker seviyesinde istemci kimliği, daha uzun kayıtlar ve nicel donanım değerlendirmesi istiyoruz.

## Slayt 10 — Teşekkürler (birlikte)

> Dinlediğiniz için teşekkür ederiz. Deney A sorularını ben, Deney B ve donanım sorularını Kerem yanıtlayacak.

---

## Soru-cevap hazırlığı (Deney A soruları Burak'ta)

Yedek slaytlar: 11 kaynakça · 13 bölmeler ve kısayol denetimi · 14 kategori sonuçları · 15 Deney A sınırlılıkları ·
20 karışıklık matrisleri · 22 tüm metrikler.

**Makaledeki 0,9968 doğrulukla neden karşılaştırmıyorsunuz?**
Farklı koşullar: makale rastgele bölme ve doğruluk kullanıyor; biz kopya temizliği yaptık, 39 öznitelikli revize
CSV sürümünü kullandık ve macro-F1 raporluyoruz. Bu veri setinde doğruluk yanıltıcı: Dummy bile %96,5 alıyor.

**Kopyaları kaldırmak sonucu ne kadar değiştirdi?**
Kopyalar kaldırılmadan karşılaştırma koşmadık, bu yüzden bir sayı veremiyoruz. Kaldırmamızın nedeni metodolojik:
aynı satırın hem eğitimde hem testte olması testi geçersiz kılar.

**Kısayol denetimi nedir?** (yedek slayt 13)
CICIoT2023'te pencere boyutu sınıfa bağlı, bu yüzden "Number" gibi sayaçlar etiketi sızdırabilir. Her özniteliği tek
başına sığ bir ağaçla denedik; en güçlüsü 0,876 ile 0,95 eşiğinin altında. Pencere sayaçlarını çıkarınca macro-F1
en fazla 0,006 değişiyor.

**Neden 1 milyon satır, tamamı değil?**
Bellek ve süre sınırları. Seed'li tekdüze örnekleme sınıf dağılımını koruyor.

**S2 neden S1'den yüksek?**
S2'nin test kümesinde benign payı farklı (%6,2'ye karşı %3,5); bu yüzden "daha iyi genelleme" diye yorumlamıyoruz.

**RF mi XGBoost mu?**
Operasyonel önceliğe bağlı: düşük hacimli saldırıları kaçırmamak için RF, daha az yanlış alarm için XGBoost
(S2 FPR: 0,070'e karşı 0,025).
