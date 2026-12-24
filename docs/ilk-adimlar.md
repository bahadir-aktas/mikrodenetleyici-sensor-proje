# İlk Adımlar

Bu belge projeye yeni katılan ve henüz hiçbir şey bilmeyen biri için yazıldı. Okuması 10 dakika, kurulum işine göre 0,5–1,5 saat sürer.

**Zorunlu bir sıra yok.** Her bölümün başında kimin için olduğu yazıyor; işine yaramayan bölümü atla.

> **Güncel durum (2026-12-24):** Bilgisayar programı, Arduino kodu ve sahte Arduino yazıldı ve testli; temel işlevler gerçek kartla da denendi. Geliştirme tek kişiyle yürüdü. Programı çalıştırmanın en kısa yolu [README](../README.md) "Programı çalıştırma" bölümü. Bu belge kurulumu ve projeyi tanımayı anlatır.

---

## 1. Proje 5 dakikada

### Ne yapıyoruz?
Bir Arduino kartına üç sensör bağlıyoruz: **sıcaklık** (LM35), **ışık** (LDR) ve **mesafe** (HC-SR04, ses dalgasıyla ölçer). Arduino bu değerleri USB kablosuyla saniyede 20 kez bilgisayara gönderiyor. Bilgisayardaki Python programı:
- değerleri **canlı grafiklerle** gösterir,
- kullanıcının girdiği **eşik** aşılınca **alarm** verir (ör. "sıcaklık 35 °C'yi geçti"),
- sensör bozulursa ya da bağlantı koparsa **hatayı** gösterir,
- kullanıcının düğmeleriyle Arduino'ya **komut** gönderir: LED'i yak, fanı çalıştır.

### Nasıl çalışıyor?
```mermaid
flowchart LR
    S["Sensörler<br/>sıcaklık · ışık · mesafe"] --> A["Arduino Uno"]
    A -- "veri mesajları<br/>(saniyede 20)" --> P["Bilgisayar programı<br/>(Python)"]
    P -- "komutlar<br/>(LED, fan, ayar)" --> A
    A --> E["LED ve fan"]
    P --> U["Ekran: grafikler,<br/>alarm, ölçümler"]
```
Arduino ile program birbirine kısa yazı satırları gönderir. Bu satırların kuralları [protokol.md](protokol.md) belgesinde. İki taraf da bu kurallara birebir uyduğu için farklı kişilerin yazdığı parçalar birbirini anlar.

### Hocanın istediği
Görev metni: [proje-tanimi.md](../proje-tanimi.md). Kısaca:
1. Arduino verileri seri port (USB) üzerinden bilgisayara gönderir.
2. Program sensör değerlerini anlık gösterir.
3. Kullanıcı eşik değerleri belirleyebilir.
4. Bilgisayardan gönderilen komutları Arduino uygular.
5. Alarm ve hata durumları ekranda görünür.

**İleri düzey beklenti:** Veri okuma ile ekran çizimi birbirini **bloke etmemeli**, yani biri yavaşlayınca öbürü donmamalı. Bunu programda iki ayrı "işçi" ile sağlıyoruz: biri yalnız Arduino'yu dinler, öbürü ekranı çizer. Ayrıca iletişim **gecikmesi** ve ekranın saniyede kaç kez yenilendiği (**FPS**) ölçülecek.

### Nerede kaldık?
Kod bitti: görevin bütün maddeleri, ölçümler ve ileri düzey kısım. Sensörler, LED, fan, alarm ve bağlantı kopması gerçek kartla denendi. Sırada devrenin büyük breadboard'da yeniden kurulması, buzzer ile RGB LED'in kartta denenmesi ve gerçek kartla ölçümler, en sonda rapor ve sunum var. Aşamalar ve kalan işler: [is-plani.md](../is-plani.md) bölüm 3.

---

## 2. Neye ihtiyacın var?
Herkes her şeyi kurmak zorunda değil. Kart tek olduğu için kartla çalışmayan biri Arduino araçlarını hiç kurmayabilir. Onun yerine **sahte Arduino** kullanır: bilgisayarda çalışan ve gerçek kart gibi veri gönderen küçük bir program.

| Ne için | Gerekenler | Kurulum bölümü |
|---|---|---|
| **Herkes** | GitHub hesabı, depoyu bilgisayara indirmek, belgelere göz atmak | 3.1 |
| Bilgisayar programını ya da sahte Arduino'yu çalıştırmak, değiştirmek | + Python ve paketler, VS Code. *Kart gerekmez* | 3.2 |
| Arduino kodunu karta yüklemek ya da devre kurmak | + Arduino IDE, CH340 sürücüsü, malzemeler | 3.3 |
| Yalnız rapor, sunum ya da ölçüm sonuçlarını yorumlamak | Yalnız "Herkes" satırı. Programı denemek istersen 3.2 | 3.1 |

Malzeme kontrol listesi: [malzeme-listesi.md](../fizibilite/malzeme-listesi.md).

---

## 3. Kurulum
Her adımın sonunda **"Doğru mu?"** satırı var: o satırdaki sonucu görüyorsan adım tamam demektir.

### 3.1 Herkes: GitHub ve depo
1. [github.com](https://github.com) üzerinde hesap aç (varsa geç). Kullanıcı adını ekibe söyle; depoya eklenmen gerekiyor.
2. Depoyu bilgisayarına indir. En kolay yol **GitHub Desktop**: kur, hesabınla gir, *File → Clone repository* ile ekibin deposunu seç.
   Komut satırını seviyorsan: Git'i kur, sonra `git clone https://github.com/bahadir-aktas/mikrodenetleyici-sensor-proje.git`.
   Depo adresi: https://github.com/bahadir-aktas/mikrodenetleyici-sensor-proje (açık depo; okumak için üye olmak gerekmez, değişiklik göndermek için davet gerekir).

**Doğru mu?** Bilgisayarında proje klasörü var ve içinde `README.md` ile `docs` klasörü görünüyor.

### 3.2 Bilgisayar programı için: Python ve VS Code
1. [python.org](https://www.python.org/downloads/) adresinden **Python 3.12** kur. Kurulumun ilk ekranında **"Add python.exe to PATH"** kutusunu işaretle.
2. Komut istemini (Windows'ta "cmd") aç, proje klasörüne geç ve paketleri kur:
   ```
   py -3.12 -m venv .venv
   .venv\Scripts\python -m pip install -r pc\requirements.txt
   ```
   İlk satır proje içinde `.venv` adlı ayrı bir Python ortamı açar. Paketler yalnız oraya kurulur, bilgisayarın geri kalanı etkilenmez. Paket sürümleri `pc/requirements.txt` dosyasında sabittir. Herkes aynı sürümü kurar.
3. [VS Code](https://code.visualstudio.com/) kur, içinden **Python** eklentisini (Microsoft) ekle.

**Doğru mu?** Komut isteminde, proje klasöründe şunu çalıştır:
```
.venv\Scripts\python -c "import PySide6, pyqtgraph, serial, numpy; print('tamam')"
```
Ekranda `tamam` yazıyorsa kurulum bitti. Programı sahte Arduino ile açmak için: [README](../README.md) "Programı çalıştırma" bölümü 2.

### 3.3 Arduino kartıyla çalışmak için: Arduino IDE ve sürücü
1. [Arduino IDE 2.x](https://www.arduino.cc/en/software) kur.
2. Kartı USB kablosuyla bilgisayara tak. Windows çoğu zaman sürücüyü kendisi kurar. Kart görünmezse **CH340 sürücüsünü** kur (kartın üzerindeki USB yongası bu; üreticisi WCH).
3. Arduino IDE'de: *Tools → Board → Arduino AVR Boards → Arduino Uno*, *Tools → Port →* kartın COM portu.

**Doğru mu?** Aygıt Yöneticisi'nde, *Bağlantı noktaları (COM ve LPT)* altında **"USB-SERIAL CH340 (COMx)"** görünüyor. Arduino IDE'de *File → Examples → 01.Basics → Blink* örneğini yükleyince kartın üstündeki küçük LED yanıp sönüyor.

4. Projenin Arduino kodu `arduino/sensor_panel/` klasöründe. Arduino IDE'de *File → Open* ile `sensor_panel.ino` dosyasını aç ve karta yükle. Ek kütüphane indirmek gerekmez. Devre kurulumu adım adım: [pin-plani.md](pin-plani.md).

> [!WARNING]
> **Kartı korumak için:** Devreyi değiştirirken USB kablosunu ve fanın pilini çıkar. Fan **asla** doğrudan Arduino pinine bağlanmaz; araya modül girer ve modül kendi pilinden beslenir. Pilin +'sı kartın 5V'una **asla** bağlanmaz. D0 ve D1 pinleri boş kalır, çünkü USB bağlantısını bunlar taşır. Güç vermeden önce [pin-plani.md](pin-plani.md) bölüm 4'teki kontrol listesini işaretle. Bir parça ısınırsa hemen USB'yi çek ve pili ayır.

---

## 4. İlk gün
**Herkesin okuması önerilenler** (sırası sana kalmış):
- [protokol.md](protokol.md): 0–5. ve 9. bölümler (kod yazacaksan tamamı). Başında isteğe bağlı bir "okudum" kutusu var.
- [baglam-paketi.md](baglam-paketi.md): 0. bölüm (yapay zekayla nasıl çalışılacağı). Bunda da aynı kutu var.
- [is-plani.md](../is-plani.md): 3. bölüm (aşamalar ve durumları) ve 5. bölüm (çalışma kuralları).

**Projeyi tanımak için ilk işler:**
- Programı sahte Arduino ile çalıştırıp her paneli denemek ([README](../README.md) "Programı çalıştırma"). Sahte Arduino'nun `--senaryo` seçenekleri alarm, sensör hatası ve kopma durumlarını gösterir.
- Sunumdaki gösterimin akışını okumak: [demo-senaryosu.md](demo-senaryosu.md). Sunumda her şey sorulabileceği için sistemin tamamını bilmek işe yarar.
- Devre kurulacaksa: [pin-plani.md](pin-plani.md).

---

## 5. Yapay zekayla çalışma (Claude / ChatGPT)
1. ChatGPT'de ya da Claude'da bir **Proje** aç ve [baglam-paketi.md](baglam-paketi.md) ile [protokol.md](protokol.md) dosyalarını bir kez yükle. Sonra her iş için o projede yeni sohbet aç. (Proje özelliği yoksa iki dosyayı sohbetin başına yapıştır.)
2. Bağlam paketinin 8. bölümündeki **istem şablonunu** kendi işine göre doldurup gönder.
3. Gelen kodu bağlam paketinin 6. bölümündeki **kontrol listesiyle** kontrol et ve kabul testini kendin yap. Anlamadığın satırı açıklattır; sunumda soru gelebilir.

Bu adımların amacı, üç farklı sohbette yazılan kodun aynı kurallara uyması ve birleştirilebilmesi.

---

## 6. Takılırsan
| Sorun | Olası neden ve çözüm |
|---|---|
| Kart COM portu olarak görünmüyor | Kablo yalnız şarj kablosu olabilir, veri taşıyan bir kablo dene. CH340 sürücüsünü kur. Başka bir USB girişi dene |
| "Port meşgul", "Access denied" ya da kod yüklenmiyor | Port aynı anda tek programda açık olabilir: Serial Monitor'ü ve bizim programı kapat, sonra tekrar dene |
| Kod yüklenmiyor, port doğru | D0/D1 pinlerine bir şey takılı mı bak. *Tools → Board* ayarının "Arduino Uno" olduğunu kontrol et |
| Serial Monitor'de anlamsız karakterler | Hız ayarı 115200 değil. Serial Monitor'ün sağ alt köşesinden 115200 seç |
| `pip` ya da `python` bulunamadı | Python kurulurken "Add python.exe to PATH" işaretlenmemiş olabilir. Python'u yeniden kurup kutuyu işaretle |
| Testlerin bir kısmı "avr8js" ya da "node" hatası veriyor | Bu testler sanal Arduino ister (Node.js + arduino-cli). Yalnız Python testleri için README'deki `-k "not sanal"` komutunu kullan |
| Fan açılınca sıcaklık birden yükseliyor ya da bağlantı kopuyor | Fan kartın 5V'undan besleniyordur. Fanı ayrı pille besle: [pin-plani.md](pin-plani.md) bölüm 2 |
| Bir parça ısınıyor | Hemen USB'yi çek ve pili ayır. LM35 ters bağlanmış olabilir; bacak sırası [baglam-paketi.md](baglam-paketi.md) bölüm 3'te |

Burada olmayan bir sorun çözüldüyse bu tabloya ekleyin; bir sonraki kişi aynı yerde takılmasın.
