# IoTGuard — Sunum taslağı (TR, 10 dk, 10 ana slayt + 12 yedek)

Sunanlar: **Kerem Yılmaz (K)** ve **Muhammet Burak Asarcıklı (B)**. Süre: ~10 dk (canlı demo dahil) + sorular.
Tüm sayılar `results/` altındaki dosyalardan. Donanım (tek ESP32) yalnızca **canlı gösterim**: donanım için sayı
verilmez. Ayrıntılı konuşma: `konusma_metni_kerem.md`, `konusma_metni_burak.md`; slayt notları pptx içinde.
Önceki 24 slaytlık sürüm: `archive/IoTGuard_sunum_v2_24slayt.*`.

| # | Slayt | Kim | Süre |
|---|---|---|---|
| 1 | Başlık | K | 0:20 |
| 2 | Problem ve iki deney (Deney A ≠ Deney B) | K | 1:00 |
| 3 | Deney A: veri hattı (46,6 M → 661.831; 402.665 kopya; 2 bölme) | B | 1:00 |
| 4 | Deney A: sonuçlar (macro-F1 0,937; Dummy %96,5 doğruluk; RF/XGB FPR 0,070/0,025) | B | 1:15 |
| 5 | Deney B: mimari (simülatör + ESP32 → Mosquitto → monitör → sanal alarm) | K | 1:00 |
| 6 | Dedektörler (sim.): z-skor 24/24, IF büyük yükte 0/6 | K | 1:00 |
| 7 | Hibrit alarm politikası (sim.): yanlış alarm 18,7 → 6,2; yeşil %92,8 < %95 | K | 1:15 |
| 8 | Canlı demo: ESP32 düğmesi → sarı → kırmızı → yeşil | K anlatır, B yürütür | 2:00 |
| 9 | Sonuç, sınırlılıklar, gelecek iş | B | 1:00 |
| 10 | Teşekkürler / sorular | K + B | — |

**Yedek (11–22):** kaynakça · MQTT konu şeması ve tehdit modeli · bölmeler ve kısayol denetimi · kategori sonuçları ·
Deney A sınırlılıkları · test ortamı (8 öznitelik, 4 senaryo) · zaman çizelgesi (sim_eval_04) · dashboard ekran
görüntüleri · güvenlik önlemleri · karışıklık matrisleri · tespit gecikmesi · tüm Deney A metrikleri.

**Demo yedeği:** ESP32 çalışmazsa `.\scripts\demo.ps1 start` (simülasyon) ile aynı akış; "simülasyon" diye söylenir.
