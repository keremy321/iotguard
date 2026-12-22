# IoTGuard: Muhammet Burak Asarcıklı'nın konuşma metni

Sunum: `IoTGuard_sunum.pptx` (yedek: `IoTGuard_sunum.pdf`). 10 ana slayt, ardından sorular için 12 yedek slayt.
Hedef süre demo dahil **9 dakika**; 10 dakikalık sürenin son dakikası pay olarak boş bırakıldı.

Burak: slayt **3, 4, 9** ve **8'de bilgisayar**. Kerem: slayt 1, 2, 5, 6, 7 ve 8'in anlatımı.
Burak 1:15'te başlar, 3:15'te sözü Kerem'e bırakır, 8:10'da kapanış için geri alır.

Alıntı satırları söylenecek metindir; ezberlemek yerine kendi cümlelerinle anlat. Aynı metin pptx'in konuşmacı
notlarında da var.

---

*(Kerem: slayt 1 ve 2, 1:15)*

## Slayt 3: Veri (0:55)

> Teşekkürler Kerem. CICIoT2023 veri kümesinde 46,6 milyon satır var; biz rastgele yaklaşık bir milyonunu seçtik.
> Modele geçmeden önce kopyalara baktık. Çünkü aynı satır hem eğitimde hem testte bulunursa, model onu öğrendiği için
> değil, daha önce gördüğü için doğru bilebilir.
>
> Ekrandaki her çizgi yaklaşık on bin satır. Gri olanlar fazladan kopyalar. En sağdakiler ise ölçümleri birebir aynı
> olduğu hâlde farklı etiketlenmiş satırlar. İkisini de çıkardık; elimizde yaklaşık 662 bin satır kaldı. Yani her üç
> satırdan biri elendi.
>
> Kalan veriyi iki biçimde böldük. Birincisinde satırlar rastgele dağıldı. İkincisinde eğitim ve test, farklı kayıt
> dosyalarından ya da aynı kaydın farklı zaman dilimlerinden geldi.

## Slayt 4: Sonuç (1:05)

> Önce neden doğruluk oranını öne çıkarmadığımızı söyleyeyim. Her satıra "saldırı" diyen bir model, hiçbir şey
> öğrenmeden yüzde 96,5 doğruluk alıyor; çünkü verinin çoğu zaten saldırı. Bu yüzden normal trafik ile saldırıya eşit
> ağırlık veren makro F1'i kullandık. Aynı model bu ölçüde 0,49'da kalıyor.
>
> En yüksek değer 0,937 ile Random Forest'ın; XGBoost hemen arkasında. Asıl fark sağ tarafta. Random Forest, yüz
> normal satırın yaklaşık yedisinde boşuna alarm veriyor; XGBoost iki buçuğunda. Öte yandan yüz keşif satırından
> Random Forest 61'ini, XGBoost 46'sını yakalıyor. Hangisini seçeceğiniz, saldırı kaçırmanın mı yoksa yanlış alarmın
> mı daha pahalı olduğuna bağlı. DDoS gibi yoğun saldırıların ise neredeyse tamamını ikisi de yakalıyor.
>
> Bu sonuçlar tek bir laboratuvarın verisi için geçerli. Sözü yeniden Kerem'e bırakıyorum.

*(Kerem: slayt 5, 6, 7 · 2:55)*

## Slayt 8: Canlı gösterim (2:00, Kerem anlatır, Burak bilgisayarda)

**Sunumdan en az 10 dakika önce:** ESP32 USB'de, Mobile hotspot açık (2,4 GHz, güç tasarrufu kapalı), Arduino IDE'nin
seri monitörü kapalı. Proje klasöründe:

```powershell
.\scripts\demo_hw.ps1    # ağ denetimi, parola, broker, izleme programı (donanım modeli), izleme ekranı
```

Tarayıcıda **Live Security Monitor** açık, üstte PHYSICAL HARDWARE yazısı, node02 kartı canlı, alarm yeşil. İkinci bir
PowerShell penceresinde aşağıdaki senaryo komutu yazılı, Enter'a basılmamış olsun.

| Kerem ne diyor | Burak ne yapıyor |
|---|---|
| "Normal durum" | Slayttan tarayıcıya geçer, node02 kartını gösterir |
| "Burak şimdi komut gönderiyor" | `.\scripts\esp32_scenario.ps1` komutunu **bir kez** çalıştırır, tarayıcıya döner |
| "Işık sarıya, sonra kırmızıya dönüyor" | Alarm ışığını, sonra olay zaman çizelgesini gösterir |
| "Normale dönüş" | Işık yeşile dönene kadar bekler |
| "Bu bir gösterimdi" | Sunuma döner, slayt 9'u açar |

Komutu ikinci kez çalıştırma: senaryodan sonraki 30 saniye boyunca ESP32 yeni komut kabul etmez.

**Aksarsa:** `.\scripts\demo.ps1 stop`, ardından `.\scripts\demo.ps1 start`; ekrandan **sim02** için **high_rate**
başlat. Kerem bunun simülasyon olduğunu söyler. O da açılmazsa yedek slayt 18. Sunumdan sonra: `.\scripts\demo.ps1 stop`.

## Slayt 9: Sonuç (0:45)

> Toparlayalım. A deneyinde, kopyaları ve çelişkili satırları çıkardıktan sonra en yüksek makro F1 0,937 oldu. Bu,
> tek bir laboratuvarın verisi; başka ağlarda aynı sonucu vereceğini söyleyemeyiz.
>
> B deneyinde, simülasyonda, 24 senaryonun hepsi kırmızı alarma ulaştı ve yanlış alarm üçte bire indi. Ancak yüzde 95
> yeşil hedefini tutturamadık ve senaryoları kendimiz tasarladık.
>
> ESP32 ile sistemi gerçek bir cihazda gösterdik ama başarımını ölçmedik. Sıradaki işimiz bu ölçümü yapmak, daha uzun
> kayıt almak ve cihaz kimliğini broker'da doğrulamak.

Demo simülasyonla yapıldıysa son paragrafın ilk cümlesini değiştir: "ESP32'yi bugün canlı gösteremedik; donanımda
başarım da ölçmedik."

## Slayt 10: Kapanış (0:05, birlikte)

> Dinlediğiniz için teşekkür ederiz. Sorularınızı alabiliriz.

---

## Olası sorular (A deneyi)

İlgili yedek slaytlar: 13 veriyi bölme · 14 saldırı türleri · 15 sınırlılıklar · 20 karışıklık matrisleri · 22 tüm
sonuçlar · 11 kaynakça.

- **Makalede doğruluk 0,9968. Sizinki neden farklı?** Aynı koşullarda değiliz. Makale 46 öznitelikli sürümü ve rastgele
  bölmeyi kullanıyor; biz 39 öznitelikli sürümü kullandık, kopyaları çıkardık ve makro F1 raporladık. Bu yüzden iki
  sayıyı yan yana koymuyoruz.
- **Kopyaları çıkarmak sonucu ne kadar değiştirdi?** Bilmiyoruz; kopyaları çıkarmadan ayrıca bir deney yapmadık.
  Çıkarma nedenimiz, aynı satırın hem eğitimde hem testte bulunmasını önlemekti.
- **402.665 sayısı neydi?** En az bir eşi olan satırların toplamı. Slayttaki 166.563 ise bunların içinden, birer örneği
  bırakılarak çıkarılan fazladan kopyalar. Çelişkili etiketli 172.448 satır ayrı sayıldı.
- **Kestirme denetimi nedir?** Bu veri kümesinde bir satırın kaç paketten oluştuğu saldırı türüne göre değişiyor; model
  davranış yerine bu sayıyı öğrenebilir. Her özniteliği tek başına denedik. En güçlüsü 0,876'da kaldı, eşiğimiz
  0,95'ti. Paket sayısına bağlı altı özniteliği çıkarınca makro F1 en fazla 0,006 değişti. Birkaç özniteliğin birlikte
  oluşturabileceği kestirmeleri ise dışlayamıyoruz.
- **İkinci bölmede sonuç neden daha yüksek?** Test kümesinde normal trafiğin payı daha büyük: yüzde 3,5 yerine 6,2.
  Makro F1 bundan etkileniyor. Bu yüzden "daha iyi genelleme" demiyoruz.
- **Neden verinin tamamı değil?** Bellek ve süre sınırı. Rastgele seçim yaptığımız için sınıf oranları korunuyor.
- **Random Forest mı, XGBoost mu?** Saldırı kaçırmamak öncelikliyse Random Forest, yanlış alarmı azaltmak öncelikliyse
  XGBoost.
