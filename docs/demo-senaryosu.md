# Demo Senaryosu (5 dakika)

Sunumdaki canlı gösterimin adım adım akışı. Her adımda ne yapılacağı, ekranda ne görüneceği ve neyin kanıtlandığı yazılıdır. Süreler yaklaşıktır; toplam 5 dakikadır. Sayılar gerçek kartla yapılan provadan sonra doldurulacak (_…_ ile işaretli).

## Hazırlık (sunumdan önce)
- [ ] Devre kurulu, [pin-plani.md](pin-plani.md) bölüm 4'teki kontrol listesi işaretli.
- [ ] Kart USB ile takılı, Arduino IDE ve Serial Monitor **kapalı**.
- [ ] Program açık (`.venv\Scripts\python pc\main.py`), port seçili, henüz bağlanmadı.
- [ ] Alarm eşiğinin üst değeri oda sıcaklığının 2–3 °C üstüne ayarlı (ör. oda 24 °C ise 27 °C).
- [ ] Otomatik kuralın fan açma değeri de oda sıcaklığının 2–3 °C üstünde, kapama değeri 1 °C altında.
- [ ] Mesafe sensörünün önü boş; el ya da defter ile mesafe değiştirilebilir.
- [ ] Karşılaştırma grafiği (`olcumler/karsilastirma.png`) yedek olarak açılmaya hazır.

## Akış
| # | Süre | Yap | Ekranda görülen | Kanıtlanan |
|---|---|---|---|---|
| 1 | 0:00–0:30 | **Bağlan**'a bas. | Durum "Bağlandı", Olaylar sekmesinde bağlantı kaydı. Kart yeniden başlar, üç grafik akmaya başlar. | Seri port bağlantısı, Arduino'nun "hazırım" mesajı |
| 2 | 0:30–1:15 | Elini mesafe sensörüne yaklaştırıp uzaklaştır. Işık sensörünün üstünü kapat. | Mesafe ve ışık grafikleri anında değişir. Pencere akıcıdır (Ölçümler sekmesinde ≈30 FPS). | Gerçek zamanlı veri, arayüzün donmaması |
| 3 | 1:15–2:00 | Sıcaklık sensörünü parmaklarla tut. | Sıcaklık üst eşiği geçince sıcaklık kutusunun zemini kırmızımsı olur, uyarı yazısı yanıp söner ve Olaylar'a "ALARM" satırı düşer. **Alarmı onayla**'ya bas: yanıp sönme durur. | Eşik ve alarm yönetimi (1 sn içinde) |
| 4 | 2:00–2:45 | Komutlar bölümünde LED'i **Aç**, kaydırıcıyla parlaklığı değiştir. Fanı **Aç**, sonra kaydırıcıyla yavaşlat ve **Kapat**. | LED ve fan gerçekten değişir. "Eyleyiciler (Arduino'dan)" kutusu Arduino'nun bildirdiği durumu gösterir. Ölçümler'de "Komut onayı" süresi (_… ms_). | Bilgisayardan Arduino'ya komut ve onay |
| 5 | 2:45–3:30 | Mod: **Otomatik**. Sensörü yine parmakla ısıt. | Kural değeri aşılınca fan kendiliğinden açılır, sıcaklık düşünce kapanır. | Kuralı Arduino'nun kendisi uygular |
| 6 | 3:30–4:15 | Çalışırken USB kablosunu çek, 5 sn bekle, geri tak. | Program donmaz. Durum "Bağlantı koptu, yeniden deneniyor", grafik durur. Takınca kendiliğinden yeniden bağlanır ve veri akışı sürer. | Bağlantı kopmasına dayanıklılık |
| 7 | 4:15–5:00 | **Ölçümler** sekmesi → **Ölç**'e bas (≈5 sn). Ardından karşılaştırma grafiğini göster. | Gidiş-dönüş süresi (_… ms_), ekran hızı (_… FPS_), veri yaşı (_… ms ± …_). Grafik: ayrı okuyucu iş parçacığı ile bloke okuma arasındaki fark. | Gecikme ve güncelleme hızı ölçümü; bloke etmeyen tasarımın gerekçesi |

## Bir şey ters giderse
| Sorun | Ne yapılır |
|---|---|
| Port listede yok | **Yenile**'ye bas. Hâlâ yoksa kabloyu çıkarıp tak. |
| "Port başka programda açık" | Arduino IDE ya da Serial Monitor açık kalmış; kapat ve yeniden bağlan. |
| Sıcaklık eşiğe ulaşmıyor | Üst eşiği 1 °C düşür ve **Uygula**'ya bas. |
| Kart hiç çalışmıyor | Yedek demo: sahte Arduino ile aynı akış. `.venv\Scripts\python sahte_arduino\sahte_arduino.py --senaryo esik` ve program `--port socket://127.0.0.1:7777` ile açılır. Fiziksel adımlar (2, 4, 6) anlatılarak geçilir. |

## Prova kaydı
_Gerçek kartla yapılan prova: tarih, süre, aksayan adım. Prova sonrası buraya yazılacak._
