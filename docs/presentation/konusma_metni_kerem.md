# IoTGuard: Kerem Yılmaz'ın konuşma metni

Sunum: `IoTGuard_sunum.pptx` (yedek: `IoTGuard_sunum.pdf`). 10 ana slayt, ardından sorular için 12 yedek slayt.
Hedef süre demo dahil **9 dakika**; 10 dakikalık sürenin son dakikası pay olarak boş bırakıldı.

Kerem: slayt **1, 2, 5, 6, 7** ve **8'in anlatımı**. Burak: slayt **3, 4, 9** ve 8'de bilgisayar.

Alıntı satırları söylenecek metindir; ezberlemek yerine kendi cümlelerinle anlat. Aynı metin pptx'in konuşmacı
notlarında da var (`build_deck.js` notları bu dosyadan alır).

| Slayt | Kim | Süre | Bitiş |
|---|---|---|---|
| 1 Kapak | Kerem | 0:25 | 0:25 |
| 2 Neden ve nasıl | Kerem | 0:50 | 1:15 |
| 3 A: veri | Burak | 0:55 | 2:10 |
| 4 A: sonuç | Burak | 1:05 | 3:15 |
| 5 B: mesajın yolu | Kerem | 0:50 | 4:05 |
| 6 B: dedektörler | Kerem | 1:00 | 5:05 |
| 7 B: alarm kuralı | Kerem | 1:05 | 6:10 |
| 8 Canlı gösterim | Kerem + Burak | 2:00 | 8:10 |
| 9 Sonuç | Burak | 0:45 | 8:55 |
| 10 Kapanış | Birlikte | 0:05 | 9:00 |

---

## Slayt 1: Kapak (0:25)

> Merhaba, ben Kerem Yılmaz, arkadaşım da Muhammet Burak Asarcıklı. Ekranda üç cihazın mesajlarını görüyorsunuz;
> her çizgi bir mesaj. Üçü de saniyede yaklaşık bir mesaj gönderiyor, sonra ilk cihaz birden sıklaşıyor. Biz bu tür
> değişiklikleri otomatik olarak yakalamaya çalıştık. Projemizin adı IoTGuard.

## Slayt 2: Neden ve nasıl (0:50)

> IoT cihazlarının birçoğu zayıf parolayla geliyor ve düzenli güncelleme almıyor. Mirai, bu cihazları büyük DDoS
> saldırılarında kullandı. Üstelik çoğunda güvenlik yazılımı çalıştıracak kaynak yok. Bu yüzden cihazın kendisini
> değil, trafiğini izliyoruz.
>
> Bu fikri iki ayrı deneyle inceledik. A deneyinde hazır bir laboratuvar veri kümesi kullandık; modeller normal
> trafiği de saldırıyı da etiketli örneklerden öğrendi. B deneyinde kendi MQTT trafiğimizi ürettik; bu kez sistem
> yalnızca normal trafiği gördü ve ondan sapanı aradı. Veri de yöntem de farklı, dolayısıyla bir deneyin sonucu
> ötekini doğrulamaz. A deneyini Burak anlatacak.

*(Burak: slayt 3 ve 4, 2:00)*

## Slayt 5: Mesajın yolu (0:50)

> B deneyinde iki kaynağımız var. Üstteki hat simülatör, yani üç sanal cihaz; birazdan göstereceğim sayıların hepsi
> buradan geliyor. Alttaki hat gerçek ESP32; onu yalnızca canlı gösterimde kullanıyoruz. İkisi aynı yazılımdan
> geçiyor ama kayıtları da modelleri de ayrı.
>
> Mesajlar önce broker'a ulaşıyor. İzleme programı her cihazın son beş saniyesini özetliyor: kaç mesaj geldi, ne
> kadar büyük, hangi aralıklarla, hangi konuya? Üç dedektör bu özeti normal trafikle karşılaştırıyor, alarm kuralı da
> ışığın rengine karar veriyor. Sıcaklık ve nem değerleri iki kaynakta da yapay; dedektörler bunlara zaten bakmıyor.

## Slayt 6: Dedektörler (1:00)

> Dedektörleri simülasyonda dört senaryoyla sınadık. Cihaz ya çok sık mesaj gönderiyor, ya çok büyük mesaj
> gönderiyor, ya izin verilmeyen bir konuya yazıyor ya da düzensiz aralıklarla gönderiyor. Her senaryoyu altı kez
> tekrarladık; tablodaki her nokta bir tekrar.
>
> En basit yöntemimiz olan z-skoru yirmi dört olayın hepsini yakaladı; normal trafikte on bin pencerenin yaklaşık
> üçünde yanlış uyarı verdi. Konu kuralı kendi işini eksiksiz yapıyor, başka bir şey görmüyor.
>
> Asıl ilginç olan Isolation Forest: büyük mesajların hiçbirini yakalayamadı. Çünkü eğitimde gördüğü en uç değerin
> ötesini ayırt edemiyor; ne kadar büyürse büyüsün, skor aynı yerde kalıyor. Yani burada daha karmaşık yöntem daha iyi
> sonuç vermedi.

## Slayt 7: Alarm kuralı (1:05)

> Bir dedektörün uyarması, alarmın çalması gerektiği anlamına gelmiyor. İlk kuralımızda her uyarı ışığı yakıyordu.
> Üstteki şeritte görüyorsunuz: ortada senaryo yokken bile kırmızıya dönüyor.
>
> Yeni kuralda tek uyarıyı yalnızca kaydediyoruz. Aynı cihazda aynı dedektör üst üste iki kez uyarırsa sarı, üç kez
> uyarırsa kırmızı. Bu kuralı, değerlendirme kayıtlarını almadan önce sabitledik.
>
> Yanlış alarm sayısı cihaz başına saatte yaklaşık on dokuzdan altıya indi. Yirmi dört senaryonun hepsi kırmızıya
> ulaştı. Alttaki şeritte hâlâ birkaç yanlış alarm var, ama daha az. Karşılığında kırmızı alarm iki saniye daha geç geliyor. Tutturamadığımız bir hedef de var: senaryo yokken
> ışığın yüzde 95 yeşil kalmasını istiyorduk, çalışan sistemde yüzde 92,8'de kaldık.
>
> Şimdi aynı sistemi gerçek bir cihazla gösterelim.

## Slayt 8: Canlı gösterim (2:00, Kerem anlatır, Burak bilgisayarda)

> **Normal durum.** Bu ESP32 saniyede yaklaşık bir mesaj gönderiyor. Wi-Fi bağlantısı, MQTT ve mesaj zamanlaması
> gerçek. Ama şunu açıkça söyleyelim: sıcaklık ve nem değerleri gerçek ölçüm değil. DHT22 sensörümüzden geçerli
> değer okuyamadık, bu yüzden değerleri ESP32 kendisi üretiyor. Dedektörler bu değerleri kullanmadığı için tespit
> bundan etkilenmiyor. Alarm şu anda yeşil.
>
> **Senaryo.** Burak şimdi USB üzerinden komut gönderiyor. ESP32 yirmi saniye boyunca saniyede yirmi mesaj
> gönderecek. Bunu yalnızca kendi yalıtılmış ağımızda yapıyoruz.
>
> **Alarm.** Işık önce sarıya, sonra kırmızıya dönüyor. Aşağıda, uyarıyı hangi dedektörün verdiğini görebilirsiniz.
>
> **Normale dönüş.** Senaryo bitince uyarılar kesiliyor. Kırmızı, son uyarıdan sonra on saniye daha yanık kalıyor,
> ardından yeşile dönüyor.
>
> Bu bir gösterimdi, ölçüm değildi. Donanımda başarım değerlendirmesi yapmadık; o yüzden donanım için
> başarı oranı vermiyoruz.

**Zamanlama:** normal durum 0:30 · komut ve alarm 0:30 · bekleme ve normale dönüş 0:40 · kapanış cümlesi 0:10 ·
pencere geçişleri 0:10. Alarmın yeşile dönmesi uzarsa kapanış cümlesini o sırada söyle.

**Aksarsa:** en çok 20 saniye bekle. Sonra Burak simülasyona geçer; "Bu artık simülasyon, ESP32 değil" diye açıkça
söyle. O da açılmazsa yedek slayt 18'deki ekran görüntülerini göster.

*(Burak: slayt 9 · slayt 10 birlikte)*

---

## Olası sorular (B deneyi ve donanım)

- **Donanım için neden sayı yok?** ESP32'nin normal trafiğiyle ayrı bir model eğittik, ancak değerlendirme
  oturumlarını (3 oturum, 24 senaryo) yapmadık. Ölçmediğimiz bir şeyi raporlamıyoruz; simülasyon sonuçlarını da
  donanımın sonucu gibi sunmuyoruz.
- **Sıcaklık ve nem neden yapay?** DHT22, kablolamayı yeniledikten sonra da geçerli değer vermedi. Yazılıma, mesajda
  `err: 3` koduyla işaretlenen bir yapay değer modu ekledik. Mesajın biçimi ve uzunluğu (99 bayt) değişmedi.
- **z-skoru daha iyiyse Isolation Forest neden var?** Karşılaştırmak için. Tek tek olağan görünen değerlerin alışılmadık
  birleşimlerini yakalayabiliyor: izinsiz konu senaryosunda pencerelerin yüzde 89'unu buldu. Büyük mesajları neden
  kaçırdığını görmek de başlı başına bir sonuç.
- **Isolation Forest yoğun mesajları nasıl yakaladı?** Kıl payı. Skor doyduğu yerde, 0,715'te kalıyor; eşik 0,712.
  Eşik biraz daha yüksek olsaydı bunları da kaçırırdı. İlk değerlendirmemizde tam olarak bu oldu.
- **Saldırgan başka bir cihazın adını kullanırsa?** Fark edemeyiz. Cihazı konu adından tanıyoruz. Çözüm, kimliği
  broker'da doğrulamak; sıradaki işlerimizden biri bu.
- **Yüzde 95 hedefi neden tutmadı?** Pencereler üst üste biniyor: tek bir alışılmadık mesaj beş pencerede birden
  görünüyor. Bu yüzden "üst üste uyarı" şartı beklediğimiz kadar eleyici değil. Hedefi sonradan değiştirmedik.
- **Yüzde 93,2 ile 92,8 arasındaki fark ne?** 93,2, iki kuralı aynı kayıtlar üzerinde karşılaştırdığımız hesap; 92,8
  ise çalışan izleme programının o sırada gerçekten yayınladığı durum.
