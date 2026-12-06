# Bölüm 2: İsterlerin (Gereksinimlerin) Fizibilitesi
Proje: Gerçek Zamanlı Sensör İzleme ve Kontrol Paneli · Görev metni: proje-tanimi.md · Teknik zemin: fizibilite/1-proje-fizibilitesi.md
Fazlar: 2.1 İsterlerin çıkarılması · 2.2 Her isterin fizibilitesi ve kabul ölçütü · 2.3 Önceliklendirme, en az teslim kapsamı, doğrulama planı
**Hızlı okuma:** belgenin sonundaki "Bölüm 2 Özeti".

Bu belgedeki ister kimlikleri (ör. `ARD-02`) Bölüm 3'teki iş kırılımında, kod incelemelerinde ve raporda aynı adla kullanılır. Ekip üyeleri yapay zeka araçlarına (Claude, ChatGPT) iş verirken ilgili ister kimliğini ve metnini de vermelidir.

---

# Faz 2.1: İsterlerin Çıkarılması
Durum: tamamlandı (2026-12-06).

## 2.1.1 Kaynaklar ve varsayımlar
**Kaynaklar:** (G) görev metni · (İ) görevdeki "ileri düzey beklenti" · (T) türetilmiş: görevi karşılamak için gerekli ama metinde açıkça yazmayan · (E) ekip kararı ya da artı özellik.

**Varsayımlar** (hoca tarafı netleşince gözden geçirilecek):
- V1. Teslim: çalışan canlı demo + kısa rapor + sunum. Kod teslimi de istenebilir.
- V2. Bilgisayar Windows. Uygulama masaüstü programı (Bölüm 1 alternatif A: Python + PySide6 + pyqtgraph + pySerial).
- V3. Bağlantı USB seri port (kablosuz kapsam dışı).
- V4. "Anlık" ifadesi için sayısal hedef görevde yok; hedefler ekip tarafından konur (Faz 2.2).
- V5. "LED veya fan": en az biri zorunlu; ikisi de yapılacak (fan + LED, Bölüm 1 önerisi).

## 2.1.2 Görev metninden doğrudan isterler
Görev metnindeki her cümle bir ya da daha fazla ister kimliğine bağlandı (izlenebilirlik).

| Görev metni | İsterler |
|---|---|
| "Arduino verileri seri port üzerinden bilgisayara göndermelidir." | ARD-01, ARD-02, ILT-01, ILT-02 |
| "Bilgisayar uygulamasında sensör değerleri anlık gösterilmelidir." | GOS-01, GOS-02 |
| "Kullanıcı eşik değerleri belirleyebilmelidir." | ESK-01, ESK-02 |
| "Bilgisayardan gönderilen komutlar Arduino tarafından uygulanmalıdır." | KMT-01, KMT-02, KMT-03, ARD-04 |
| "Alarm ve hata durumları arayüzde gösterilmelidir." | ESK-03, HAT-01, HAT-02 |
| "Veri alma ve arayüz güncelleme işlemleri birbirini bloke etmeyecek şekilde tasarlanmalı" | MIM-01, MIM-02, ARD-03 |
| "iletişim gecikmesi ... ölçülmelidir" | OLC-01, OLC-02 |
| "arayüz güncelleme hızı ölçülmelidir" | OLC-03 |
| Önerilen donanım: sıcaklık, ışık, mesafe sensörleri; LED veya fan | ARD-01, ARD-04 |

## 2.1.3 İster listesi
Tür: F = fonksiyonel (sistemin ne yaptığı) · FO = fonksiyonel olmayan (nasıl yaptığı: hız, güvenilirlik, tasarım) · D = dokümantasyon/teslim.

### ARD: Arduino (gömülü yazılım ve donanım)
| Kimlik | İster | Tür | Kaynak |
|---|---|---|---|
| ARD-01 | Arduino sıcaklık, ışık ve mesafe değerlerini düzenli aralıklarla ölçmeli. | F | G |
| ARD-02 | Arduino ölçümleri belirlenen protokolle, belirli bir hızda (ör. saniyede 10–20 kez) bilgisayara göndermeli. | F | G |
| ARD-03 | Arduino yazılımı bekleyerek çalışmamalı (`delay` yok, zaman aşımlı ölçüm, komutları parça parça okuma); ölçüm, gönderim ve komut alma birbirini geciktirmemeli. | FO | İ, T |
| ARD-04 | Arduino LED'i (aç/kapa, tercihen parlaklık) ve fanı (aç/kapa, tercihen PWM hız) komutla sürebilmeli. | F | G |
| ARD-05 | Arduino açılışta "hazırım" mesajı göndermeli (port açılınca kart yeniden başlar). | F | T |
| ARD-06 | Bilgisayardan belli süre haber gelmezse Arduino güvenli duruma geçmeli (ör. fan kapanır ya da yerel eşik kuralı devreye girer). | FO | T |
| ARD-07 | Sensör okunamazsa (yankı yok, değer aralık dışı) Arduino bunu hata koduyla bildirmeli. | F | G (hata durumları), T |
| ARD-08 | Gürültülü ölçümler basit bir filtreyle (ör. mesafe için medyan) yumuşatılmalı. | FO | T |
| ARD-09 | Donanım bağlantıları belgelenmiş pin planına uygun ve güvenli olmalı (LED dirençli, fan sürücülü, ortak toprak). | FO | T |

### ILT: İletişim protokolü
| Kimlik | İster | Tür | Kaynak |
|---|---|---|---|
| ILT-01 | İki taraf yazılı bir protokol belgesine göre konuşmalı: mesaj türleri, alanlar, ayraçlar, satır sonu, baud hızı (öneri 115200). | FO | G, T |
| ILT-02 | Veri mesajları sıra numarası ve Arduino zaman damgası taşımalı (kayıp mesaj tespiti ve gecikme ölçümü için). | F | İ, T |
| ILT-03 | Her mesajda bütünlük denetimi (sağlama) olmalı; bozuk ya da yarım mesaj atılmalı ve sayılmalı. | FO | T |
| ILT-04 | Protokolde ping/yanıt mesajı olmalı (gecikme ölçümü ve bağlantı canlılığı için). | F | İ, T |
| ILT-05 | Protokol sürümü "hazırım" mesajında bildirilmeli; uyumsuz sürümde arayüz uyarmalı. | FO | E |

### BAG: Bağlantı yönetimi (bilgisayar)
| Kimlik | İster | Tür | Kaynak |
|---|---|---|---|
| BAG-01 | Kullanıcı seri portu listeden seçebilmeli; bağlan / bağlantıyı kes yapabilmeli. | F | T |
| BAG-02 | Bağlantı durumu (bağlı, bağlanıyor, koptu) arayüzde sürekli görünmeli. | F | T, G (hata durumları) |
| BAG-03 | Kablo çekilince ya da kart yanıt vermeyince uygulama donmamalı; kopmayı algılayıp göstermeli, yeniden bağlanmayı denemeli ya da kullanıcıya sunmalı. | FO | T, İ |
| BAG-04 | Uygulama gerçek kart, sahte Arduino ve benzetim arasında kod değiştirmeden geçebilmeli (port alanı `COM3`, `socket://...`, `rfc2217://...` kabul eder). | FO | T |
| BAG-05 | Port başka programda açıksa (ör. Arduino IDE Serial Monitor) anlaşılır hata mesajı gösterilmeli. | F | T |

### GOS: Gösterim (arayüz)
| Kimlik | İster | Tür | Kaynak |
|---|---|---|---|
| GOS-01 | Üç sensörün son değeri birimiyle sayısal olarak gösterilmeli (°C, ışık değeri ya da lüks, cm). | F | G |
| GOS-02 | Her sensör için zaman ekseninde akan canlı grafik olmalı (ör. son 30–60 saniye). | F | G |
| GOS-03 | Eşik değerleri grafik üzerinde çizgi olarak görünmeli. | F | E |
| GOS-04 | Eyleyicilerin (LED, fan) o anki durumu arayüzde görünmeli (Arduino'dan gelen bilgiyle, yalnız gönderilen komuta göre değil). | F | T |
| GOS-05 | Arayüz uzun süre (30 dk+) çalıştığında yavaşlamamalı (veri belleği sınırlı tutulmalı). | FO | İ, T |

### ESK: Eşik ve alarm
| Kimlik | İster | Tür | Kaynak |
|---|---|---|---|
| ESK-01 | Kullanıcı her sensör için alt ve/veya üst eşik değeri girebilmeli. | F | G |
| ESK-02 | Girilen eşik değerleri doğrulanmalı (sayı mı, aralıkta mı, alt < üst mü). | F | T |
| ESK-03 | Eşik aşılınca arayüzde görünür alarm oluşmalı (renk değişimi, uyarı yazısı, alarm listesi; isteğe bağlı ses). | F | G |
| ESK-04 | Alarm mantığında histerezis ya da kısa süre koşulu olmalı (sınırda sürekli aç-kapa ve yanlış alarm olmasın). | FO | T |
| ESK-05 | Otomatik mod: eşik aşılınca eyleyici kendiliğinden çalışabilmeli (ör. sıcaklık > eşik → fan açılır). Kural bilgisayarda, Arduino'da ya da ikisinde çalışabilir (karar Faz 2.2). | F | E |
| ESK-06 | Kullanıcı alarmı görüldü olarak işaretleyebilmeli (susturma / onaylama). | F | E |
| ESK-07 | Eşik ayarları uygulama kapanınca kaybolmamalı (dosyada ya da Arduino EEPROM'unda saklanmalı). | F | E |

### KMT: Komutlar
| Kimlik | İster | Tür | Kaynak |
|---|---|---|---|
| KMT-01 | Kullanıcı arayüzden LED ve fan komutları gönderebilmeli (aç/kapa, parlaklık/hız). | F | G |
| KMT-02 | Arduino her komutu uyguladıktan sonra onay (ya da hata) göndermeli. | F | G, T |
| KMT-03 | Onay belli sürede gelmezse arayüz "komut uygulanamadı" uyarısı göstermeli. | F | G, T |
| KMT-04 | Manuel ve otomatik mod arasında geçiş yapılabilmeli. | F | E |
| KMT-05 | Gönderim hızı (saniyedeki mesaj sayısı) arayüzden değiştirilebilmeli (ölçüm deneyleri için). | F | İ, E |

### HAT: Hata durumları
| Kimlik | İster | Tür | Kaynak |
|---|---|---|---|
| HAT-01 | Sensör hatası (Arduino'dan gelen hata kodu, aralık dışı değer, uzun süre veri gelmemesi) arayüzde sensör bazında gösterilmeli. | F | G |
| HAT-02 | İletişim hataları (sağlama hatası, kayıp mesaj, onaysız komut, kopma) arayüzde gösterilmeli ve sayılmalı. | F | G |
| HAT-03 | Hatalar zaman damgalı bir olay listesinde tutulmalı. | F | E |

### MIM: Mimari (bloke etmeme)
| Kimlik | İster | Tür | Kaynak |
|---|---|---|---|
| MIM-01 | Seri port okuma arayüzden ayrı bir iş parçacığında (ya da olay tabanlı, bloke etmeyen biçimde) yapılmalı. | FO | İ |
| MIM-02 | Arayüz, veri geliş hızından bağımsız sabit bir hızla güncellenmeli (zamanlayıcıyla toplu çizim). | FO | İ |
| MIM-03 | Arayüz bileşenleri yalnız ana iş parçacığından güncellenmeli; iş parçacıkları arasında veri kuyruk ya da sinyal ile aktarılmalı. | FO | İ, T |
| MIM-04 | Seri yazma işlemi iş parçacığı güvenli olmalı (komutlar ve ping karışmamalı). | FO | T |

### OLC: Ölçüm
| Kimlik | İster | Tür | Kaynak |
|---|---|---|---|
| OLC-01 | Gidiş-dönüş iletişim gecikmesi (RTT) ölçülmeli; en küçük, ortalama, ortanca, %95 ve en büyük değer raporlanmalı. | F | İ |
| OLC-02 | Komut gecikmesi (komut gönderimi → onay) ölçülmeli. | F | İ |
| OLC-03 | Arayüz güncelleme hızı (FPS) ve çizimler arası süre ölçülmeli. | F | İ |
| OLC-04 | Ölçümler arayüzde canlı gösterilmeli ve dosyaya (CSV) kaydedilebilmeli. | F | İ, T |
| OLC-05 | Veri yaşı (sensör ölçümü → ekranda görünme) ölçülmeli. | F | E |
| OLC-06 | Fiziksel uçtan uca gecikme ölçülmeli (komut → LED → LDR → ekran). | F | E |
| OLC-07 | Bloke eden ve etmeyen tasarım aynı koşulda karşılaştırılmalı (FPS, olay döngüsü gecikmesi). | F | E |
| OLC-08 | Ölçümler farklı veri hızlarında (ör. 10, 50, 100 Hz) tekrarlanabilmeli. | F | E |

### KAY: Veri kaydı
| Kimlik | İster | Tür | Kaynak |
|---|---|---|---|
| KAY-01 | Gelen sensör verisi istenirse CSV dosyasına kaydedilebilmeli (rapor grafikleri için). | F | T |

### TST: Test ve geliştirme altyapısı
| Kimlik | İster | Tür | Kaynak |
|---|---|---|---|
| TST-01 | Protokolü konuşan bir sahte Arduino programı olmalı (normal veri, eşik aşımı, sensör hatası, bozuk mesaj, kopma senaryoları). | FO | T |
| TST-02 | Protokol ayrıştırıcının otomatik testleri olmalı. | FO | T |
| TST-03 | Uzun süreli çalışma testi (30 dk+) yapılmalı: bellek, kopma, yavaşlama. | FO | T |

### DOK: Dokümantasyon ve teslim
| Kimlik | İster | Tür | Kaynak |
|---|---|---|---|
| DOK-01 | Protokol belgesi (sözleşme): iki taraf ve tüm ekip üyelerinin yapay zeka araçları için tek kaynak. | D | T |
| DOK-02 | Devre şeması ya da pin planı ve bağlantı fotoğrafı. | D | T |
| DOK-03 | Kurulum ve çalıştırma kılavuzu (README). | D | T |
| DOK-04 | Rapor: mimari, bloke etmeyen tasarımın açıklaması, ölçüm yöntemi ve sonuçları (grafiklerle). | D | V1 |
| DOK-05 | Sunum ve canlı demo senaryosu (alarm, komut, kopma ve yeniden bağlanma, ölçüm ekranı). | D | V1 |

## 2.1.4 Özet sayılar
| Grup | Adet |
|---|---|
| ARD (Arduino) | 9 |
| ILT (protokol) | 5 |
| BAG (bağlantı) | 5 |
| GOS (gösterim) | 5 |
| ESK (eşik/alarm) | 7 |
| KMT (komut) | 5 |
| HAT (hata) | 3 |
| MIM (mimari) | 4 |
| OLC (ölçüm) | 8 |
| KAY (kayıt) | 1 |
| TST (test) | 3 |
| DOK (dokümantasyon) | 5 |
| **Toplam** | **60** |

Kaynağa göre: doğrudan görev metni ve ileri düzey beklentiden gelenler zorunlu çekirdeği oluşturur; türetilmişler çoğunlukla çekirdeğin çalışması için gereklidir; ekip/artı özellikler (E) Faz 2.3'te önceliklendirilecek.

## 2.1.5 Belirsizlikler (Faz 2.2'de karara bağlanacak)
| # | Belirsizlik | Seçenekler |
|---|---|---|
| B1 | "Anlık" için sayısal hedef | Ör. veri yaşı ≤ 100 ms, FPS ≥ 25, gönderim 20 Hz |
| B2 | Eşik/otomatik kuralın yeri (ESK-05) | Bilgisayarda (esnek, kolay) · Arduino'da (bağlantı kopsa da çalışır) · ikisi (Arduino'da güvenlik, bilgisayarda kullanıcı eşikleri) |
| B3 | Okuyucu yapısı (MIM-01) | pySerial `ReaderThread` · elle yazılmış QThread · QSerialPort (olay tabanlı) |
| B4 | Işık birimi | LDR göreli değer (0–1023 ya da %) · BH1750 ile lüks |
| B5 | Eşiklerin saklanma yeri (ESK-07) | Bilgisayarda ayar dosyası · Arduino EEPROM |
| B6 | Alarm sesi | Yalnız arayüz · arayüz + Arduino buzzer |

Sonraki faz: 2.2 Her isterin fizibilitesi (nasıl karşılanır, zorluk, risk, bağımlılık, kabul ölçütü) ve belirsizliklerin kararı.

---

# Faz 2.2: Her İsterin Fizibilitesi ve Kabul Ölçütü
Durum: tamamlandı (2026-12-06).

Okuma: **Zorluk** K = kolay (yapay zekayla birkaç saatten az, az risk) · O = orta (birkaç saat, dikkat ister) · Z = zor (tasarım ve deneme gerektirir). **Kabul ölçütü:** isterin karşılandığını gösteren, gözlenebilir ya da ölçülebilir test. Ekip "bitti" demeden önce bu testi yapar.
Tüm 60 isterin **teknik olarak yapılabilir** olduğu değerlendirildi; yapılamaz bulunan ister yok. Riskli olanlar ⚠ ile işaretlendi.

## 2.2.1 Belirsizliklerin kararı (öneri)
| # | Konu | Öneri | Gerekçe |
|---|---|---|---|
| B1 | "Anlık" için sayısal hedefler | Gönderim varsayılanı **20 Hz** · veri yaşı ortancası **≤ 100 ms** · arayüz **≥ 25 FPS** (10–100 Hz veride, MIM-02) · olay döngüsü gecikmesi **≤ 50 ms** · komut onayı ortancası **≤ 100 ms**, zaman aşımı **500 ms** | İnsan gözü için 100 ms altı "anlık" algılanır; değerler hedeftir, ilk ölçümden sonra gerçekçi değilse gerekçesiyle güncellenir |
| B2 | Eşik ve otomatik kuralın yeri | **Alarm bilgisayarda; otomatik fan/LED kuralı Arduino'da.** Alarm eşikleri yalnız bilgisayarda kalır; otomatik kuralın eşikleri (`THR`) ayrıdır ve Arduino'ya `THR` komutuyla gönderilir (`docs/protokol.md` 5.2) | Alarm gösterimi arayüzün işi; otomatik kural Arduino'da olunca bağlantı kopsa da çalışır (ARD-06 ile uyumlu). Arduino tarafındaki kural basit bir karşılaştırma + histerezis |
| B3 | Okuyucu yapısı | **QThread içinde pySerial okuma döngüsü**, veriyi Qt sinyaliyle ana iş parçacığına iletir | Raporda ve sunumda en kolay anlatılan, "iş parçacığı" olarak en görünür yapı; yapay zekanın en çok örnek gördüğü desen. pySerial `ReaderThread` de olur ama Qt ile ikinci bir iş parçacığı modeli getirir |
| B4 | Işık birimi | **LDR, yüzde (0–100 %)** olarak gösterilir; ham değer (0–1023) ayrıca kaydedilir. BH1750 yalnız artı özellik | Sette LDR var; lüks iddiası kalibrasyon ister |
| B5 | Eşiklerin saklanması | **Bilgisayarda ayar dosyası (JSON)**: alarm eşikleri ve `THR` değerleri birlikte saklanır; bağlanınca **yalnız `THR` değerleri** Arduino'ya gönderilir. EEPROM artı özellik | Basit, tek kaynak; Arduino'nun belleğini zorlamaz |
| B6 | Alarm sesi | **Arayüzde görsel alarm zorunlu; buzzer isteğe bağlı** (sette var, eklemek kolay) | Görev "arayüzde gösterilmeli" diyor |

**Onay (2026-12-06):** Ekip B1–B6 önerilerini kabul etti; bundan sonra bunlar karardır.

**Sade anlatım (teknik bilgi gerekmeden):**
- **B1, hız hedefleri:** Arduino saniyede 20 kez veri yollar. Bir değişiklik ekrana en geç 0,1 saniyede yansır. Ekran saniyede en az 25 kez yenilenir, yani akıcı görünür. Bunlar bizim koyduğumuz hedefler; ölçüp tutup tutmadığını raporda göstereceğiz.
- **B2, alarm ve otomatik fan:** Alarm (kırmızı uyarı) bilgisayar ekranında çıkar. "Sıcaklık yükselince fanı aç" kuralını ise Arduino kendisi uygular; böylece kablo çıksa bile fan doğru çalışır. Kullanıcı iki tür eşik girer: alarm eşikleri bilgisayarda kalır; fan/LED kuralının eşikleri (`THR`) Arduino'ya iletilir. Biri değişince öbürü değişmez.
- **B3, veri okuma:** Bilgisayar programında iki "işçi" var. Biri sadece Arduino'dan gelen veriyi dinler, öbürü sadece ekranı çizer. Biri yavaşlasa da öbürü takılmaz. Görevdeki "birbirini bloke etmemeli" isteğinin karşılığı budur.
- **B4, ışık:** Işık seviyesi %0 (karanlık) ile %100 (çok aydınlık) arasında gösterilir. Setteki ışık sensörü gerçek birim (lüks) vermediği için bu en dürüst gösterim.
- **B5, ayarların saklanması:** Girilen eşikler bilgisayarda küçük bir dosyaya yazılır; program kapatılıp açılınca kaybolmaz.
- **B6, alarm sesi:** Ekrandaki uyarı zorunlu. Setteki buzzer'la sesli alarm vakit kalırsa eklenir.

## 2.2.2 ARD: Arduino
| Kimlik | Nasıl karşılanır | Zorluk | Bağımlılık | Kabul ölçütü |
|---|---|---|---|---|
| ARD-01 | LM35 → `analogRead(A0)` × ölçek; LDR → `analogRead(A1)` → %; HC-SR04 → tetik + yankı süresi, **70 ms'de bir** (sensör ≈60 ms aralık ister; `$D` son değeri tekrarlar). Her sensör kendi `millis` zamanlayıcısıyla | K | ARD-09 | Serial Monitor'de üç değer makul aralıkta (oda sıcaklığı ±2 °C, el ile kapatınca ışık düşer, cetvelle 20 cm ölçüm ±2 cm) |
| ARD-02 | Gönderim zamanlayıcısı (varsayılan 20 Hz) → protokole uygun `$D` satırı | K | ILT-01 | 60 sn kayıtta mesaj sayısı 1200 ±%2; tüm satırlar ayrıştırıcıdan geçer |
| ARD-03 ⚠ | `delay` yok; `pulseIn` zaman aşımı 25 ms, gönderim `next += period` ile (RATE ≥ 50'de ±%5 tutmazsa kesmeyle ölçüm); komut baytları her döngüde tampona alınır | O | — | Kodda `delay(` aranınca sonuç yok; mesafe sensörü sökülüyken bile gönderim hızı düşmez (20 Hz korunur) |
| ARD-04 | LED: `digitalWrite`/`analogWrite`; fan: PWM pini → sürücü modülü | K | ARD-09 | Her komutta LED ve fan beklenen duruma geçer; PWM 0/128/255'te fan hızı gözle değişir |
| ARD-05 | `setup()` sonunda `$H,sürüm` gönderilir | K | ILT-01 | Port her açıldığında uygulama "hazır" mesajını görür ve kaydeder |
| ARD-06 | Son komut/ping zamanı tutulur; 3 sn geçerse güvenli durum (fan kapalı ya da yerel kural) | K | ILT-04 | Kablo çekilmeden uygulama kapatılınca 3 sn içinde fan güvenli duruma geçer |
| ARD-07 | Yankı zaman aşımı → mesafe "yok" + `$E` olay kodu; aralık dışı değerler işaretlenir | K | ILT-01 | HC-SR04 sökülünce 1 sn içinde arayüzde mesafe hatası görünür; geri takılınca düzelir |
| ARD-08 | Mesafeye 3–5 örnekli medyan; sıcaklığa kısa hareketli ortalama | K | ARD-01 | Sabit nesnede mesafe grafiğinde tek örnekli sıçramalar görünmez |
| ARD-09 ⚠ | Pin planı (`docs/baglam-paketi.md` bölüm 3); bağlantı fotoğrafı; ikinci kişi kontrolü | K | Malzeme | Güç vermeden önce kontrol listesi işaretlenir; hiçbir parça ısınmaz |

## 2.2.3 ILT: Protokol
| Kimlik | Nasıl karşılanır | Zorluk | Bağımlılık | Kabul ölçütü |
|---|---|---|---|---|
| ILT-01 | Protokol belgesi (DOK-01): mesaj türleri `$D`, `$A`, `$E`, `$H`, `$C`, `$P` (`docs/protokol.md`; Bölüm 1, 1.2.2'deki ilk taslak geçersiz); 115200 baud, `\n` sonlu | K | — | Belge ekipçe okunur; Arduino ve sahte Arduino çıktısı belgeye uyar |
| ILT-02 | `$D` mesajında sıra no + `millis()` | K | ILT-01 | Kayıtta sıra numaraları ardışık; atlama sayısı sayaçla gösterilir |
| ILT-03 | `*` sonrası XOR sağlaması; iki tarafta aynı fonksiyon | O | ILT-01 | Sahte Arduino'nun bozuk mesaj senaryosunda hepsi reddedilir ve sayılır; doğru mesajların hiçbiri reddedilmez |
| ILT-04 | `$P,sıra` → Arduino hemen `$P,sıra,ms` | K | ILT-01 | 1000 ping'in tamamı yanıtlanır |
| ILT-05 | `$H` mesajında sürüm; uyumsuzsa arayüzde uyarı | K | ARD-05 | Sahte Arduino farklı sürüm gönderince uyarı çıkar |

## 2.2.4 BAG: Bağlantı yönetimi
| Kimlik | Nasıl karşılanır | Zorluk | Bağımlılık | Kabul ölçütü |
|---|---|---|---|---|
| BAG-01 | pySerial'in port listesi + açılır menü; bağlan/kes düğmeleri | K | — | Kart takılıyken COM portu listede çıkar; bağlan/kes 10 kez sorunsuz tekrarlanır |
| BAG-02 | Durum çubuğu: bağlı / bağlanıyor / koptu (renkli) | K | BAG-01 | Her durum geçişi 1 sn içinde görünür |
| BAG-03 ⚠ | Okuma zaman aşımlı; hata ya da 2 sn veri yoksa "koptu"; yeniden bağlanma düğmesi ya da otomatik deneme | O | MIM-01 | Çalışırken USB çekilir: arayüz donmaz, "koptu" görünür; geri takılınca yeniden bağlanılır |
| BAG-04 | Port açma pySerial URL işleviyle (`COM3`, `socket://`, `rfc2217://`) | K | — | Aynı uygulama hem gerçek karta hem sahte Arduino'ya kod değiştirmeden bağlanır |
| BAG-05 | Port açma hatası yakalanıp Türkçe mesaj gösterilir | K | BAG-01 | Serial Monitor açıkken bağlanınca "port başka programda açık" mesajı çıkar, uygulama çökmez |

## 2.2.5 GOS: Gösterim
| Kimlik | Nasıl karşılanır | Zorluk | Bağımlılık | Kabul ölçütü |
|---|---|---|---|---|
| GOS-01 | Üç büyük sayısal gösterge (değer + birim) | K | MIM-02 | Değerler Serial Monitor'deki ham değerlerle tutarlı |
| GOS-02 | pyqtgraph ile üç akan grafik, son 60 sn, halka tampon | O | MIM-02 | 20 Hz veride grafikler akıcı akar; 60 sn'den eski veri ekrandan çıkar |
| GOS-03 | Grafiğe yatay eşik çizgileri | K | ESK-01 | Eşik değiştirilince çizgi hemen yer değiştirir |
| GOS-04 | `$D` mesajının LED ve fan alanlarından (6. ve 7. alan) gerçek durum okunup gösterilir | K | ILT-01 | Fan elle (Arduino tarafında) değişse bile arayüz gerçek durumu gösterir |
| GOS-05 ⚠ | Sabit boyutlu (NumPy) halka tampon; olay listesi sınırlı | O | GOS-02 | 30 dk çalışmada bellek kullanımı sabit kalır, FPS düşmez |

## 2.2.6 ESK: Eşik ve alarm
| Kimlik | Nasıl karşılanır | Zorluk | Bağımlılık | Kabul ölçütü |
|---|---|---|---|---|
| ESK-01 | Her sensör için alt/üst giriş kutuları + "uygula" | K | — | Girilen eşikler grafikte ve alarm mantığında kullanılır |
| ESK-02 | Giriş doğrulama (sayı, aralık, alt < üst) | K | ESK-01 | Geçersiz girişte hata mesajı, eşik değişmez |
| ESK-03 | Alarm durumunda gösterge kırmızı + yanıp sönen uyarı + olay listesine kayıt | K | ESK-01 | Sıcaklık sensörü elle ısıtılınca (parmakla tutma) alarm 1 sn içinde görünür |
| ESK-04 | Histerezis (ör. 30 °C'de alarm, 29,5 °C'de normal) + en az 0,5 sn süre koşulu | O | ESK-03 | Değer eşiğin çevresinde salınırken alarm titremez |
| ESK-05 | Arduino'da: eşik ve histerezisle fan/LED kuralı; eşikler `THR` komutuyla gelir (B2) | O | KMT-02, ILT-01 | Otomatik modda sıcaklık eşiği aşınca fan Arduino tarafından açılır; USB kopuk olsa bile kural çalışır |
| ESK-06 | "Alarmı onayla" düğmesi; onaylanan alarm sessize alınır, durum sürerse işaret kalır | K | ESK-03 | Onaylanınca uyarı söner, değer normale dönmeden işaret kalkmaz |
| ESK-07 | Alarm eşikleri ve `THR` değerleri JSON ayar dosyasında; bağlanınca yalnız `THR` değerleri Arduino'ya gönderilir (B5) | K | ESK-01 | Uygulama kapatılıp açılınca eşikler korunur |

## 2.2.7 KMT: Komutlar
| Kimlik | Nasıl karşılanır | Zorluk | Bağımlılık | Kabul ölçütü |
|---|---|---|---|---|
| KMT-01 | LED aç/kapa düğmesi + parlaklık kaydırıcısı; fan aç/kapa + hız kaydırıcısı | K | ILT-01 | Her denetim karttaki eyleyiciyi değiştirir |
| KMT-02 | Arduino komutu uygular, `$A,sıra,OK` ya da `ERR` gönderir | K | ILT-01 | Her komutun onayı gelir; geçersiz komuta `ERR` döner |
| KMT-03 | Bekleyen komutlar tablosu; 500 ms'de onay yoksa uyarı | O | KMT-02 | Sahte Arduino onay göndermeyince uyarı çıkar |
| KMT-04 | Manuel/otomatik mod anahtarı → `MODE` komutu | K | ESK-05 | Otomatikte eşik fanı yönetir; manuelde kullanıcı |
| KMT-05 | Gönderim hızı seçimi (10/20/50/100 Hz) → `RATE` komutu | K | ARD-02 | Seçilen hız ölçülen mesaj hızına ±%5 içinde yansır |

## 2.2.8 HAT: Hata durumları
| Kimlik | Nasıl karşılanır | Zorluk | Bağımlılık | Kabul ölçütü |
|---|---|---|---|---|
| HAT-01 | `$E` mesajı + değer yok + 2 sn güncelleme yoksa sensör kartı "HATA" | K | ARD-07 | Sensör sökülünce ilgili gösterge hata durumuna geçer, diğerleri çalışmaya devam eder |
| HAT-02 | Sayaçlar: sağlama hatası, kayıp mesaj, onaysız komut, kopma | K | ILT-02, ILT-03 | Sahte Arduino'nun hata senaryolarında sayaçlar doğru artar |
| HAT-03 | Zaman damgalı olay listesi (son N olay) | K | — | Alarmlar, hatalar ve bağlantı olayları sırasıyla listelenir |

## 2.2.9 MIM: Mimari
| Kimlik | Nasıl karşılanır | Zorluk | Bağımlılık | Kabul ölçütü |
|---|---|---|---|---|
| MIM-01 ⚠ | QThread içinde zaman aşımlı okuma döngüsü; ayrıştırılmış örnekler sinyalle iletilir (B3) | Z | ILT-01 | Okuyucu bilerek yavaşlatıldığında (test modu) arayüz hâlâ tepki verir; olay döngüsü gecikmesi ≤ 50 ms |
| MIM-02 | QTimer (≈30 Hz) birikmiş örnekleri toplu çizer | O | MIM-01 | Veri hızı 10'dan 100 Hz'e çıkınca FPS hedefin (≥ 25) üstünde kalır |
| MIM-03 | Arayüz yalnız ana iş parçacığında güncellenir; iş parçacığı yalnız sinyal yayar | O | MIM-01 | Kod incelemesinde okuyucu iş parçacığında arayüz bileşeni çağrısı yok; uzun çalışmada çökme yok |
| MIM-04 | Yazma işlemleri kilitli ya da tek bir yazma kuyruğundan | O | MIM-01 | Yoğun ping + komut testinde Arduino'ya bozuk satır gitmez (`ERR` sayısı 0) |

## 2.2.10 OLC: Ölçüm
| Kimlik | Nasıl karşılanır | Zorluk | Bağımlılık | Kabul ölçütü |
|---|---|---|---|---|
| OLC-01 | Ping döngüsü (`perf_counter`); istatistik + histogram | O | ILT-04, MIM-04 | 1000 ölçümün istatistiği ve histogramı üretilir; tekrarlandığında ortanca ±%20 içinde |
| OLC-02 | Komut gönderim anı ↔ onay varış anı | K | KMT-02 | Komut gecikmesi listesi ve istatistiği üretilir |
| OLC-03 | Her çizimde zaman damgası → FPS ve çizimler arası süre dağılımı | K | MIM-02 | Arayüzde canlı FPS; 60 sn'lik dağılım kaydedilir |
| OLC-04 | Ölçüm paneli + "CSV'ye kaydet" | K | OLC-01..03 | CSV dosyası açılıp grafiklenebilir |
| OLC-05 ⚠ | Ping ile saat farkı tahmini; `$D` zaman damgası bilgisayar saatine çevrilip çizim anıyla karşılaştırılır | Z | OLC-01, ILT-02 | Veri yaşı pozitif ve RTT ile tutarlı; negatif değer çıkmaz |
| OLC-06 | LDR'yi LED'e bakacak şekilde yerleştirip "LED yak" → ışık sıçraması | O | KMT-01, ARD-01 | 20 deneme; sonuçların ortancası raporlanır; RTT + gönderim aralığıyla tutarlı |
| OLC-07 ⚠ | Test modu: okuma ana iş parçacığında (bloke eden) ↔ QThread'de (önerilen); aynı koşulda FPS ve olay döngüsü gecikmesi | O | MIM-01..03, OLC-03 | İki sürümün grafikli karşılaştırması; fark açıkça görülür |
| OLC-08 | `RATE` komutuyla 10/20/50/100 Hz; her hızda ölçüm tekrarlanır | K | KMT-05 | Hız-FPS-gecikme tablosu üretilir |

## 2.2.11 KAY, TST, DOK
| Kimlik | Nasıl karşılanır | Zorluk | Bağımlılık | Kabul ölçütü |
|---|---|---|---|---|
| KAY-01 | "Kayıt başlat/durdur"; toplu yazım (her satırda diske yazmadan) | K | MIM-01 | Kayıt sırasında FPS düşmez; CSV'de tüm sıra numaraları var |
| TST-01 | Python TCP sunucusu: protokole uygun veri + senaryolar (normal, eşik, sensör hatası, bozuk mesaj, onaysız komut, kopma) | O | ILT-01 | Uygulama `socket://localhost:7777` ile bağlanır; her senaryo arayüzde beklenen tepkiyi üretir |
| TST-02 | Ayrıştırıcı ve sağlama için birim testleri (pytest) | K | ILT-01, ILT-03 | Testler geçer; bozuk/yarım/geçerli mesaj örnekleri kapsanır |
| TST-03 | 30 dk+ gerçek kartla çalıştırma | K | Tümü | Çökme yok, bellek sabit, FPS hedefte |
| DOK-01 | Protokol belgesi: mesaj tablosu, örnekler, hata kodları, sürüm | K | — | Üç kişi okur (onay şart değil); Claude ve ChatGPT'ye aynı belge verilir |
| DOK-02 | Pin planı tablosu + fotoğraf (isteğe bağlı çizim aracıyla şema) | K | ARD-09 | Başka biri yalnız belgeye bakarak devreyi kurabilir |
| DOK-03 | README: kurulum, çalıştırma, sahte Arduino kullanımı | K | — | Ekipten biri temiz bilgisayarda README'yi izleyerek uygulamayı çalıştırır |
| DOK-04 | Rapor: mimari şeması, bloke etmeme açıklaması, ölçüm yöntemi ve sonuç grafikleri | O | OLC-* | Görevdeki her madde raporda bir başlıkta karşılanır (2.1.2 tablosu kontrol listesi olarak) |
| DOK-05 | Demo senaryosu: bağlan → canlı veri → eşik/alarm → komut → USB çek/tak → ölçüm ekranı | K | Tümü | Senaryo 5 dakika içinde aksamadan prova edilir |

## 2.2.12 Özet: zorluk ve kritik zincir
| Zorluk | Adet | İsterler |
|---|---|---|
| Z (zor) | 2 | MIM-01, OLC-05 |
| O (orta) | 16 | ARD-03, ILT-03, BAG-03, GOS-02, GOS-05, ESK-04, ESK-05, KMT-03, MIM-02, MIM-03, MIM-04, OLC-01, OLC-06, OLC-07, TST-01, DOK-04 |
| K (kolay) | 42 | Kalanlar |

**Kritik bağımlılık zinciri** (gecikirse her şeyi geciktirir):
`DOK-01 / ILT-01 protokol belgesi` → `TST-01 sahte Arduino` + `ARD-02 gerçek gönderim` → `MIM-01 okuyucu iş parçacığı` → `GOS-02 grafikler` → `OLC-* ölçümler` → `DOK-04 rapor`
Bu zincirin ilk iki halkası **ilk gün** bitmeli; Bölüm 3'teki iş kırılımı buna göre sıralanacak.

**Risk notu (⚠ işaretliler):** ARD-03 ve MIM-01 yapay zekanın en sık hatalı ürettiği yerler (Bölüm 1, T1); BAG-03 ve OLC-05 dikkatli test ister; OLC-07 ileri düzey beklentinin en güçlü kanıtı olduğu için kısılmamalı.

Sonraki faz: 2.3 Önceliklendirme (MoSCoW), en az teslim ve ileri düzey kapsam, doğrulama planı.

---

# Faz 2.3: Önceliklendirme, Kapsam Dilimleri, Doğrulama Planı
Durum: tamamlandı (2026-12-06).

## 2.3.1 Öncelik grupları (MoSCoW)
- **M (Must, mutlaka):** Görev metni ve ileri düzey beklentinin doğrudan karşılığı ya da bunların çalışması için şart. Biri eksikse proje "eksik" sayılır.
- **S (Should, yapılmalı):** Kaliteyi, güvenilirliği ve ileri düzey kanıtını belirgin artırır; zaman darsa kısaltılabilir.
- **C (Could, olursa iyi):** Artı puan; vakit kalırsa.
- **W (Won't, bu sefer yok):** Bilerek kapsam dışı.

| Grup | M (mutlaka) | S (yapılmalı) | C (olursa iyi) |
|---|---|---|---|
| ARD | 01, 02, 03, 04, 05, 07, 09 | 06, 08 | — |
| ILT | 01, 02, 03, 04 | — | 05 |
| BAG | 01, 02, 03, 04, 05 | — | — |
| GOS | 01, 02, 04 | 03, 05 | — |
| ESK | 01, 02, 03 | 04, 05, 07 | 06 |
| KMT | 01, 02, 03 | 04, 05 | — |
| HAT | 01, 02 | 03 | — |
| MIM | 01, 02, 03, 04 | — | — |
| OLC | 01, 02, 03, 04 | 07, 08 | 05, 06 |
| KAY | — | 01 | — |
| TST | 01 | 02, 03 | — |
| DOK | 01, 02, 03, 04, 05 | — | — |
| **Toplam** | **41** | **15** | **4** |

Ek "C" maddeleri (ister listesinde ayrı kimliği olmayan donanım eklemeleri): buzzer ile sesli alarm (B6), DS18B20 ya da BH1750 ile daha doğru ölçüm, eşiklerin Arduino EEPROM'unda saklanması.

**W (bu sefer yok):** kablosuz bağlantı (Wi-Fi, Bluetooth), web ya da mobil arayüz, veritabanı, birden fazla Arduino, kullanıcı girişi/yetkilendirme, bulut. Gerekçe: görev bunları istemiyor ve 1 haftalık hedefe sığmaz.

**Öncelik notları:**
- `BAG-04` (port alanına `socket://` yazabilmek) teknik olarak küçük ama "M": sahte Arduino (TST-01) buna bağlı ve tek kartla paralel çalışmanın anahtarı.
- `OLC-07` (bloke eden / etmeyen karşılaştırma) S grubunun **ilk sırasında**: ileri düzey beklentinin en ikna edici kanıtı.
- `ARD-06` (güvenli durum) S ama yapması çok kolay; erken eklenmesi önerilir.

## 2.3.2 Kapsam dilimleri (hangi sırayla bitecek)
Her dilim **kendi başına çalışan** bir sürümdür; bir sonraki dilim bitmese de elde gösterilebilir bir şey kalır.

| Dilim | Adı | İçerik (ister kimlikleri) | Bittiğinde ne görülür | Hedef (1 haftalık plana göre) |
|---|---|---|---|---|
| 0 | Hazırlık | Kurulumlar; DOK-01 (protokol belgesi v1); ARD-09 (devre); ARD-01 (sensörler Serial Monitor'de) | Üç sensör Serial Monitor'de okunuyor; protokol üç kişi tarafından onaylı | 1. gün |
| 1 | Uçtan uca iskelet | ARD-02, ARD-05, ILT-01..04; TST-01 (temel veri); BAG-01, BAG-02, BAG-04; MIM-01..03; GOS-01; tek bir GOS-02 grafiği | Gerçek kart ya da sahte Arduino'dan gelen veri ayrı iş parçacığıyla okunup ekranda akıyor | 2. gün |
| 2 | **En az teslim** | Kalan tüm M: ARD-03, 04, 07; BAG-03, 05; GOS-02 (üçü), 04; ESK-01..03; KMT-01..03; HAT-01, 02; MIM-04; OLC-01..04; TST-01 (tüm senaryolar); DOK-02, 03 | **Görevdeki her madde çalışıyor**; RTT ve FPS ölçülüyor | 3.–4. gün |
| 3 | Güçlendirme | Tüm S: OLC-07, ARD-06, ESK-04, ESK-05, KMT-04, KMT-05, OLC-08, GOS-03, GOS-05, ESK-07, HAT-03, KAY-01, ARD-08, TST-02, TST-03 | İleri düzey kanıtı (karşılaştırma deneyi), otomatik mod, güvenli durum, kayıt | 5.–6. gün |
| 4 | Teslim ve artılar | DOK-04 (rapor), DOK-05 (demo provası); vakit kalırsa C maddeleri | Rapor, sunum, prova edilmiş demo | 7. gün (sunuma kadar düzeltme payı var) |

**Kural:** Bir dilim bitmeden bir sonrakinin "C" işine geçilmez. Zaman sıkışırsa önce C, sonra S'nin sonundakiler kısılır. M ve OLC-07 kısılmaz.

## 2.3.3 "Bitti" tanımı (her iş için)
Bir iş ancak şunların hepsi sağlanınca "bitti" sayılır:
1. İlgili ister kimliğinin **kabul ölçütü** (Faz 2.2) sağlandı ve nasıl denendiği yazıldı.
2. **Yapan dışında bir ekip üyesi** denedi (çapraz kontrol).
3. Kod GitHub'a gönderildi; kayıt mesajında ister kimliği var (ör. `G17 / ARD-03: millis tabanlı zamanlama`; biçim `docs/baglam-paketi.md` bölüm 7).
4. Bloke etmeme kontrol listesi (2.3.4) geçti.
5. Protokolü değiştirdiyse önce protokol belgesi güncellendi ve ekibe duyuruldu.

## 2.3.4 Kod inceleme kontrol listesi (yapay zekanın ürettiği her kod için)
Yapay zeka araçları bu hataları sık yapar (Bölüm 1, risk T1). Her incelemede bakılır:

**Arduino kodu**
- [ ] `delay(` yok (yalnız `setup()` içinde çok kısa gecikmeler kabul).
- [ ] `pulseIn` çağrısında zaman aşımı verilmiş (≈30000 µs).
- [ ] Seri komutlar parça parça okunuyor; satırın tamamını bekleyen döngü yok.
- [ ] `String` yerine `char[]`; sabit metinler `F("...")` ile.
- [ ] Gönderilen satırlar protokol belgesiyle birebir aynı biçimde.

**Bilgisayar kodu**
- [ ] Seri porttan okuma ana (arayüz) iş parçacığında değil.
- [ ] Okuyucu iş parçacığı arayüz bileşenlerine doğrudan dokunmuyor; sinyal ile iletiyor.
- [ ] Grafik her mesajda değil, zamanlayıcıyla toplu güncelleniyor.
- [ ] Seri okuma zaman aşımlı; kablo çekilince program donmuyor.
- [ ] Veri listeleri sınırsız büyümüyor (halka tampon).
- [ ] Port açma hataları yakalanıyor, kullanıcıya anlaşılır mesaj veriliyor.

## 2.3.5 Doğrulama planı
| Seviye | Ne | Nasıl | Ne zaman | İlgili isterler |
|---|---|---|---|---|
| 1. Birim testi | Ayrıştırıcı, sağlama, istatistik fonksiyonları | pytest; geçerli, bozuk ve yarım mesaj örnekleri | Kod yazıldıkça | TST-02, ILT-03 |
| 2. Sözleşme testi | Arduino ve sahte Arduino çıktısının protokole uyumu | Her iki çıktıdan 100 satır ayrıştırıcıdan geçirilir | Dilim 1 sonu | ILT-01..04 |
| 3. Senaryo testi | Alarm, sensör hatası, bozuk mesaj, onaysız komut, kopma | Sahte Arduino senaryoları + 2.2'deki kabul ölçütleri | Dilim 2 sonu | ESK, HAT, KMT, BAG |
| 4. Donanım testi | Sensör doğruluğu, eyleyiciler, güvenli durum | Termometre/cetvel karşılaştırması, el ile ışık kapatma, USB çekme | Dilim 0, 2, 3 | ARD-* |
| 5. Performans ve ölçüm | RTT, komut gecikmesi, FPS, karşılaştırma deneyi | Ölçüm paneli + CSV, 10/20/50/100 Hz | Dilim 2–3 | OLC-*, MIM-* |
| 6. Dayanıklılık | 30 dk+ çalışma | Gerçek kartla; bellek, FPS, hata sayaçları izlenir | Dilim 3 | TST-03, GOS-05 |
| 7. Kabul (demo provası) | Görevin tüm maddeleri | DOK-05 senaryosu, ekip dışından biri izler | Dilim 4 | Tümü |

**Kabul kontrol listesi:** 2.1.2'deki "görev metni → isterler" tablosu, teslimden önce satır satır işaretlenir. Her satırın tüm M isterleri "bitti" ise görev karşılanmıştır.

## 2.3.6 Hoca tarafı netleşince
Teslim ayrıntıları gelince (rapor biçimi, sunum süresi, değerlendirme ölçütleri) yalnız şunlar yeniden gözden geçirilir: DOK-04/05 içeriği, S ve C sıralaması. M kapsamı görev metnine dayandığı için değişmez.

---

# Bölüm 2 Özeti (ekip için kısa okuma)
- **60 ister** var (2.1.3); her birinin kimliği, nasıl yapılacağı ve **"bitti" testi** (kabul ölçütü) yazılı (2.2). Hepsi yapılabilir.
- **Öncelik:** 41 "mutlaka", 15 "yapılmalı", 4 "olursa iyi" (2.3.1). Kablosuz, web, mobil, veritabanı kapsam dışı.
- **Sıra (kapsam dilimleri):** Hazırlık → uçtan uca iskelet → **en az teslim (3.–4. gün)** → güçlendirme → rapor ve demo (2.3.2).
- **Teknik kararlar (onaylı):** saniyede 20 veri, ekrana ≤ 0,1 sn'de yansıma, ≥ 25 FPS; alarm bilgisayarda, otomatik fan kuralı Arduino'da; veri ayrı iş parçacığında okunur; ışık yüzde; eşikler ayar dosyasında (2.2.1, sade anlatım orada).
- **Her iş için "bitti" kuralı:** kabul testi + başka bir ekip üyesinin denemesi + kayıt mesajında ister kimliği + bloke etmeme kontrol listesi (2.3.3, 2.3.4).
- **Yapay zekaya iş verirken:** ister kimliği + metni + kabul ölçütü + protokol belgesi + 2.3.4 kontrol listesi birlikte verilir.

Sonraki bölüm: Bölüm 3, iş bölümünün fizibilitesi (fizibilite/3-is-bolumu-fizibilitesi.md).
