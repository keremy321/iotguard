# IoTGuard: Sunum taslağı (10 ana slayt, 12 yedek slayt)

Sunanlar: **Kerem Yılmaz** ve **Muhammet Burak Asarcıklı**. Hedef süre demo dahil **9 dakika**, 1 dakika pay.
Konuşma metinleri: `konusma_metni_kerem.md`, `konusma_metni_burak.md`. Slaytlardaki konuşmacı notları bu iki dosyadan
üretilir. Önceki sürümler `archive/` klasöründe (`*_v3*`: koyu temalı 22 slaytlık sürüm, `*_v2*`: 24 slaytlık sürüm).

| # | Slaytın söylediği | Kim | Süre |
|---|---|---|---|
| 1 | Kapak: üç cihazın mesajları, biri birden sıklaşıyor | Kerem | 0:25 |
| 2 | Cihazı koruyamıyorsak trafiğini izleriz: iki ayrı deney | Kerem | 0:50 |
| 3 | A: her üç satırdan biri ya fazladan kopyaydı ya da etiketi çelişkiliydi | Burak | 0:55 |
| 4 | A: Random Forest daha çok saldırı yakalıyor, XGBoost daha az yanlış alarm veriyor | Burak | 1:05 |
| 5 | B: iki kaynak aynı yoldan geçiyor ama sonuçları karışmıyor | Kerem | 0:50 |
| 6 | B: en basit yöntem dört senaryoyu da yakaladı | Kerem | 1:00 |
| 7 | B: üst üste uyarı şartı yanlış alarmı üçte bire indirdi; %95 hedefi tutmadı | Kerem | 1:05 |
| 8 | Canlı gösterim: gerçek ESP32, yapay sıcaklık ve nem | Kerem + Burak | 2:00 |
| 9 | Ne bulduk, neyi söyleyemiyoruz? | Burak | 0:45 |
| 10 | Teşekkürler | Birlikte | 0:05 |

**Yedek:** 11 kaynakça · 12 MQTT konuları · 13 veriyi bölme ve kestirme denetimi · 14 saldırı türleri · 15 A deneyinin
sınırları · 16 öznitelikler ve senaryolar · 17 bir oturumun zaman çizelgesi · 18 izleme ekranı · 19 güvenlik ·
20 karışıklık matrisleri · 21 uyarı gecikmesi · 22 tüm test sonuçları.

## Görsel dil

- **Çizgi, sayılan bir şeydir:** bir MQTT mesajı, 10.000 satır ya da yüz satırdan biri. Kapaktaki, 6., 7. ve 17.
  slaytlardaki çizimler `sim_eval_04` kaydından, 10. slayttaki `sim_cal_normal_20m` kaydından gelir. 8. slayttaki çizim
  şematiktir ve üzerinde öyle yazar.
- **Zemin, kanıtın türüdür:** beyaz = çevrimdışı veri (A), açık mavi = simülasyon (B), koyu = gerçek ESP32.
- **Yeşil, sarı ve kırmızı** yalnızca alarm içindir; tek istisna kapaktaki sık mesaj bölümü. Şeritlerde renk
  yükseklikle de verilir.

## Dosyayı yeniden üretmek

1. `extract_deck_data.py` sayıları ve çizim verisini `results/` klasöründen ve kayıtlı oturumdan okur, `deck_data.json`
   dosyasına yazar. Sonuçları değiştirmez.
2. `build_deck.js` slaytları kurar (pptxgenjs gerekir). Yazı tipleri Bahnschrift ve Segoe UI; ikisi de Windows 10/11 ile
   gelir. Başka bir sistemde PDF'i kullanın.
