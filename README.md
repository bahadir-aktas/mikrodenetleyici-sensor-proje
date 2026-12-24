# Gerçek Zamanlı Sensör İzleme ve Kontrol Paneli

Arduino Uno'ya bağlı sıcaklık, ışık ve mesafe sensörlerini bilgisayarda canlı grafiklerle gösteren, eşik aşılınca alarm veren ve karttaki LED ile fanı bilgisayardan yöneten bir sistem. Arduino kodu C++, bilgisayar programı Python (PySide6) ile yazıldı.

Üç kişilik bir ders projesi: yazılımı [Bahadır](https://github.com/bahadir-aktas) geliştirdi, devre ekipçe kuruluyor. Kodun büyük kısmı yapay zekâ araçlarıyla yazıldı.

![Panel: solda sensör değerleri, ortada son 60 saniyenin grafikleri, sağda alarm eşikleri, komutlar ve hatalar. Sıcaklık 30 °C eşiğini aştığı için alarm veriyor](docs/gorseller/panel.png)

*Panel, kartın yerine geçen sahte Arduino ile çalışırken. Sıcaklık 30 °C eşiğini aşmış, alarm onay bekliyor.*

## Neler yapıyor?

- **Canlı izleme:** Üç sensörün son 60 saniyesini çizer. Kart saniyede 10 ile 100 arasında mesaj gönderebilir.
- **Alarm:** Her sensöre alt ve üst eşik girilir. Eşik aşılınca ekranda uyarı çıkar ve RGB LED kırmızıya döner; istenirse buzzer da öter.
- **Kontrol:** LED ve fan elle ya da otomatik yönetilir. Otomatik kuralı (ör. 30 °C'de fanı aç, 28 °C'de kapat) Arduino'nun kendisi uygular.
- **Hata gösterimi:** Çıkan sensör kablosu, bozuk ya da kayıp mesaj ve kopan bağlantı ekranda görünür. USB kablosu geri takılınca program kendiliğinden bağlanır.
- **Ölçüm ve kayıt:** İletişim gecikmesini ve ekran hızını ölçer; ölçümleri ve sensör verisini CSV dosyasına kaydeder.

## Nasıl çalışır?

1. **Arduino** sensörleri okur ve değerleri USB üzerinden kısa metin satırları olarak gönderir. Mesafe sensörünün yankısını beklerken bile gelen komutları kaçırmaz.
2. **Mesajlar** sıra numarası ve doğrulama kodu taşır. Bozulan satır atılır, kaybolan mesaj sayılır, her komuta onay gelir. Kurallar: [docs/protokol.md](docs/protokol.md).
3. **Bilgisayar programı** veriyi ayrı bir iş parçacığında okur, ekranı ayrı çizer. Biri yavaşlayınca öbürü donmaz.
4. **Güvenli durum:** Bilgisayardan 3 saniye haber gelmezse Arduino, elle yönetim modunda fanı ve LED'i kapatır.

## Okuma ile çizimi ayırmak ne kazandırıyor?

Aynı program iki biçimde 60'ar saniye çalıştırıldı: okuma ayrı iş parçacığındayken ve ekranı çizen iş parçacığı her satırı bekleyerek okurken. İkinci biçim yalnız bu karşılaştırma için, bilerek böyle yazıldı.

| | Ayrı okuma (kullanılan) | Aynı yerde okuma |
|---|---|---|
| Ekran hızı (ortanca) | 30 kare/sn | 16 kare/sn |
| Arayüzün tepki gecikmesi (ölçümlerin %95'i bunun altında) | 7 ms | 90 ms |

Ölçüm sahte Arduino ile, saniyede 20 mesajla yapıldı; gerçek kartla tekrarlanacak.

## Kart olmadan geliştirme ve test

- **Sahte Arduino:** Kartla aynı mesajları gönderen bir Python programı. Eşik aşımı, sensör arızası, bozuk mesaj ve kopma gibi durumları da canlandırır.
- **Sanal Arduino:** Karta yüklenecek kodun derlenmiş hâlini bilgisayarda çalıştıran bir Uno benzetimi ([avr8js](https://github.com/wokwi/avr8js)). Arduino kodu kart takılmadan bununla test edilir.

## Durum (24 Aralık 2026)

- **Gerçek kartla denendi:** üç sensör, LED ve fan komutları, sıcaklık alarmı, sensör kablosunun çıkması, USB'nin çekilip takılması.
- **Yazıldı, gerçek kartla henüz denenmedi:** buzzer, RGB LED ve fanın otomatik modda kendiliğinden kapanması.
- **Sırada:** devrenin büyük breadboard'da yeniden kurulması ve ölçümlerin gerçek kartla yapılması. Liste: [is-plani.md](is-plani.md), "Kalan işler".

## Programı çalıştırma

Komutlar Windows içindir ve depo klasöründe, komut isteminde (cmd) çalıştırılır.

**1. Kurulum (bir kez).** [Python 3.12](https://www.python.org/downloads/) gerekir. Paketler yalnız proje içindeki `.venv` klasörüne kurulur.
```
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r pc\requirements.txt
```

**2. Kart olmadan.** İki ayrı komut penceresinde:
```
.venv\Scripts\python sahte_arduino\sahte_arduino.py
.venv\Scripts\python pc\main.py --port socket://127.0.0.1:7777
```
Alarmı ve hataları görmek için ilk komutun sonuna bir senaryo eklenebilir: `--senaryo esik`, `sensor_hatasi`, `bozuk`, `onaysiz` ya da `kopma`. `esik` sıcaklığı 35 °C'ye çıkarır; alarm için panelde sıcaklığa daha düşük bir üst eşik girilir.

**3. Gerçek kartla.**
1. Devreyi [docs/pin-plani.md](docs/pin-plani.md) belgesine göre kur. Fan ayrı pille beslenir; önce pil, sonra USB takılır.
2. Arduino IDE'de `arduino/sensor_panel/sensor_panel.ino` dosyasını aç, kart olarak **Arduino Uno**'yu ve portu seçip yükle. Ek kütüphane gerekmez.
3. Arduino IDE'yi kapat (port aynı anda tek programda açık olabilir), programı başlat, portu seçip **Bağlan**'a bas:
```
.venv\Scripts\python pc\main.py
```

**4. Testler.**
```
.venv\Scripts\python -m pytest pc\tests sahte_arduino\tests -k "not sanal"
```
Bu komut yalnız Python isteyen testleri çalıştırır, birkaç dakika sürer. Bütün testler için (`.venv\Scripts\python -m pytest`) sanal Arduino da gerekir: [Node.js](https://nodejs.org/) ve [arduino-cli](https://arduino.github.io/arduino-cli/) kurulur, `arduino-cli core install arduino:avr` ve `sanal_arduino` klasöründe `npm install` çalıştırılır.

**5. Ölçüm araçları.** `tools\karsilastirma.py` (yukarıdaki karşılaştırma), `tools\hiz_serisi.py` (saniyede 10–100 mesaj) ve `tools\dayaniklilik.py` (30 dakikalık çalışma). Seçenekler `--help` ile görülür, sonuçlar `olcumler/` klasörüne yazılır.

## Klasörler ve belgeler

| Yer | İçinde ne var |
|---|---|
| [arduino/](arduino/) | Arduino kodu ve parçaları tek tek deneyen küçük programlar |
| [pc/](pc/) | Bilgisayar programı ve testleri |
| [sahte_arduino/](sahte_arduino/), [sanal_arduino/](sanal_arduino/) | Kartın yerine geçen program ve Uno benzetimi |
| [tools/](tools/) | Derleme ve ölçüm araçları |
| [docs/ilk-adimlar.md](docs/ilk-adimlar.md) | Projeye yeni başlayan için adım adım anlatım |
| [docs/pin-plani.md](docs/pin-plani.md) | Pinler, bağlantı şeması, güç vermeden önceki kontroller |
| [docs/fan-besleme-sorunu.md](docs/fan-besleme-sorunu.md) | Fanın sıcaklık ölçümünü bozması ve pille çözülmesi |
| [docs/baglam-paketi.md](docs/baglam-paketi.md) | Teknik kararlar ve kod kuralları |
| [docs/demo-senaryosu.md](docs/demo-senaryosu.md) | 5 dakikalık canlı gösterimin akışı |
| [is-plani.md](is-plani.md), [fizibilite/](fizibilite/), [proje-tanimi.md](proje-tanimi.md) | İş planı, planlama belgeleri ve görev metni |
