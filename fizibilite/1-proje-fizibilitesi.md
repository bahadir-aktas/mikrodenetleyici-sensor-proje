# Bölüm 1: Proje Fizibilitesi
Proje: Gerçek Zamanlı Sensör İzleme ve Kontrol Paneli (görev metni: proje-tanimi.md)
Ekip: 3 kişi, projeye dair ön bilgi yok. Bu belge sıfırdan başlayan bir okuyucu için yazıldı.

Ekip bağlamı: geliştirme yapay zeka ağırlıklı (bir kişi Claude, iki kişi ChatGPT); malzemeler elde.
Fazlar: 1.1 Sistem ve donanım · 1.2 İletişim, yazılım, ölçüm · 1.3 Malzeme listesi, zaman, beceri, araçlar · 1.4 Risk, alternatifler, sonuç
**Hızlı okuma:** belgenin sonundaki "Bölüm 1 Özeti".

---

# Faz 1.1: Sistem Tanımı, Temel Kavramlar, Donanım ve Arduino Tarafı
Durum: tamamlandı (2026-12-06). Fiyatlar ve kütüphane ayrıntıları bu fazda yok; sırasıyla Faz 1.3 ve 1.2'de doğrulanarak eklenecek.

## 1.1.1 Proje tek cümlede
Arduino'ya bağlı sensörler (sıcaklık, ışık, mesafe) sürekli ölçüm yapar, ölçümleri USB kablosu üzerinden bilgisayara yollar; bilgisayardaki program bu değerleri canlı grafik ve göstergelerle gösterir, kullanıcının belirlediği sınırlar aşılınca alarm verir ve kullanıcının komutlarıyla (ya da otomatik olarak) Arduino'ya bağlı LED / fanı açıp kapatır.

## 1.1.2 Sistemin parçaları ve veri akışı

```
 ┌──────────── ARDUINO TARAFI (gömülü yazılım, C++) ────────────┐        ┌──────────── BİLGİSAYAR TARAFI ───────────────┐
 │                                                               │        │                                               │
 │  Sıcaklık sensörü ─┐                                          │  USB   │  [Okuma iş parçacığı]                         │
 │  Işık sensörü ─────┼─► Ölçüm ─► Paketleme ─► Seri gönderim ───┼───────►│   seri porttan satır/paket okur, ayrıştırır  │
 │  Mesafe sensörü ───┘                                          │ kablo  │        │ (kuyruk)                              │
 │                                                               │        │        ▼                                      │
 │  LED / Fan ◄── Komut uygulama ◄── Komut ayrıştırma ◄── Seri al◄┼────────┤  [Arayüz] grafikler, göstergeler, alarmlar,  │
 │                                                               │        │   eşik ayarları, komut düğmeleri             │
 │  (isteğe bağlı) yerel güvenlik: bağlantı koparsa güvenli durum │        │  [Ölçüm] gecikme ve ekran yenileme hızı      │
 └───────────────────────────────────────────────────────────────┘        └───────────────────────────────────────────────┘
```

Dört iş birimi var; ileride iş bölümü (Bölüm 3) de büyük olasılıkla bu sınırlardan geçecek:
1. **Donanım:** sensörlerin ve eyleyicilerin (LED, fan) devreye bağlanması.
2. **Gömülü yazılım (Arduino):** ölçüm, gönderim, komut alma ve uygulama.
3. **İletişim protokolü:** iki tarafın konuştuğu "dil" (mesaj biçimi). İki tarafı birbirine bağlayan sözleşme budur.
4. **Bilgisayar uygulaması:** veri alma, gösterme, eşik/alarm, komut, ölçüm.

## 1.1.3 Temel kavramlar (sözlük)
| Kavram | Kısa açıklama | Bu projede nerede |
|---|---|---|
| Mikrodenetleyici | Tek yonga üzerinde işlemci + bellek + giriş/çıkış birimleri olan küçük bilgisayar | Arduino Uno'nun beyni (ATmega328P) |
| Sensör | Fiziksel bir büyüklüğü (sıcaklık, ışık, mesafe) elektrik sinyaline çeviren eleman | Ölçüm tarafı |
| Eyleyici (aktüatör) | Elektrik sinyaliyle fiziksel bir iş yapan eleman | LED, fan |
| Analog / dijital sinyal | Analog: sürekli gerilim (ör. 0–5 V arası her değer). Dijital: 0 ya da 1 | LDR ve LM35 analog; DS18B20, HC-SR04 dijital |
| ADC (analog-dijital çevirici) | Analog gerilimi sayıya çevirir. Uno'da 10 bit: 0–5 V → 0–1023 | Analog sensör okumak |
| PWM | Pini çok hızlı açıp kapatarak "ortalama" güç ayarlama | LED parlaklığı, fan hızı |
| GPIO / pin | Arduino'nun giriş-çıkış bacakları | Her bağlantı |
| UART / seri iletişim | Verinin tek hat üzerinden bit bit, sırayla gönderilmesi | Arduino ↔ bilgisayar |
| Seri port (COM portu) | Bilgisayarın seri cihazı gördüğü giriş (Windows'ta COM3, COM4 gibi) | Uygulamanın bağlandığı yer |
| Baud hızı | Saniyedeki sembol (burada bit) sayısı; iki taraf aynı olmalı (ör. 115200) | Bağlantı ayarı |
| Protokol | Mesajların biçimi ve kuralları (hangi sırada, hangi ayraçla, nasıl doğrulanır) | Bölüm 1.2'de seçilecek |
| I2C, 1-Wire | Birden fazla sensörü az kabloyla bağlamaya yarayan dijital veri yolları | BH1750, VL53L0X (I2C), DS18B20 (1-Wire) |
| Eşik (threshold) | Alarmın ya da otomatik işin tetiklendiği sınır değer | "Sıcaklık > 30 °C ise fanı aç" |
| Histerezis | Açma ve kapama eşiklerinin farklı tutulması (ör. 30 °C'de aç, 28 °C'de kapat); sınırda sürekli aç-kapa titremesini önler | Eşik mantığı |
| Bloke etme (blocking) | Bir işlemin bitmesini beklerken programın başka hiçbir şey yapamaması | İleri düzey beklentinin konusu |
| İş parçacığı (thread) | Aynı programın içinde eşzamanlı yürüyen ayrı iş kolu | Veri alma ile arayüzü ayırmak |
| Gecikme (latency) | Bir olayın bir uçtan diğerine varma süresi | Ölçülecek |
| Ekran yenileme hızı (FPS / Hz) | Arayüzün saniyede kaç kez güncellendiği | Ölçülecek |
| Örnekleme hızı | Sensörün saniyede kaç kez okunduğu | Tasarım kararı |
| Gömülü yazılım (firmware) | Mikrodenetleyiciye yüklenen program | Arduino kodu (.ino) |

## 1.1.4 Arduino Uno: neyi yapabilir, nerede zorlanır
Görevde önerilen kart Arduino Uno (R3; çekirdeği ATmega328P).

| Özellik | Değer | Bu proje için anlamı |
|---|---|---|
| İşlemci | 8 bit, 16 MHz | 3 sensör + seri iletişim için fazlasıyla yeterli |
| Program belleği (Flash) | 32 KB (≈0,5 KB önyükleyici) | Bu proje rahat sığar |
| Çalışma belleği (SRAM) | **2 KB** | En dar kaynak: büyük metin tamponları ve `String` sınıfının aşırı kullanımı belleği parçalar ve kartın kilitlenmesine yol açabilir. Sabit boyutlu `char` dizileri kullanılmalı |
| EEPROM | 1 KB | Eşik değerleri kalıcı saklanabilir (elektrik kesilse de kalır) — artı özellik |
| Dijital pin | 14 (6'sı PWM: 3, 5, 6, 9, 10, 11) | Fan/LED için PWM pini ayrılmalı |
| Analog giriş | 6 (A0–A5), 10 bit ADC | LDR ve LM35 için yeterli. A4/A5 aynı zamanda I2C hattıdır |
| Pin başına akım | Önerilen en çok ≈20 mA | LED doğrudan (dirençle) sürülebilir; **fan doğrudan pinden sürülemez** |
| Seri port | 1 donanım UART'ı (pin 0/1), USB üzerinden bilgisayara bağlı | Pin 0 ve 1 başka işe kullanılmamalı |
| Seri alım tamponu | 64 bayt | Gelen komutlar hızlı okunmazsa taşar; kod bekleme yapmamalı |
| Otomatik sıfırlama | Bilgisayar seri portu açınca kart yeniden başlar | Uygulama bağlanınca ≈1–2 sn beklemeli ya da kartın "hazırım" mesajını beklemeli |
| Besleme | USB'den 5 V (USB 2.0 portu ≈500 mA verir) | LED ve sensörler için yeterli; fan için akım bütçesi hesaplanmalı |

Alternatif kartlar (gerekirse): Arduino Uno R4 (Minima / WiFi; 48 MHz, 32 KB SRAM) daha güçlü ve Uno ile aynı yerleşimde; Arduino Nano aynı çekirdekli daha küçük kart. Görev "Uno" dediği için varsayılan Uno R3'tür; R4 de "Uno" adını taşır, hocaya sorulabilir.

**Sonuç:** Uno bu iş için yeterli. Dikkat edilecek üç nokta: 2 KB bellek, pin akım sınırı ve seri portun açılınca kartı sıfırlaması.

## 1.1.5 Sensör seçenekleri
Her ölçüm için yaygın, ucuz ve Arduino ile sık kullanılan seçenekler. "Öneri" sütunu bu projenin hedeflerine (kolay kurulum + gerçek zamanlılığı bozmama + ölçüm kalitesi) göredir.

### Sıcaklık
| Sensör | Tür | Doğruluk / aralık | Okuma süresi | Artı | Eksi |
|---|---|---|---|---|---|
| **LM35** | Analog (10 mV/°C) | ±0,5 °C (25 °C'de, tipik); 0–100 °C pratik; tek beslemeli bağlantıda ≈2 °C altını ölçemez | Anlık (analog okuma) | En basit; bekleme yok; kütüphane gerekmez | 5 V referansla çözünürlük ≈0,5 °C (iç 1,1 V referansla ≈0,1 °C); kablo gürültüsüne duyarlı |
| **DS18B20** | Dijital (1-Wire) | ±0,5 °C (−10…+85 °C) | 12 bitte ≈750 ms dönüşüm | Doğru, gürültüye dayanıklı, su geçirmez prob seçeneği | Dönüşüm uzun: beklenerek okunursa programı ≈0,75 sn kilitler; "başlat, sonra oku" yapısı gerekir |
| DHT11 / DHT22 | Dijital (tek hat) | DHT11 ±2 °C; DHT22 ±0,5 °C (+ nem ölçer) | DHT11 en çok 1 Hz, DHT22 en çok 0,5 Hz | Nem de ölçer (artı özellik) | Yavaş; okuma sırasında hassas zamanlama gerekir (bazı kütüphaneler bu sırada kesmeleri kapatır, bu da seri alımı bozabilir) |
| NTC termistör | Analog (direnç) | Kalibrasyona bağlı | Anlık | Çok ucuz | Doğrusal değil, formül/kalibrasyon gerekir |

**Öneri:** LM35 (en kolay, bekleme yok). Daha doğru ölçüm ve "bloke etmeyen tasarım" göstermek istenirse DS18B20 (beklemesiz okuma iyi bir örnek olur).

### Işık
| Sensör | Tür | Çıktı | Artı | Eksi |
|---|---|---|---|---|
| **LDR (foto direnç) + 10 kΩ direnç** | Analog (gerilim bölücü) | Göreli değer (0–1023) | Çok ucuz ve basit | Lüks vermez, doğrusal değil; eşik "göreli" tanımlanır |
| **BH1750** | Dijital (I2C) | Lüks (≈1–65535 lx) | Gerçek birim; doğru | Kütüphane + I2C bağlantısı gerekir |
| TEMT6000 | Analog | Akıma bağlı gerilim | Basit, LDR'den daha doğrusal | Yine kalibrasyon ister |

**Öneri:** LDR ile başlamak (en basit). Rapor ve sunumda "gerçek birim" isteniyorsa BH1750.

### Mesafe
| Sensör | Tür | Aralık | Artı | Eksi |
|---|---|---|---|---|
| **HC-SR04** | Ultrasonik (tetik + yankı) | ≈2–400 cm | En yaygın, ucuz, çok örnek kod | Yankı süresi `pulseIn` ile beklenerek ölçülür: zaman aşımı ayarlanmazsa yankı gelmediğinde varsayılan olarak 1 saniyeye kadar bekler. Ölçümler arası ≥60 ms önerilir. Ses hızı sıcaklığa bağlıdır |
| VL53L0X | Lazer uçuş süresi (I2C) | ≈3–200 cm | Dar ışın, hızlı, sessiz | Kütüphane gerekir; parlak güneşte menzil düşer |
| Sharp GP2Y0A21 | Kızılötesi (analog) | ≈10–80 cm | Okuması kolay (analog) | Doğrusal değil, dar aralık |

**Öneri:** HC-SR04, ama zaman aşımı sınırlı ölçümle (≈30 ms, yaklaşık 5 m'ye karşılık gelir). Artı puan fikri: sıcaklık sensörünün değeriyle ses hızını düzeltmek (sıcaklık × mesafe sensörünü birbirine bağlayan, ders konusuyla ilgili iyi bir ayrıntı).

## 1.1.6 Eyleyici seçenekleri (LED / fan)
| Seçenek | Nasıl sürülür | Kontrol | Not |
|---|---|---|---|
| **LED** | Pin → 220–330 Ω direnç → LED | Aç/kapa ya da PWM ile parlaklık | En kolay; ilk prototip için ideal |
| RGB LED | 3 pin + 3 direnç | Renk ile durum (yeşil normal, sarı uyarı, kırmızı alarm) | Alarm görselleştirmesi için güzel |
| **5 V küçük DC fan** | **Transistör ya da MOSFET + geri akım diyotu** (ör. 1N4007); pin doğrudan süremez | PWM ile hız | Fan akımı tipik 100–200 mA; USB bütçesi içinde kalmalı. Hazır "MOSFET modülü" ya da "fan modülü" bağlantıyı kolaylaştırır |
| 12 V bilgisayar fanı | Harici 12 V adaptör + MOSFET | 4 pinli fanlarda PWM | Daha güçlü ama ek güç kaynağı ve ortak toprak gerekir |
| Röle modülü | Hazır modül | Sadece aç/kapa | Ses yapar, PWM yok; yüksek güçlü yükler için |
| Buzzer (isteğe bağlı) | Pin (aktif buzzer) | Aç/kapa | Arduino tarafında sesli alarm (artı özellik) |

**Öneri:** Hem LED hem 5 V fan. LED durum göstergesi olur, fan PWM ile hızı ayarlanan eyleyici olur. Fan sürüşü için hazır MOSFET modülü acemi ekip için en güvenli yol.

**Elektrik güvenliği ve kartı korumak için:** LED'i dirençsiz bağlamayın; fan gibi motorları pinden doğrudan sürmeyin; harici kaynak kullanılırsa kaynağın eksisi Arduino GND'sine bağlanmalı (ortak toprak); devre bağlantıları kart USB'den çıkarılmışken değiştirilmeli.

## 1.1.7 Örnek pin planı (taslak)
> **Geçersiz (ilk taslak, 2026-12-06).** Güncel pin planı: `docs/baglam-paketi.md` bölüm 3 (ana LED D6, RGB D9–D11, buzzer D12, L9110 için D4). Aşağıdaki tablo yalnız tarihçe için duruyor; devre kurarken kullanılmaz.

| Eleman | Pin | Gerekçe |
|---|---|---|
| LM35 çıkışı | A0 | Analog giriş |
| LDR bölücü orta noktası | A1 | Analog giriş |
| HC-SR04 TRIG / ECHO | D7 / D8 | Sıradan dijital pinler |
| LED (ya da RGB) | D9 (R, G, B için D9, D10, D11) | PWM pinleri |
| Fan MOSFET kapısı | D5 | PWM pini |
| (I2C sensör seçilirse) SDA / SCL | A4 / A5 | Uno'nun I2C pinleri |
| Boş bırakılan | D0 / D1 | USB seri hattı |

## 1.1.8 Arduino tarafı yazılım tasarım ilkeleri
İleri düzey beklenti ("veri alma ve arayüz birbirini bloke etmemeli") genelde bilgisayar tarafı için düşünülür; ama Arduino tarafı bloke olursa bilgisayar ne yaparsa yapsın veri takılır. Bu yüzden iki tarafta da aynı ilke geçerlidir.

1. **`delay()` kullanmayın; zamanlamayı `millis()` ile yapın.** Her iş (ölçüm, gönderim, komut okuma) kendi zamanı geldikçe kısa sürede yapılıp bırakılır ("işbirlikçi çoklu görev").
2. **Bekleyen sensör işlemleri sınırlanmalı ya da bölünmeli:** HC-SR04 için kısa zaman aşımı; DS18B20 için "dönüşümü başlat, 750 ms sonra oku".
3. **Komutlar parça parça okunmalı:** her döngüde gelen baytlar bir tampona eklenir, satır sonu gelince komut işlenir. Satırın tamamını beklemek döngüyü kilitler.
4. **Bellek:** sabit boyutlu tamponlar, `String` yerine `char[]`; sabit metinler `F("...")` ile Flash'ta tutulur.
5. **Gönderim hızı ölçümden ayrı ayarlanmalı:** ör. her sensör kendi hızında ölçülür, gönderim saniyede 10–20 kez yapılır. Hız bilgisayardan komutla değiştirilebilir (artı özellik).
6. **Güvenli durum (failsafe):** bilgisayardan belli bir süre (ör. 3 sn) haber gelmezse fan kapatılır ya da yerel eşik kuralı devreye girer. Kablo çıkarıldığında sistem kontrolsüz kalmaz; raporda güçlü bir mühendislik noktası olur.
7. **Hata bildirimi:** sensör okunamazsa (ör. HC-SR04 yankı vermedi, DS18B20 bağlı değil) "değer yok" ya da hata kodu gönderilmeli; bilgisayar bunu arayüzde "hata durumu" olarak gösterir (görev metnindeki "alarm ve hata durumları" isteri).
8. **Kalibrasyon ve filtre:** ham değerler gürültülüdür; hareketli ortalama ya da medyan filtre (özellikle mesafe için) kullanılabilir.

## 1.1.9 Donanımsız ilerleme seçenekleri (ön değerlendirme)
Donanım gelene kadar ya da ekipte herkesin kartı olmadığında yazılım tarafı durmamalı. Seçenekler (ayrıntısı ve doğrulaması Faz 1.2'de):
- **Sahte Arduino (yazılımla taklit):** Bilgisayarda aynı protokolle rastgele/senaryolu veri üreten küçük bir program. Arayüz ekibi kartsız çalışır; testlerde de kullanılır. Öneri: projenin ilk haftasında yazılmalı.
- **Sanal seri port çifti:** Windows'ta iki sanal COM portunu birbirine bağlayan bir araç; sahte Arduino ile uygulama gerçek seri port üzerinden konuşur.
- **Çevrim içi devre benzetimi:** Arduino ve yaygın sensörleri tarayıcıda benzeten araçlar var. Bilgisayar uygulamasına bağlanma desteği Faz 1.2'de doğrulanacak.

## 1.1.10 Faz 1.1 sonucu
- **Teknik olarak yapılabilir.** Görevdeki donanım yaygın, ucuz ve bol örnekli. Uno'nun kapasitesi bu iş için yeterli.
- **Zorluk donanımda değil, "gerçek zamanlı ve bloke etmeyen" tasarımda.** Arduino tarafında `delay`/beklemeli okuma, bilgisayar tarafında da arayüzü kilitleyen okuma en olası hatalardır. Bu, projenin değerlendirmede fark yaratacak kısmıdır.
- **Önerilen başlangıç donanımı:** Uno R3, LM35, LDR + 10 kΩ, HC-SR04, LED (tercihen RGB) + dirençler, 5 V fan + MOSFET modülü, breadboard ve kablolar. Daha doğru ölçüm için yükseltme: DS18B20, BH1750.
- **Açık noktalar (Faz 1.4'te ekibe sorulacak):** Elde donanım var mı? Kart Uno R3 mü olmalı, R4 kabul edilir mi? Nem gibi ek ölçüm artı puan sayılır mı? → **Cevaplandı (1.4.5):** set + eski parçalar elde, kullanıcıda 1 klon Uno.

Sonraki faz: 1.2 İletişim protokolü, bilgisayar uygulaması seçenekleri, bloke etmeyen mimari, gecikme/FPS ölçüm yöntemi, donanımsız geliştirme.

---

# Faz 1.2: İletişim, Bilgisayar Yazılımı, Bloke Etmeyen Mimari, Ölçüm
Durum: tamamlandı (2026-12-06). Kütüphane bilgileri Context7 ile resmi belgelerden doğrulandı: pySerial (/pyserial/pyserial), pyqtgraph (/pyqtgraph/pyqtgraph), Wokwi (/wokwi/wokwi-docs). Qt'nin iş parçacığı ve sinyal yapısı uzun süredir değişmeyen temel API olduğu için ayrıca sorgulanmadı.
Ekip bağlamı: Geliştirme yapay zeka ağırlıklı olacak (bir kişi Claude, iki kişi ChatGPT). Seçimler bu bağlam da göz önünde tutularak değerlendirildi (1.2.7).

## 1.2.1 Seri iletişim kapasitesi
Seri hatta her bayt 10 bit taşır (8 veri + başlangıç + bitiş biti, "8N1").

| Baud | Bayt/sn | 1 baytın süresi | 40 baytlık mesajın hatta süresi |
|---|---|---|---|
| 9600 | 960 | ≈1,04 ms | ≈42 ms |
| 57600 | 5760 | ≈0,17 ms | ≈6,9 ms |
| **115200** | **11520** | **≈87 µs** | **≈3,5 ms** |

Örnek: kesinleşen protokoldeki veri mesajı (`$D,152,48213,23.5,61,87.4,0,128,M,0*1C` + satır sonu) ≈40 bayt. Saniyede 20 mesaj = 800 bayt/sn, yani 115200 baud'un **≈%7'si**. Saniyede 100 mesajda bile ≈%35. (İlk taslakta 32 bayt varsayılmıştı; sonuç değişmedi.)
**Sonuç:** Kapasite sorun değil. **115200 baud önerilir:** 9600'de tek mesaj ≈42 ms sürer ve gecikmeye doğrudan eklenir.

Gerçek gecikmeye hat süresinden başka katkılar da var: Uno'daki USB köprü yongası, USB'nin çerçeve aralıkları (milisaniye düzeyi), işletim sisteminin sürücü ve zamanlaması, uygulamanın okuma biçimi. Toplamın birkaç ms ile birkaç on ms arasında olması beklenir; **kesin değer ölçümle bulunacak** (1.2.5). Bu, projenin ölçüm isterinin konusu.

## 1.2.2 Protokol (mesaj biçimi) seçenekleri
> **Aşağıdaki "Taslak" kısmı geçersiz (ilk taslak).** Geçerli protokol: `docs/protokol.md` (alan sırası, komut adları ve değerleri farklıdır: ör. ışık yüzde, `MODE,A`, `THR,T`, `$D` 9 alan). Seçenek karşılaştırması (A/B/C) geçerliliğini korur.

| Seçenek | Örnek | Artı | Eksi |
|---|---|---|---|
| **A. Metin satırı (ayraçlı) + sağlama** | `$D,152,48213,23.5,612,87.4,0*44` (eski biçim) | Serial Monitor'de gözle okunur, hata ayıklaması kolay; yapay zekanın doğru üretmesi kolay; Arduino'da az bellek | Sayılar metin olduğu için mesaj biraz uzun (kapasite yine yeterli) |
| B. JSON satırı | `{"t":23.5,"l":612,"d":87.4}` | Kendini açıklar, alan eklemek kolay | Uzun; Arduino'da JSON kütüphanesi 2 KB belleği zorlar |
| C. İkili paket (başlık + uzunluk + veri + CRC) | `AA 55 0C ...` | En kısa ve en sağlam | Gözle okunmaz; çerçeveleme/kayma hataları acemi ekipte zaman yer |

**Öneri: A.** Taslak (geçersiz; kesinleşen hâli `docs/protokol.md`):
- Mesaj `$` ile başlar, satır sonuyla (`\n`) biter. Alanlar virgülle ayrılır. `*` sonrası iki haneli sağlama (alanların XOR'u). Bozuk ya da yarım satır atılır ve "hata sayacı" artar (arayüzde gösterilir).
- **Arduino → bilgisayar:**
  - `$D,sıra,ms,sicaklik,isik,mesafe,durum*SS`: veri (sıra numarası kayıp mesajı, `ms` zaman damgası gecikme ölçümünü sağlar)
  - `$A,komut_sıra,OK*SS` / `$A,komut_sıra,ERR,kod*SS`: komut alındı/uygulandı ya da hata
  - `$E,kod,açıklama*SS`: hata durumu (ör. mesafe sensörü yanıt vermiyor)
  - `$H,sürüm*SS`: açılışta "hazırım" mesajı (otomatik sıfırlamadan sonra uygulama bunu bekler)
- **Bilgisayar → Arduino:**
  - `$C,sıra,LED,1*SS` · `$C,sıra,FAN,180*SS` (0–255 PWM) · `$C,sıra,MODE,AUTO*SS`
  - `$C,sıra,THR,TEMP,30.0,28.0*SS` (eşik ve histerezis; Arduino tarafında otomatik mod için)
  - `$C,sıra,RATE,20*SS` (saniyedeki gönderim sayısı)
  - `$P,sıra*SS`: ping (gecikme ölçümü), Arduino hemen `$P,sıra,ms*SS` diye yanıtlar
- Her komut onaylanır (`$A`). Onay belli sürede gelmezse arayüz "komut uygulanamadı" uyarısı gösterir. Bu, "komutlar Arduino tarafından uygulanmalıdır" isterini doğrulanabilir yapar.
- Bilgisayar düzenli komut ya da ping gönderdiği için Arduino bağlantının koptuğunu da anlayabilir (güvenli durum, 1.1.8 madde 6).

Bu protokol belgesi **iki tarafın sözleşmesidir**. Ekip üyeleri ve kullandıkları yapay zeka araçları aynı belgeye bakmalı (1.2.7).

## 1.2.3 Bilgisayar uygulaması: dil ve arayüz seçenekleri
| Seçenek | Seri port | Canlı grafik | Bloke etmeyen yapı | Yapay zeka desteği | Kurulum / taşınabilirlik | Değerlendirme |
|---|---|---|---|---|---|---|
| **1. Python + PySide6 (Qt) + pyqtgraph + pySerial** | pySerial (olgun, yaygın) | pyqtgraph: gerçek zamanlı bilimsel çizim için tasarlanmış, NumPy ile hızlı | QThread + sinyal/yuva ya da pySerial'in hazır okuyucu iş parçacığı | Çok güçlü (en çok örneği olan alan) | pip ile kurulur; Windows/Mac/Linux | **Önerilen** |
| 2. Python + Tkinter + matplotlib | pySerial | matplotlib gerçek zamanlıda yavaş (özel teknik ister) | Tkinter iş parçacığına duyarlı; `after()` ile kuyruk okunur | Güçlü | Tkinter Python ile gelir | Basit ama hızlı grafikte zayıf; FPS ölçümünde kötü sonuç verir |
| 3. C# (WinForms/WPF) + System.IO.Ports | Dahili | Ek grafik kütüphanesi | Olay tabanlı okuma + arayüze `Invoke` | Güçlü | Visual Studio gerekir; yalnız Windows | İyi ama ekip C# bilmiyorsa öğrenme yükü fazla |
| 4. Web: tarayıcı + Web Serial API (JavaScript) | Tarayıcı içinde (Chrome/Edge) | Chart.js vb. | async/await | Güçlü | Kurulumsuz; yalnız Chromium tarayıcılar | Şık ama iş parçacığı göstermek zor, ölçüm tarayıcıya bağlı |
| 5. Python arka uç + web arayüzü (WebSocket) | pySerial | Tarayıcıda | Arka uç iş parçacığı + WebSocket | Güçlü | İki parça (sunucu + sayfa) | Fazla parçalı; bu proje için gereğinden karmaşık |

**Öneri: Seçenek 1.** Gerekçe: (a) pySerial ve pyqtgraph alanın standart araçları; pyqtgraph doğrudan gerçek zamanlı bilimsel çizim için yapılmış. (b) Qt, "arayüz ana iş parçacığında, veri ayrı iş parçacığında" modelini doğal olarak destekliyor; ileri düzey beklenti doğrudan karşılanıyor. (c) Python, yapay zeka araçlarının en iyi kod ürettiği dil. (d) Ölçüm için Python'un yüksek çözünürlüklü saati (`time.perf_counter`) yeterli.
Not: PySide6, Qt şirketinin resmi Python bağlaması (LGPL lisanslı); PyQt6 neredeyse aynı API'ye sahip ama lisansı GPL. Okul projesinde ikisi de olur; bir kez seçilip karıştırılmamalı.

## 1.2.4 Bloke etmeyen mimari (önerilen yapı)
```
 [Okuyucu iş parçacığı]                      [Arayüz (ana) iş parçacığı]
  seri porttan satır oku (zaman aşımlı)        Zamanlayıcı (ör. 30 Hz) her tetiklendiğinde:
  → sağlamayı doğrula, ayrıştır                  → kuyruktaki TÜM yeni örnekleri al
  → varış anını damgala (perf_counter)           → halka tampona ekle (son N saniye)
  → kuyruğa koy / sinyal yay ───────────────►    → grafikleri ve göstergeleri bir kez çiz
                                                 → eşik/alarm durumunu güncelle
 [Yazma]                                        Kullanıcı komutu → komut kuyruğu ──► seri port
  kilitli (thread-safe) yazma                    (onay bekleme süresi takip edilir)
```
Temel ilkeler:
1. **Veri hızı ile ekran hızı ayrılır.** Veri 20–100 Hz gelebilir, ekran 30 Hz yenilenir. Her mesajda grafiği yeniden çizmek arayüzü boğar; zamanlayıcı birikenleri toplu çizer. Görev metnindeki "birbirini bloke etmeme" isteğinin merkezi budur.
2. **Arayüz bileşenlerine yalnız ana iş parçacığından dokunulur** (Qt kuralı). Okuyucu iş parçacığı veriyi sinyal ya da kuyrukla iletir.
3. **Seri okuma her zaman zaman aşımlıdır.** Kablo çekildiğinde uygulama donmaz; "bağlantı koptu" durumu gösterilir ve yeniden bağlanma denenir.
4. pySerial'in hazır `ReaderThread` + `LineReader` yapısı (satır satır okuyan arka plan iş parçacığı, kilitli yazma) bu deseni doğrudan sağlar. Elle yazılmış bir QThread okuyucusu da olur. Hangisinin seçileceği Bölüm 2'de kararlaştırılır.
5. pyqtgraph'ta hızlı güncelleme için: veriyi Python listesi değil NumPy dizisi olarak vermek, ince (1 piksel) çizgi kullanmak, gerekirse yalnız görünen aralığı çizmek (`setClipToView`). Bunlar pyqtgraph belgelerindeki performans önerileri.
6. Alternatif: Qt'nin kendi seri port modülü (QSerialPort) olay tabanlıdır; ayrı iş parçacığı olmadan da bloke etmez. Ancak ödevde "iş parçacığıyla ayrıştırma" göstermek daha açık bir kanıt olduğu için ana öneri iş parçacıklı yapı.
7. İsteğe bağlı: gelen veriyi CSV dosyasına yazmak (ayrı iş parçacığında ya da toplu yazımla). Rapordaki grafikler ve ölçümler bu kayıttan üretilir.

**Kanıt için öneri:** Uygulamaya bir "test modu" eklenebilir: bilerek bloke eden (okumayı arayüz iş parçacığında yapan) sürüm ile önerilen sürüm aynı koşulda ölçülür, FPS ve gecikme farkı raporda grafikle gösterilir. İleri düzey beklentiyi en ikna edici biçimde gösteren yol budur.

## 1.2.5 Ölçüm yöntemi: gecikme ve ekran yenileme hızı
| Ölçülen | Yöntem | Not |
|---|---|---|
| **Gidiş-dönüş gecikmesi (RTT)** | Bilgisayar `$P,sıra` gönderir, gönderim anını (`perf_counter`) kaydeder; Arduino hemen yanıtlar; yanıtın varış anıyla fark alınır. Tek yön ≈ RTT/2 (simetri varsayımı, raporda belirtilmeli) | 1000+ ölçüm; en küçük / ortalama / ortanca / %95 / en büyük değer ve histogram |
| **Komut gecikmesi** | Komut gönderimi → `$A` onayının varışı. Arduino onayı komutu uyguladıktan sonra gönderir | "Komutlar uygulanmalı" isterinin ölçülebilir kanıtı |
| **Veri yaşı (sensör → ekran)** | Mesajdaki Arduino zaman damgası (`ms`), ping ile hesaplanan saat farkı üzerinden bilgisayar saatine çevrilir; ekrana çizildiği anla karşılaştırılır | Saat farkı periyodik olarak yeniden hesaplanmalı (Uno'nun saati zamanla kayar) |
| **Uçtan uca fiziksel gecikme (artı puan)** | LDR, LED'e bakacak şekilde konur. Bilgisayar "LED yak" komutunu gönderir, ışık değerindeki sıçramanın ekrana geldiği ana kadar geçen süreyi ölçer | Komut → Arduino → LED → sensör → seri → ekran döngüsünün tamamı; ek donanım gerektirmez |
| **Ekran yenileme hızı (FPS)** | Her çizimde zaman damgası alınır; saniyedeki çizim sayısı ve çizimler arası sürenin dağılımı hesaplanır | Farklı veri hızlarında (10, 50, 100 Hz) tekrarlanır |
| **Bloke olma kanıtı** | Arayüzdeki "olay döngüsü gecikmesi": 10 ms'lik bir zamanlayıcının gerçekte kaç ms'de bir çalıştığı | Bloke eden sürümde bu değer belirgin biçimde büyür |
| (İsteğe bağlı) Kayıp mesaj oranı | Sıra numaralarındaki boşluklar + sağlama hataları | Güvenilirlik göstergesi |
| (İsteğe bağlı) İşlemci kullanımı | İşletim sistemi işlem bilgisi | FPS / veri hızı ilişkisini yorumlamak için |

Ölçüm sonuçları uygulamada canlı gösterilebilir (ör. "RTT: 4,1 ms · FPS: 30") ve CSV'ye yazılıp raporda grafiklenir.

## 1.2.6 Donanımsız geliştirme ve test
| Yöntem | Ne işe yarar | Doğrulanan bilgi |
|---|---|---|
| **Sahte Arduino (Python betiği)** | Protokole uygun, senaryolu veri üretir: normal, eşik aşımı, sensör hatası, bozuk mesaj, bağlantı kopması. Arayüz geliştiricisi kartsız çalışır; testler tekrarlanabilir | pySerial `socket://host:port` adresiyle TCP üzerinden bağlanabilir; sanal COM sürücüsü kurmak gerekmez |
| **`loop://` adresi** | Yazılanı geri okuyan sanal port; birim testlerinde ayrıştırıcıyı denemek için | pySerial URL işleyicisi |
| **Wokwi (çevrim içi / VS Code) benzetimi** | Gerçek Arduino kodunu sanal Uno'da çalıştırır; bilgisayar uygulaması sanal karta bağlanabilir | Wokwi for VS Code, `wokwi.toml` içinde `rfc2217ServerPort = 4000` ayarıyla RFC2217 sunucusu açar; pySerial `rfc2217://localhost:4000` ile bağlanır. Benzetim sekmesi görünür değilse benzetim duraklayabilir. Desteklenen parçalar arasında HC-SR04, DS18B20, NTC sıcaklık sensörü, LDR ve DHT22 var. **LM35 listede yok** (benzetimde NTC ya da DS18B20 kullanılır). VS Code eklentisinin lisans koşulları kurulumda kontrol edilmeli |

**Tasarım önerisi:** Uygulama portu açarken pySerial'in URL kabul eden açma işlevini kullanırsa, aynı alan `COM3`, `socket://localhost:7777` ve `rfc2217://localhost:4000` değerlerinin hepsini kabul eder. Gerçek kart, sahte Arduino ve benzetim arasında kod değiştirmeden geçilir.

## 1.2.7 Yapay zeka destekli geliştirme açısından değerlendirme
Ekip kodun büyük kısmını yapay zekayla üretecek ve iki farklı araç (Claude, ChatGPT) kullanılacak. Bu durum fizibiliteyi şöyle etkiliyor:

| Konu | Etki | Önlem |
|---|---|---|
| Dil/araç seçimi | Python + Qt + pySerial ve Arduino C++ yapay zekanın en güçlü olduğu alanlardan | Seçenek 1 bu yüzden de uygun |
| **Yapay zekanın varsayılan olarak bloke eden kod üretmesi** | Arduino örneklerinin çoğu `delay()` ve zaman aşımsız `pulseIn()` kullanıyor; **Wokwi'nin resmi HC-SR04 örneği bile böyle.** Yapay zeka büyük olasılıkla bu kalıbı tekrar eder; bu da projenin ileri düzey beklentisini bozar | Her istemde açık kural: "`delay` yok, `millis` ile zamanlama, zaman aşımlı ölçüm, arayüz iş parçacığında seri okuma yok". Kod incelemesinde bu maddeler kontrol edilir |
| **Farklı araçların birbirinden kopması** | Her kişinin aracı protokolü, adları ve klasör yapısını kendi bildiği gibi tasarlayabilir; parçalar birleşmez | Tek "sözleşme" belgesi (protokol + adlandırma + klasör yapısı + kodlama kuralları). Herkes kendi aracına bu belgeyi verir. Değişiklik yalnız belge üzerinden yapılır (`docs/baglam-paketi.md`) |
| Donanım hataları | Yapay zeka devre bağlantısında yanlış pin ya da eksik direnç/transistör önerebilir; bu hata kartı bozabilir | Bağlantılar pin planı (`docs/baglam-paketi.md` bölüm 3) ve modül belgeleriyle karşılaştırılır; güç vermeden önce ikinci bir kişi kontrol eder |
| Anlamadan teslim | Sunumda "bu kod ne yapıyor, neden bloke etmiyor" sorusu gelir | Herkes kendi parçasını anlatabilecek düzeyde anlamalı; yapay zekadan açıklama istemek de işin parçası olmalı |
| Doğrulama | Yapay zeka "çalışır" der ama ölçmez | Sahte Arduino + ölçüm ekranı + otomatik testler, yapay zekanın ürettiğini nesnel olarak sınar |

## 1.2.8 Faz 1.2 sonucu
- **İletişim yapılabilir ve kapasite fazlasıyla yeterli** (115200 baud'da hattın %10'undan azı kullanılır). Gecikmenin asıl kaynağı hat değil, USB, işletim sistemi ve uygulama tasarımı; bu nedenle ölçüm isteri anlamlı.
- **Önerilen yığın:** Arduino C++ (`millis` tabanlı) + metin satırı protokolü (sağlamalı, sıra numaralı, onaylı) + Python / PySide6 / pyqtgraph / pySerial, iş parçacıklı okuyucu ve zamanlayıcılı çizim.
- **Ölçüm isteri karşılanabilir.** RTT, komut gecikmesi, veri yaşı, fiziksel uçtan uca gecikme (LED → LDR) ve FPS ek donanım gerektirmeden ölçülebilir.
- **Kartsız ilerlemek mümkün:** sahte Arduino (socket://), Wokwi benzetimi (rfc2217://) ve birim testleri (loop://).
- **Yapay zeka ağırlıklı geliştirmenin iki ana riski:** bloke eden kod ve araçlar arası kopukluk. İkisi de sözleşme belgesi ve açık istem kurallarıyla yönetilebilir.
- Kesinleşecek kararlar (Bölüm 2): okuyucu yapısı (ReaderThread mi QThread mi), protokol alanları, eşik mantığının yeri (bilgisayar, Arduino ya da ikisi).

Sonraki faz: 1.3 Ayrıntılı malzeme listesi (eldeki setle eşleştirme), zaman, beceri ve araç/ortam fizibilitesi.

---

# Faz 1.3: Malzeme Listesi, Maliyet, Zaman, Beceri ve Araçlar
Durum: tamamlandı (2026-12-06). Eldeki setle eşleştirmeyi ekip elle yapıyor (1.3.3, 1.4.5).
**Fiyat notu:** Fiyatlar 2026-12-06 tarihli web aramasında Robotistan sayfalarında görülen KDV dahil değerlerdir. Sayfalar farklı tarihlerde dizinlenmiş; bazı ürünler stokta yok görünüyor. **Sipariş öncesi sepet fiyatı kontrol edilmeli.** Kesin fiyat yerine aralık verildi.

## 1.3.1 Ayrıntılı malzeme listesi (kontrol listesi)
"Elde" sütunu yerine ekip `fizibilite/malzeme-listesi.md` kontrol listesini işaretler (1.4.5). Z = zorunlu, Ö = önerilen, İ = isteğe bağlı (artı özellik).

### A. Kart ve bağlantı
| # | Malzeme | Adet | Özellik / dikkat | Ne işe yarar | Z/Ö/İ | Robotistan fiyatı (yaklaşık, TL) | Elde |
|---|---|---|---|---|---|---|---|
| A1 | Arduino Uno R3 (uyumlu/klon, CH340) **ya da** orijinal | 1 (ideali ekipte 2–3) | Klon ucuz ve yeterli; CH340 yongalı klonlar Windows'ta sürücü isteyebilir | Ana kart | Z | Klon ≈380–440 · Orijinal ≈1.520–1.665 | ☐ |
| A2 | USB kablosu (Uno için USB-A – USB-B) | 1 | Genelde kartla gelir; veri taşıyan kablo olmalı | Bağlantı + besleme | Z | Kartla birlikte | ☐ |
| A3 | Breadboard, 830 delik | 1 | — | Lehimsiz devre kurma | Z | ≈63 | ☐ |
| A4 | Jumper kablo: erkek-erkek | 1 paket (≈40) | 10–20 cm | Breadboard bağlantıları | Z | ≈60 | ☐ |
| A5 | Jumper kablo: dişi-erkek | 1 paket (≈40) | — | Modül pinlerine bağlantı (HC-SR04, MOSFET modülü) | Ö | ≈58–61 | ☐ |

### B. Sensörler
| # | Malzeme | Adet | Özellik / dikkat | Ne işe yarar | Z/Ö/İ | Fiyat (TL) | Elde |
|---|---|---|---|---|---|---|---|
| B1 | LM35 (LM35DZ olur) | 1 | Analog, 10 mV/°C; bacak sırası belgeden kontrol edilmeli (ters bağlanırsa ısınır) | Sıcaklık | Z | LM35DZ ≈36–38 · orijinal LM35 ≈57–61 | ☐ |
| B2 | LDR, 5 mm | 2 | Biri ortam ışığı, biri LED → LDR gecikme ölçümü için (1.2.5) | Işık | Z | ≈6 / adet | ☐ |
| B3 | HC-SR04 | 1 | 5 V, 2–400 cm, ≈15 mA | Mesafe | Z | ≈63–78 | ☐ |
| B4 | DS18B20 (TO-92 ya da modül) | 1 | 1-Wire; çıplak yonga için 4,7 kΩ çekme direnci gerekir | Daha doğru sıcaklık; beklemesiz okuma örneği | İ | Yonga ≈37 · modül ≈72–74 | ☐ |
| B5 | BH1750 | 1 | I2C (A4/A5) | Lüks cinsinden ışık | İ | Aramada fiyat bulunamadı | ☐ |

### C. Eyleyiciler ve sürücü
| # | Malzeme | Adet | Özellik / dikkat | Ne işe yarar | Z/Ö/İ | Fiyat (TL) | Elde |
|---|---|---|---|---|---|---|---|
| C1 | LED 5 mm (kırmızı, yeşil, sarı) | 3+ | Her birine 220–330 Ω direnç | Durum göstergesi, komutla aç/kapa | Z | Kuruşluk / setlerde bol | ☐ |
| C2 | RGB LED, 5 mm ortak katot | 1 | 3 direnç; ortak katot GND'ye | Normal/uyarı/alarm renkle | Ö | ≈7 | ☐ |
| C3a | **Fan seçeneği 1: L9110 sürücülü fan modülü** | 1 | Sürücü ve pervane üstünde; 2 pinle yön ve PWM ile hız | En kolay fan; ek transistör gerekmez | Z (C3a ya da C3b) | ≈122–125 | ☐ |
| C3b | **Fan seçeneği 2: 5 V DC fan + MOSFET modülü** | 1 + 1 | Modül "lojik seviye" (5 V ile tam açılan) olmalı: **D4184 ya da FR120N** uygun; yaygın **IRF520 modülü 5 V kapı geriliminde tam açılmaz**, bu iş için önerilmez. Fan akımı USB bütçesine uygun olmalı | PWM hızlı gerçek fan | Z (C3a ya da C3b) | Modül ≈40–50 · 5 V 40×40 fan ≈334 (30×30 küçük fanlar daha ucuz; gerilimi sayfadan doğrulanmalı) | ☐ |
| C4 | Diyot 1N4007 | 2 | Çıplak fan ve MOSFET kullanılırsa fanın uçlarına ters bağlanır (geri akım koruması) | Kartı korur | Z (C3b'de) | Kuruşluk | ☐ |
| C5 | Buzzer (**yalnız aktif** modül) | 1 | Pasif buzzer `tone()` ister, Timer2'yi kullanır ve D11 (RGB mavi) PWM'ini bozar; bu yüzden kullanılmaz | Arduino tarafında sesli alarm | İ | Pasif ≈8 · aktif modül ≈27 | ☐ |

### D. Pasif elemanlar ve ölçüm aracı
| # | Malzeme | Adet | Özellik | Ne işe yarar | Z/Ö/İ | Fiyat (TL) | Elde |
|---|---|---|---|---|---|---|---|
| D1 | Direnç 220 Ω (ya da 330 Ω) | 5+ | 1/4 W | LED akım sınırlama | Z | Çok ucuz | ☐ |
| D2 | Direnç 10 kΩ | 3+ | 1/4 W | LDR gerilim bölücü | Z | Çok ucuz | ☐ |
| D2b | Direnç 100 kΩ | 1 | 1/4 W | LM35 çıkışı (A0) → GND; sensör kopunca 0 okunur, hata anlaşılır (`docs/protokol.md` bölüm 10) | Z | Çok ucuz | ☐ |
| D3 | Direnç 4,7 kΩ | 1 | 1/4 W | DS18B20 çekme direnci | İ (B4 ile) | Çok ucuz | ☐ |
| D4 | Kondansatör 100 nF + 10 µF | 2–3 | Seramik / elektrolitik | Sensör besleme gürültüsünü azaltır (özellikle LM35 ve fan aynı hattaysa) | Ö | Çok ucuz | ☐ |
| D5 | Dijital multimetre | 1 (ekipte) | — | Bağlantı, gerilim, kısa devre kontrolü; donanım hatası ayıklamanın temel aracı | Ö | Yüzlerce TL düzeyi (giriş modelleri) | ☐ |

### Hazır set seçeneği
Robotistan'ın **Uno Başlangıç Seti** (Türkçe kitapçıklı, klon Uno) aramada ≈790–806 TL görünüyor. İçeriğinde klon Uno, USB kablo, breadboard, jumper, dirençler, LED'ler, LDR, **HC-SR04, LM35**, buzzer ve potansiyometre var. Bu set A1–A4, B1–B3, C1, C5 ve D1–D2'yi karşılar; **eksik kalan çoğunlukla fan ve fan sürücüsü** (C3a ya da C3b) ile isteğe bağlı RGB LED olur. Aldığınız set buysa ek sipariş küçük kalır.

## 1.3.2 Maliyet özeti (sıfırdan alınsaydı)
| Senaryo | İçerik | Yaklaşık toplam (TL) |
|---|---|---|
| En az (parça parça, klon kart) | A1 klon + A3–A5 + B1–B3 + C1–C2 + C3a + D1–D2 | ≈850–1.000 |
| Başlangıç seti + eksikler | Uno Başlangıç Seti + C3a (ya da C3b) + RGB LED | ≈920–1.000 (C3b ile ≈1.200'e kadar) |
| Artı özelliklerle | Üstüne DS18B20, BH1750, aktif buzzer, kondansatörler | +≈150–250 |
| Ekipte ikinci/üçüncü kart | Her ek klon Uno | +≈380–440 / kart |

Malzemeler elde olduğu için asıl maliyet **eksik parçalarla sınırlı** ve büyük olasılıkla birkaç yüz TL'yi geçmez. **Ekonomik açıdan proje yapılabilir.** Paralel çalışma için ikinci bir kart düşünülebilir; sahte Arduino ve Wokwi bu ihtiyacı büyük ölçüde azaltıyor (1.2.6).

## 1.3.3 Eldeki setle eşleştirme
**Güncelleme (1.4.5):** set listesi gönderilmeyecek; eşleştirmeyi ekip `fizibilite/malzeme-listesi.md` kontrol listesiyle elle yapıyor. Eksikler (büyük olasılıkla fan + sürücü) bu listeye göre sipariş edilir.

## 1.3.4 Kurulacak yazılımlar ve araçlar
| Araç | Kim | Ne için | Not |
|---|---|---|---|
| Arduino IDE 2.x | Arduino kodu yazanlar | Derleme, yükleme, Serial Monitor | Alternatif: VS Code + PlatformIO (daha düzenli ama kurulumu daha zor) |
| CH340 USB sürücüsü | Klon kart kullanan herkes | Kartın COM portu olarak görünmesi | Windows çoğu zaman kendisi kurar; görünmezse üreticinin (WCH) sürücüsü |
| Python 3.11+ | Herkes | Bilgisayar uygulaması, sahte Arduino, ölçüm | `pip install pyside6 pyqtgraph pyserial numpy pytest` |
| VS Code | Herkes | Kod düzenleme | Python eklentisi |
| Git + GitHub | Herkes | Ortak kod deposu, sürüm takibi | GitHub Desktop acemi ekip için kolaylaştırır |
| Wokwi (tarayıcı ya da VS Code eklentisi) | İsteğe bağlı | Kartsız Arduino benzetimi | VS Code eklentisinin lisans koşulları kontrol edilmeli |
| Yapay zeka araçları | Herkes (Claude / ChatGPT) | Kod üretimi, açıklama, hata ayıklama | Ortak sözleşme belgesi her oturumda araca verilir (`docs/baglam-paketi.md`) |

## 1.3.5 Gereken beceriler ve öğrenme ihtiyacı (yapay zeka destekli ekip için)
Yapay zeka kodu yazabilir; ekibin **anlaması, bağlaması, doğrulaması ve anlatması** gerekir.

| Beceri | Seviye | Neden gerekli | Öğrenme yolu (tahmini süre, kişi başı) |
|---|---|---|---|
| Arduino temelleri (pin, `analogRead`, `digitalWrite`, `Serial`) | Temel | Kod okumak, sensör testleri | Setin kitapçığı + 3–4 örnek devre (≈4–6 saat) |
| `millis()` ile bloke etmeyen zamanlama | Orta | Projenin ileri düzey beklentisi | "Blink without delay" örneği + kendi denemesi (≈2 saat) |
| Breadboard ve devre okuma | Temel | Bağlantı hataları en sık sorun | Pin planıyla adım adım kurulum (≈2–3 saat) |
| Python temelleri | Temel–orta | PC uygulamasını okumak, düzeltmek | Ekipte bilen varsa hızlı (≈0–6 saat) |
| Qt (PySide6) arayüz ve sinyal/yuva | Orta | Arayüz ve iş parçacığı | Küçük örnek pencere + grafik (≈4–6 saat) |
| İş parçacığı kavramı | Orta | Sunumda en çok sorulacak konu | Yapay zekayla açıklamalı küçük deney (≈2 saat) |
| Git temel akışı (clone, commit, push, pull, branch) | Temel | Üç kişinin aynı kodda çalışması | ≈2 saat |
| Ölçüm ve basit istatistik (ortalama, ortanca, %95, histogram) | Temel | Gecikme/FPS raporu | ≈1–2 saat |

## 1.3.6 Zaman fizibilitesi (tahmin)
Teslim tarihi henüz bilinmiyor. Aşağıdaki değerler yapay zeka destekli, başlangıç seviyesindeki bir ekip için **tahmindir**; Bölüm 3.1'de iş kırılımıyla kesinleşecek.

| İş paketi | Tahmini emek (kişi-saat) |
|---|---|
| Öğrenme ve kurulum (herkes) | 15–25 (toplam) |
| Donanım kurulumu ve sensör testleri | 6–10 |
| Protokol sözleşmesi | 3–5 |
| Arduino yazılımı (ölçüm, gönderim, komut, güvenli durum) | 10–15 |
| Sahte Arduino + testler | 4–8 |
| PC uygulaması (bağlantı, okuyucu, grafikler, eşik/alarm, komut) | 15–25 |
| Ölçüm modülü + bloke eden/etmeyen karşılaştırma | 6–10 |
| Entegrasyon ve hata ayıklama | 8–15 |
| Rapor, sunum, demo hazırlığı | 10–15 |
| **Toplam** | **≈77–128 kişi-saat** |

3 kişiye bölündüğünde kişi başı ≈26–43 saat. **Güncelleme (Faz 3.1):** görev bazında hesap ≈125 kişi-saat (±%25) verdi, yani aralığın üst ucu; ayrıntı fizibilite/3-is-bolumu-fizibilitesi.md (3.1.3). İlk değerlendirme (haftada kişi başı 8–10 saatle ≈3–5 hafta) ekibin cevaplarıyla geçersiz oldu: **ekip ≈1 haftada bitirmeyi hedefliyor**, bu da kişi başı ≈42 saat, günde ≈6 saat demek (1.4.5, 3.1). Süre yetmezse kapsam "en az teslim" seviyesine çekilir (Faz 2.3).

## 1.3.7 Faz 1.3 sonucu
- **Ekonomik:** Malzemeler elde; eksik büyük olasılıkla fan + sürücü (≈120–400 TL). Sıfırdan alınsa bile toplam ≈1.000 TL civarı.
- **Kritik malzeme uyarısı:** Fan için L9110 fan modülü (en kolay) ya da 5 V fan + lojik seviye MOSFET modülü (D4184 / FR120N). **IRF520 modülü önerilmez.**
- **Zaman:** ≈77–128 kişi-saat (görev bazında ≈125). Hedef ≈1 hafta, kişi başı günde ≈6 saat (1.4.5).
- **Beceri:** Yapay zeka kod yazımını hızlandırır, ama `millis` tabanlı zamanlama, iş parçacığı ve devre bağlantısı ekipçe anlaşılmalı (sunum riski).
- **Bekleyen:** teslim biçimi (hoca tarafında belli değil). Malzeme eşleştirmesini ekip yapıyor (1.3.3).

Kaynaklar (Robotistan ürün ve kategori sayfaları, 2026-12-06 araması):
- https://www.robotistan.com/orjiginal-arduino-uno-r3-new-version · https://www.robotistan.com/uno-r3-development-board-compatible-with-arduino-with-usb-cable-usb-chip-ch340
- https://www.robotistan.com/hc-sr04-ultrasonic-distance-sensor · https://www.robotistan.com/lm35dz-sicaklik-sensoru-china · https://www.robotistan.com/lm35-eng
- https://www.robotistan.com/d4184-mosfet-control-module · https://www.robotistan.com/fr120n-mosfet-control-module · https://www.robotistan.com/irf520-mosfer-driver-module · https://www.robotistan.com/l9110-fan-and-motor-modulewith-driver
- https://www.robotistan.com/breadboard-2 · https://www.robotistan.com/5mm-transparent-rgb-common-cathode · https://www.robotistan.com/ds18b20-to92-dip-ic · https://www.robotistan.com/buzzer-modul
- https://www.robotistan.com/robotistan-uno-starter-kit-compatible-with-arduino-with-turkish-booklet · https://www.robotistan.com/bambu-lab-p1p-5v-sogutma-fani-40x40x10mm

Sonraki faz: 1.4 Risk analizi, alternatifler, sonuç ve öneri.

---

# Faz 1.4: Risk Analizi, Alternatifler, Sonuç
Durum: tamamlandı (2026-12-06).

## 1.4.1 Risk tablosu
Olasılık (O) ve etki (E): 1 = düşük, 2 = orta, 3 = yüksek. Puan = O × E. **6 ve üstü öncelikli.**

### Teknik riskler
| # | Risk | O | E | Puan | Belirti | Önlem |
|---|---|---|---|---|---|---|
| T1 | **Yapay zekanın bloke eden kod üretmesi** (`delay`, zaman aşımsız `pulseIn`, arayüz iş parçacığında seri okuma) | 3 | 3 | **9** | Arayüz takılır, veri gecikir, FPS düşer | İstemlerde açık kural; kod incelemesinde kontrol listesi; bloke eden/etmeyen ölçüm karşılaştırması bu hatayı görünür kılar |
| T2 | **Protokol uyumsuzluğu** (iki taraf farklı biçim varsayar; farklı yapay zeka araçları farklı tasarlar) | 3 | 3 | **9** | Ayrıştırma hataları, boş grafikler | Tek sözleşme belgesi; ilk hafta sahte Arduino ile sözleşme testi; değişiklik yalnız belge üzerinden |
| T3 | Yanlış bağlantı nedeniyle sensör ya da kart bozulması (ters LM35, dirençsiz LED, pinden sürülen fan) | 2 | 3 | **6** | Isınma, kartın USB'den kopması | Pin planı; güç vermeden ikinci kişinin kontrolü; multimetre; değişiklik kart USB'den çıkarılmışken |
| T4 | 2 KB belleğin taşması (`String` kullanımı, büyük tamponlar) | 2 | 3 | **6** | Rastgele yeniden başlama, bozuk mesajlar | `char[]` ve `F()`; derleyicinin bellek raporunun izlenmesi; uzun süreli (30 dk+) test |
| T5 | Entegrasyonda çıkan zamanlama hataları (yarım satır, birleşik mesajlar, taşan 64 bayt tampon) | 2 | 2 | 4 | Ara sıra bozuk değer | Satır tabanlı tamponlu ayrıştırma; sağlama; hata sayacı |
| T6 | Seri portun başka programda açık kalması (Arduino IDE'nin Serial Monitor'ü açıkken uygulama bağlanamaz ya da kod yüklenemez) | 3 | 1 | 3 | "Erişim engellendi / port meşgul" | Uygulamada anlaşılır hata mesajı; ekip kuralı: yüklemeden önce uygulamayı kapat |
| T7 | Kartın port açılınca yeniden başlaması nedeniyle ilk mesajların kaybı | 3 | 1 | 3 | Bağlanınca ilk saniyeler boş ya da bozuk | Uygulama `$H` "hazırım" mesajını bekler (1.2.2) |
| T8 | Klon kartın COM portu olarak görünmemesi (CH340 sürücüsü) | 2 | 2 | 4 | Aygıt Yöneticisi'nde bilinmeyen aygıt | Kurulum rehberine sürücü adımı |
| T9 | Sensör gürültüsü ve ortam etkisi (HC-SR04 ara sıra 0 ya da uç değer, LDR ortam ışığına bağlı) | 3 | 1 | 3 | Grafikte sıçramalar, yanlış alarm | Medyan / hareketli ortalama filtresi; alarmda histerezis ve kısa süre koşulu |
| T10 | Fanın besleme hattını bozması (gerilim düşmesi, gürültü → LM35 okuması kayar) | 2 | 2 | 4 | Fan açılınca sıcaklık "zıplar" | Kondansatör; gerekirse fan için ayrı besleme ve ortak toprak; ölçümün bu etkiyi göstermesi raporda artı |
| T11 | Arayüzün zamanla yavaşlaması (sınırsız büyüyen veri listeleri, her mesajda çizim) | 2 | 2 | 4 | Uygulama birkaç dakika sonra ağırlaşır | Halka tampon (son N saniye); zamanlayıcılı toplu çizim (1.2.4) |
| T12 | Ölçüm yönteminin hatalı olması (saat farkı, RTT/2 varsayımı, yanlış zaman damgası yeri) | 2 | 2 | 4 | Tutarsız ya da negatif gecikmeler | Yöntemin raporda açıkça yazılması; LED → LDR fiziksel ölçümüyle çapraz kontrol |

### Ekip ve süreç riskleri
| # | Risk | O | E | Puan | Önlem |
|---|---|---|---|---|---|
| S1 | **Entegrasyonun son haftaya kalması** | 3 | 3 | **9** | İlk haftanın sonunda "uçtan uca en ince dilim": sahte veri → protokol → tek bir grafik. Sonra her şey bu iskeletin üzerine eklenir |
| S2 | **Anlamadan teslim** (sunumda "bu nasıl çalışıyor" sorusuna cevap verilememesi) | 2 | 3 | **6** | Herkes kendi parçasını ve ortak mimariyi anlatabilmeli; haftalık kısa "anlat bakalım" turu |
| S3 | ~~Dersin yapay zeka kullanım politikası bilinmiyor~~ **Kapandı (1.4.5): yapay zeka kullanımı sorun değil** | — | — | — | Raporda yapay zeka kullanımını beyan etmek yine de iyi uygulama |
| S4 | Teslim süresinin kısa olması | ? | 3 | ? | Teslim tarihi öğrenilince Faz 2.3'teki "en az teslim" kapsamına göre plan |
| S5 | İş yükü dengesizliği (bir kişinin yükü sırtlaması) | 2 | 2 | 4 | Bölüm 3'te puanlı iş kırılımı ve görünür takip |
| S6 | Tek kartın paralel çalışmayı darboğaza sokması | 2 | 2 | 4 | Sahte Arduino ve Wokwi; gerekirse ikinci klon kart (≈400 TL) |
| S7 | Git bilgisizliği ve çakışmalar | 2 | 2 | 4 | Basit dal akışı; klasörlere göre sahiplik; GitHub Desktop |
| S8 | Eksik malzemenin geç gelmesi (stok, kargo) | 1 | 2 | 2 | Siparişi set eşleştirmesinden hemen sonra vermek; bu sürede kartsız ilerlemek |

**En büyük üç risk:** T1, T2, S1 (puan 9). (S3 kapandı, 1.4.5.) Üçü de aynı önlemle büyük ölçüde azalıyor: **ilk hafta ortak sözleşme + sahte Arduino + uçtan uca iskelet.**

## 1.4.2 Bütün çözüm alternatifleri
| Kriter | **A. Önerilen:** Uno + metin protokolü + Python/PySide6/pyqtgraph, iş parçacıklı | B. Basit: Uno + Python/Tkinter/matplotlib | C. Web: Uno + tarayıcı (Web Serial, JavaScript) | D. Kablosuz: ESP32 / Uno R4 WiFi + Wi-Fi |
|---|---|---|---|---|
| Görev isterlerine uyum | Tam | Tam | Tam | **Görev seri port istiyor; kapsam dışı** |
| İleri düzey beklenti (bloke etmeme + ölçüm) | Güçlü ve açıkça gösterilebilir | Zayıf: matplotlib gerçek zamanlıda yavaş, FPS düşük çıkar | Orta: async yapı var ama "iş parçacığı" göstermek zor; ölçüm tarayıcıya bağlı | — |
| Öğrenme yükü | Orta | Düşük | Orta | Yüksek |
| Yapay zeka desteği | Çok güçlü | Çok güçlü | Güçlü | Orta |
| Kartsız geliştirme | Kolay (socket://, rfc2217://) | Kolay | Zor (tarayıcı gerçek port ister) | — |
| Görsel etki | İyi (bilimsel grafik, akıcı) | Orta | Çok iyi (modern web) | — |
| Risk | Orta | Düşük ama puanı sınırlar | Orta | Yüksek |
| **Değerlendirme** | **Seçilmeli** | Yedek plan (süre çok kısa çıkarsa) | Ekipte web deneyimi güçlüyse düşünülebilir | Elendi |

## 1.4.3 Sonuç
**Proje yapılabilir.** Gerekçeler:

| Fizibilite boyutu | Sonuç | Dayanak |
|---|---|---|
| Teknik: donanım | ✅ Yapılabilir | Uno yeterli; sensör ve eyleyiciler yaygın ve basit (1.1) |
| Teknik: iletişim ve yazılım | ✅ Yapılabilir | Seri kapasite yeterli; olgun araçlar; bloke etmeyen yapı bilinen bir desen (1.2) |
| Ölçüm isteri | ✅ Yapılabilir | RTT, komut gecikmesi, FPS ek donanımsız ölçülebilir (1.2.5) |
| Ekonomik | ✅ Yapılabilir | Malzemeler elde; eksikler birkaç yüz TL (1.3) |
| Zaman | ⚠️ Koşullu | ≈125 kişi-saat; hedef ≈1 hafta, kişi başı günde ≈6 saat; sıkı ama yapılabilir (1.3.6, 1.4.5) |
| Ekip / beceri | ⚠️ Koşullu | Yapay zeka hız kazandırır; anlama ve entegrasyon disiplini şart (1.2.7, 1.4.1) |

**Başarı koşulları:**
1. İlk hafta: ortak sözleşme belgesi (protokol + kurallar), sahte Arduino ve uçtan uca en ince iskelet.
2. Bloke etmeme kuralının her istemde ve her kod incelemesinde uygulanması.
3. Herkesin kendi parçasını anlatabilecek düzeyde anlaması.
4. ~~Dersin yapay zeka politikasının öğrenilmesi.~~ Sağlandı (1.4.5): sorun değil.

## 1.4.4 Ekipten cevap bekleyen sorular
| # | Soru | Neyi etkiler |
|---|---|---|
| 1 | Teslim tarihi ve ara teslimler? | Zaman fizibilitesi, kapsam (Faz 2.3), takvim (Faz 3.3) |
| 2 | Teslimde ne isteniyor: rapor, sunum, canlı demo, kod? Değerlendirme ölçütleri? | İsterlerin önceliği (Bölüm 2) |
| 3 | Dersin yapay zeka kullanım politikası? Beyan gerekiyor mu? | Çalışma biçimi, rapor |
| 4 | Set içeriği? | Malzeme eşleştirmesi (1.3.3) |
| 5 | Ekipte kim hangi konuda daha rahat (Python, Arduino/devre, rapor/sunum)? | Adil iş bölümü (Bölüm 3) |
| 6 | Kaç kart var; herkesin kartı olacak mı? | Paralel çalışma |
| 7 | Uno R4 ya da ek sensör (nem vb.) kabul ediliyor mu, artı puan getiriyor mu? | Kapsam |

## 1.4.5 Güncelleme: ekibin cevapları (2026-12-06)
| # | Cevap | Etkisi |
|---|---|---|
| 1 | Sunum tarihi belli değil, büyük olasılıkla aralığın son haftası. **Ekip hedefi: yaklaşık 1 haftada bitirmek** ("ne kadar erken o kadar iyi") | Aşağıdaki zaman değerlendirmesi |
| 2 | Teslim ayrıntıları hoca tarafında henüz belli değil | Bölüm 2'de varsayım: canlı demo + kısa rapor + sunum |
| 3 | Yapay zeka kullanımı sorun değil | **S3 riski kapandı** |
| 4 | Robotistan "Arduino ile Uyumlu Uno Başlangıç Seti" + geçmişten kalan başka malzemeler | Eşleştirmeyi ekip elle yapacak: ayrı kontrol listesi fizibilite/malzeme-listesi.md. Fiyatlar ekip tarafından bulunacak |
| 5 | Beceri dağılımı önemli değil; önce işin ayrıntılı bölünmesi öncelikli | Bölüm 3'te iş kırılımı (3.1) ağırlıklı ve ayrıntılı |
| 6 | Kullanıcıda 1 kart var, diğerlerininki bilinmiyor | S6 (tek kart darboğazı) olasılığı arttı: sahte Arduino ilk gün yazılmalı |
| 7 | Kart setten gelen klon Uno (üzerindeki yazı "r160HCA2M" olarak okundu) | Büyük olasılıkla CH340 yongalı Uno R3 uyumlu kart. Doğrulama: kart takılınca Aygıt Yöneticisi > Bağlantı noktaları altında "USB-SERIAL CH340 (COMx)" görünmeli. R4 konusu kapandı |

**1 haftalık hedefin zaman fizibilitesi:** Tahmini emek ≈77–128 kişi-saat, yani 1 haftada kişi başı ≈26–43 saat (günde ≈4–6 saat, 7 gün). **Güncelleme (Faz 3.1):** görev bazında hesap ≈125 kişi-saat, yani kişi başı ≈42 saat, **günde ≈6 saat**. Yapılabilir ama sıkı. Bu yüzden:
- **Kademeli kapsam:** önce "en az teslim" (tüm görev isterleri, sade arayüz) ≈3–4 günde; kalan günlerde ileri düzey ölçümler, karşılaştırma deneyi, görsellik ve rapor. 1 hafta yetmezse sunuma kadar zaman payı var (yaklaşık 3 hafta).
- Öğrenme süresi (15–25 kişi-saat) yapay zekayla kısalır, ama sıfıra inmez: ilk gün kurulum + temel deneyler.
- Paralel çalışma şart: ilk gün protokol sözleşmesi ve sahte Arduino bitmeli ki üç kişi birbirini beklemesin.

---

# Bölüm 1 Özeti (ekip için kısa okuma)
- **Ne yapıyoruz:** Arduino sensör verilerini USB'den bilgisayara yolluyor; bilgisayar programı canlı grafik, eşik ve alarm gösteriyor, LED/fanı komutla kontrol ediyor; gecikme ve ekran hızı ölçülüyor.
- **Yapılabilir mi:** Evet. Teknik ve maliyet açısından rahat; zaman ve ekip disiplini koşullu.
- **Önerilen teknoloji:** Arduino C++ (`millis` tabanlı, `delay` yok) · metin satırı protokolü (sıra no + sağlama + onay) · Python + PySide6 + pyqtgraph + pySerial · ayrı okuyucu iş parçacığı + zamanlayıcıyla çizim.
- **Önerilen donanım:** Uno, LM35, LDR (2 adet), HC-SR04, LED/RGB LED, fan (L9110 modülü ya da 5 V fan + D4184/FR120N). IRF520 almayın.
- **En büyük riskler:** yapay zekanın bloke eden kod yazması, ekip içi protokol uyumsuzluğu, entegrasyonun sona kalması.
- **Hedef ve takvim:** ekip ≈1 haftada bitirmeyi hedefliyor (günde kişi başı ≈6 saat; görev bazında ≈125 kişi-saat); sunum büyük olasılıkla aralığın son haftası. Önce "en az teslim", sonra ileri düzey (1.4.5).
- **İlk gün yapılacaklar:** sözleşme belgesi (protokol), sahte Arduino, kurulumlar; ardından uçtan uca iskelet. Dersin yapay zeka politikası sorun değil.
- **Malzeme kontrol listesi:** fizibilite/malzeme-listesi.md
- **Ayrıntılar:** Faz 1.1 (donanım), 1.2 (iletişim, yazılım, ölçüm), 1.3 (malzeme, zaman), 1.4 (risk, sonuç).

Sonraki bölüm: Bölüm 2, isterlerin fizibilitesi (fizibilite/2-isterler-fizibilitesi.md).
