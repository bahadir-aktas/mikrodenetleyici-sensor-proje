# Gerçek Zamanlı Sensör İzleme ve Kontrol Paneli

Arduino Uno'ya bağlı sıcaklık, ışık ve mesafe sensörlerinin değerlerini USB kablosuyla bilgisayara gönderen ve bilgisayarda canlı grafiklerle gösteren bir proje. Kullanıcı bilgisayardan eşik değerleri girer, eşik aşılınca alarm görür ve Arduino'ya bağlı LED ile fanı programdan yönetir. Programda veri okuma ile ekran çizimi birbirini bekletmez. İletişim gecikmesi ve ekran yenileme hızı ölçülür.

Üç kişilik bir ders projesi. Kodun büyük kısmı yapay zeka araçlarıyla (Claude, ChatGPT) yazılıyor. Ortak kurallar bu depodaki belgelerde.

**Durum (2026-12-24):** Bilgisayar programı ve Arduino kodu bitti. Sensörler, LED, fan, alarm ve bağlantı kopması gerçek kartla denendi ve çalışıyor. Sırada devrenin büyük breadboard'da daha düzenli biçimde yeniden kurulması, buzzer ile RGB LED'in kartta denenmesi ve gerçek kartla ölçümler var; en sonda rapor ve sunum. Kalan işlerin listesi: [is-plani.md](is-plani.md) "Kalan işler".

**Neler yapıyor?**
- Üç sensörü canlı grafikle gösterir; saniyede 10–100 mesaj seçilebilir.
- Eşik aşılınca ekranda alarm verir. İstenirse buzzer öter, RGB LED kırmızıya döner. Alarm onaylanınca ses susar.
- LED ve fanı elle (sürüklerken canlı) ya da otomatik kuralla yönetir. Otomatik kuralı Arduino'nun kendisi uygular.
- Sensör arızasını, bozuk ve kayıp mesajı, bağlantı kopmasını gösterir; kablo geri takılınca kendiliğinden bağlanır.
- Gecikmeyi, komut onay süresini ve ekran hızını ölçer; sonuçları ve sensör verisini CSV dosyasına kaydeder.

---

## Yeni misin? Buradan başla
👉 **[docs/ilk-adimlar.md](docs/ilk-adimlar.md)**: Projeyi 5 dakikada anlatır, neye ihtiyacın olduğunu söyler, kurulumu adım adım gösterir. Kendi işine gerekmeyen bölümleri atlayabilirsin.

## Aradığın bilgi nerede?
| Arıyorsan | Dosya |
|---|---|
| Projenin özü, kurulum, ilk gün | [docs/ilk-adimlar.md](docs/ilk-adimlar.md) |
| Tek sayfalık görsel özet: sistem şeması, malzemeler, yapılacak işler (sunumda da kullanılabilir) | [docs/proje-ozeti.html](docs/proje-ozeti.html) (GitHub bunu kod olarak gösterir; indirip tarayıcıda açın) |
| Arduino ile bilgisayarın mesaj kuralları | [docs/protokol.md](docs/protokol.md) |
| Devreyi kurma: pinler, breadboard yerleşimi, güç öncesi kontrol | [docs/pin-plani.md](docs/pin-plani.md) |
| Fan neden pille besleniyor: ölçümler ve karar | [docs/fan-besleme-sorunu.md](docs/fan-besleme-sorunu.md) |
| Parçaları tek tek denemek için küçük Arduino programları | [arduino/parca_testleri/](arduino/parca_testleri/) |
| Sunumdaki 5 dakikalık canlı gösterimin akışı | [docs/demo-senaryosu.md](docs/demo-senaryosu.md) |
| Teknik kararlar, pin planı, klasör ve dosya adları, kod kuralları, yapay zekaya verilecek metin | [docs/baglam-paketi.md](docs/baglam-paketi.md) |
| Aşamalar, sıra, ekip çalışma kuralları, teslim öncesi kontrol | [is-plani.md](is-plani.md) |
| Malzeme kontrol listesi | [fizibilite/malzeme-listesi.md](fizibilite/malzeme-listesi.md) |
| Görev metni (hocanın verdiği) | [proje-tanimi.md](proje-tanimi.md) |
| Ayrıntılı arka plan: donanım, isterler ve kabul testleri, görev listesi ve saatler | [fizibilite/](fizibilite/) (1, 2, 3 numaralı belgeler) |

## Klasör yapısı
```
arduino/          Arduino kodu (sensor_panel)
pc/               Bilgisayar programı (Python) ve testleri
sahte_arduino/    Kart yokken onun yerine geçen Python programı
sanal_arduino/    Gerçek Arduino kodunu bilgisayarda çalıştıran sanal Uno (testler için)
tools/            Derleme ve ölçüm araçları
docs/             Protokol, bağlam paketi, ilk adımlar, pin planı
fizibilite/       Planlama aşamasının ayrıntılı belgeleri
```
Dosya adlarının tam listesi: [docs/baglam-paketi.md](docs/baglam-paketi.md) bölüm 4.

## Programı çalıştırma
Komutlar Windows içindir ve depo kök klasöründe, komut isteminde (cmd) çalıştırılır. Depoyu indirmek için GitHub sayfasında **Code → Download ZIP** yeter; ZIP'i bir klasöre çıkar ve komut istemini o klasörde aç.

**1. Kurulum (bir kez).** Python 3.12 gerekir ([python.org](https://www.python.org/downloads/)).
```
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r pc\requirements.txt
```
Paketler yalnız proje içindeki `.venv` klasörüne kurulur. Kaldırmak için o klasörü silmek yeter.

**2. Kart olmadan: sahte Arduino ile.** Sahte Arduino, kartın yerine geçen ve aynı mesajları gönderen bir Python programıdır. İki ayrı komut penceresi açılır:
```
.venv\Scripts\python sahte_arduino\sahte_arduino.py
.venv\Scripts\python pc\main.py --port socket://127.0.0.1:7777
```
Pencerede grafikler akmaya başlar. Sahte Arduino Ctrl+C ile durur. Eşik ve hata durumlarını görmek için ilk komuta senaryo eklenebilir: `--senaryo esik`, `sensor_hatasi`, `bozuk`, `onaysiz`, `kopma`.

**3. Gerçek kartla.** Önce devre kurulur: [docs/pin-plani.md](docs/pin-plani.md). Fan ayrı pille beslenir; açarken önce pil, sonra USB takılır. Arduino IDE'de *File → Open* ile `arduino/sensor_panel/sensor_panel.ino` dosyasını aç, *Tools → Board → Arduino Uno* ve *Tools → Port* seçimlerini yapıp karta yükle. Ek kütüphane gerekmez. Ardından Arduino IDE'yi ya da Serial Monitor'ü kapat, çünkü port aynı anda yalnız bir programda açık olabilir:
```
.venv\Scripts\python pc\main.py
```
Pencerede kartın portunu (ör. `COM3`) seçip **Bağlan**'a bas. Kartı pencere açıldıktan sonra taktıysan önce **Yenile**'ye bas.

Komut yazmadan açmak için masaüstünde bir kısayol oluşturulabilir. Hedef: depo klasöründeki `.venv\Scripts\pythonw.exe` (tam yoluyla), ardından bir boşluk ve `pc\main.py`. "Başlama yeri" depo klasörü olmalı.

**4. Testler.**
```
.venv\Scripts\python -m pytest pc\tests sahte_arduino\tests -k "not sanal"
```
Bu komut yalnız Python ile çalışan testleri seçer; yaklaşık 3 dakika sürer. Tüm testler (`.venv\Scripts\python -m pytest`) Arduino kodunu bilgisayarda çalışan sanal bir Uno üzerinde de dener. Bunun için ayrıca [Node.js](https://nodejs.org/) ve [arduino-cli](https://arduino.github.io/arduino-cli/) gerekir. Kurulum: `winget install ArduinoSA.CLI`, ardından `arduino-cli core install arduino:avr` ve `sanal_arduino` klasöründe `npm install`.

**5. Ölçüm araçları** (`tools/`; sonuçlar `olcumler/` klasörüne yazılır):
| Araç | Ne ölçer |
|---|---|
| `tools\karsilastirma.py` | Ayrı okuyucu iş parçacığı ile bloke okumanın karşılaştırması (FPS, gecikme) |
| `tools\hiz_serisi.py` | 10, 20, 50 ve 100 Hz'te gelen mesaj hızı |
| `tools\dayaniklilik.py` | 30 dakikalık kesintisiz çalışma (ekran hızı, bellek, kayıp mesaj) |

İlk iki araçta `--kaynak sahte` (varsayılan) ya da `--kaynak sanal` seçilir. Dayanıklılık aracı yalnız sahte Arduino ile çalışır. Tüm seçenekler `--help` ile görülür. Örnek: `.venv\Scripts\python tools\karsilastirma.py`

## Birlikte çalışırken
- **Mesaj kurallarının tek kaynağı protokol belgesi.** Bir şey değişecekse önce belge değişir, ekibe haber verilir, sonra kod.
- Herkes kendi işi için ayrı bir dal (branch) açar, bitince birleştirme isteği (pull request) gönderir. Başka biri bakıp onaylar.
- Kayıt (commit) mesajında görev ve ister kimliği yazılır: `G19 / ARD-07: mesafe sensörüne zaman aşımı eklendi`
- Ayrıntı: [is-plani.md](is-plani.md) bölüm 5.
