# Demo Senaryosu (5 dakika)

Sunumdaki canlı gösterimin adım adım akışı. Her adımda ne yapılacağı, ekranda ne görüneceği ve neyin kanıtlandığı yazılıdır. Süreler yaklaşıktır; toplam 5 dakikadır. Sayılar gerçek kartla yapılan provadan sonra doldurulacak (_…_ ile işaretli).

## Hazırlık (sunumdan önce)
- [ ] Devre kurulu, [pin-plani.md](pin-plani.md) bölüm 4'teki kontrol listesi işaretli.
- [ ] Pil (3 × AA, sunum günü yeni) takılı, **sonra** kart USB ile takılı. Arduino IDE ve Serial Monitor **kapalı**.
- [ ] Kartta güncel program yüklü (buzzer ve RGB eski programda çalışmaz).
- [ ] Program açık (`.venv\Scripts\python pc\main.py`), port seçili, henüz bağlanmadı.
- [ ] Alarm eşiğinin üst değeri oda sıcaklığının 2–3 °C üstüne ayarlı (ör. oda 24 °C ise 27 °C).
- [ ] Otomatik kuralın fan açma değeri de oda sıcaklığının 2–3 °C üstünde, kapama değeri 1 °C altında.
- [ ] Mesafe alt eşiği 20 cm, mesafe üst eşiği ve ışık eşikleri boş (boş kutu = o yönde alarm yok).
- [ ] **Alarmda buzzer öttür** kutusu işaretli (her açılışta kapalı gelir).
- [ ] Mesafe sensörünün önü boş; el ya da defter ile mesafe değiştirilebilir.
- [ ] Karşılaştırma grafiği (`olcumler/karsilastirma.png`) yedek olarak açılmaya hazır.

## Akış
| # | Süre | Yap | Ekranda görülen | Kanıtlanan |
|---|---|---|---|---|
| 1 | 0:00–0:30 | **Bağlan**'a bas. | Durum "Bağlandı", Olaylar sekmesinde bağlantı kaydı. Kart yeniden başlar, üç grafik akmaya başlar. | Seri port bağlantısı, Arduino'nun "hazırım" mesajı |
| 2 | 0:30–1:15 | Işık sensörünün üstünü kapatıp aç. Elini mesafe sensörüne 20 cm'den yakına getir, sonra çek. | Işık ve mesafe grafikleri anında değişir. El yaklaşınca buzzer öter ve RGB LED yeşilden kırmızıya döner; el çekilince susar. Pencere akıcıdır (Ölçümler sekmesinde ≈30 FPS). | Gerçek zamanlı veri, arayüzün donmaması, sesli ve ışıklı alarm |
| 3 | 1:15–2:00 | Sıcaklık sensörünü parmaklarla tut. | Sıcaklık üst eşiği geçince sıcaklık kutusunun zemini kırmızımsı olur, uyarı yazısı yanıp söner, buzzer öter ve Olaylar'a "ALARM" satırı düşer. **Alarmı onayla**'ya bas: yanıp sönme ve ses durur. | Eşik ve alarm yönetimi (1 sn içinde) |
| 4 | 2:00–2:45 | Komutlar bölümünde LED'i **Aç**, kaydırıcıyı sürükleyerek parlaklığı değiştir. Fanı **Aç**, sonra kaydırıcıyla yavaşlat ve **Kapat**. | LED ve fan kaydırıcı sürüklenirken canlı değişir. "Eyleyiciler (Arduino'dan)" kutusu Arduino'nun bildirdiği durumu gösterir. Ölçümler'de "Komut onayı" süresi (2026-12-18 ölçümü: ortanca 4,9 ms, en çok 9,7 ms). | Bilgisayardan Arduino'ya komut ve onay |
| 5 | 2:45–3:30 | Mod: **Otomatik**. Sensörü yine parmakla ısıt. Fan durunca **Manuel**'e dön. | Alarm yokken RGB LED mavi yanar. Kural değeri aşılınca fan kendiliğinden açılır, sıcaklık düşünce kapanır. | Kuralı Arduino'nun kendisi uygular |
| 6 | 3:30–4:15 | Fan kapalıyken USB kablosunu çek, 5 sn bekle, geri tak. | Program donmaz. Durum "Bağlantı koptu, yeniden deneniyor", grafik durur. Takınca kendiliğinden yeniden bağlanır ve veri akışı sürer. | Bağlantı kopmasına dayanıklılık |
| 7 | 4:15–5:00 | **Ölçümler** sekmesi → **Ölç**'e bas (≈5 sn). Ardından karşılaştırma grafiğini göster. | Gidiş-dönüş süresi (_… ms_), ekran hızı (_… FPS_), veri yaşı (_… ms ± …_). Grafik: ayrı okuyucu iş parçacığı ile bloke okuma arasındaki fark. | Gecikme ve güncelleme hızı ölçümü; bloke etmeyen tasarımın gerekçesi |

**Gerçek kartta denenenler (2026-12-24 itibarıyla):** 1, 3 (sessiz), 4 ve 6. adımlar ayrı ayrı denendi ve çalıştı. **Denenmeyenler:** buzzer ve RGB (2, 3 ve 5), kaydırıcının sürüklerken canlı komut göndermesi (4), fanın otomatik modda kendiliğinden kapanması (5), akışın tamamı.

**Vakit kalırsa:** Ölçümler sekmesinde **LED → LDR ölç** (≈15 sn): komutun LED'i yakıp ışığın sensöre dönmesine kadar geçen gerçek süreyi ölçer. Düzen: [pin-plani.md](pin-plani.md) bölüm 6.

## Bir şey ters giderse
| Sorun | Ne yapılır |
|---|---|
| Fan komuta cevap vermiyor | Pil takılı mı, fan modülünün kabloları gevşek mi bak (gevşek kablo bir kez bu soruna yol açtı). |
| Buzzer ötmüyor | "Alarmda buzzer öttür" işaretli mi bak. Olaylar'da "BUZ komutunu bilmiyor" yazıyorsa kartta eski program var. |
| Port listede yok | **Yenile**'ye bas. Hâlâ yoksa kabloyu çıkarıp tak. |
| "Port başka programda açık" | Arduino IDE ya da Serial Monitor açık kalmış; kapat ve yeniden bağlan. |
| Sıcaklık eşiğe ulaşmıyor | Üst eşiği 1 °C düşür ve **Uygula**'ya bas. |
| Kart hiç çalışmıyor | Yedek demo: sahte Arduino ile aynı akış. `.venv\Scripts\python sahte_arduino\sahte_arduino.py --senaryo esik` ve program `--port socket://127.0.0.1:7777` ile açılır. Fiziksel adımlar (2, 4, 6) anlatılarak geçilir. |

## Prova kaydı
_Gerçek kartla yapılan prova: tarih, süre, aksayan adım. Prova sonrası buraya yazılacak._
