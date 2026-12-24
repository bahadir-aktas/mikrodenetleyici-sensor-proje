# Ortak Yapay Zeka Bağlam Paketi — v1
Durum: **geçerli (2026-12-06).** Okuyunca isterseniz işaretleyin (zorunlu değil): ☐ Kişi 1 · ☐ Kişi 2 · ☐ Kişi 3. Katılmadığınız bir kural varsa ekibe söyleyin; değişiklik önce bu belgeye yazılır.
(İş planındaki karşılığı: görev G04)

---

## 0. Bu dosya ne işe yarar? (ekip için)
Üçümüz kodu farklı yapay zeka araçlarıyla yazdıracağız (Claude ve ChatGPT). Her araç kendi bildiği gibi tasarlarsa dosya adları, değişken adları ve mesaj biçimleri birbirini tutmaz, parçalar birleşmez. Bu dosya araçlara **hepimizin aynı kararları** verdiğinden emin olmak için var.

**Nasıl kullanılır (önerilen yol: "Proje" özelliği):**
1. ChatGPT'de ya da Claude'da bir **Proje** açın (ikisinde de "Projects" adıyla var) ve bu dosya ile **`docs/protokol.md`** dosyasını projeye **bir kez yükleyin**. Projenin talimat kutusuna şunu yazın: "Bu projedeki iki dosyanın kurallarına birebir uy."
2. Her görev için o projenin içinde **yeni bir sohbet** açın; dosyalar her sohbette otomatik kullanılır, yeniden yapıştırmak gerekmez.
3. En alttaki **istem şablonunu** (bölüm 8) kendi görevinize göre doldurup gönderin. Doldurulmuş bir örnek de orada.
4. Gelen kodu **kontrol listesiyle** (bölüm 6) kontrol edin ve kabul testini kendiniz yapın.
5. Sohbet çok uzarsa ya da araç kurallardan sapmaya başlarsa projede yeni sohbet açın.
6. **Bu iki dosya değişince** projedeki eski kopyayı silip yenisini yükleyin; araç ne yüklüyse onu kullanır.

Proje özelliği yoksa: yeni sohbet açın, önce bu dosyanın tamamını, sonra `docs/protokol.md` dosyasının tamamını yapıştırın, sonra 3. adımdan devam edin.

**Bu dosyadaki kararlar ekipçe değiştirilir.** Değişiklik gerekiyorsa önce bu dosya güncellenir (en alttaki değişiklik kaydına yazılır), herkese haber verilir.

> Aşağıdaki bölümler yapay zeka aracı için yazıldı ama ekip de okumalı. Terimlerin sade açıklamaları parantez içinde ya da tabloların "sade açıklama" sütununda.

---

## 1. Proje
Üç kişilik öğrenci projesi: **Gerçek Zamanlı Sensör İzleme ve Kontrol Paneli.**
Arduino Uno (CH340 yongalı uyumlu kart) sıcaklık (LM35), ışık (LDR) ve mesafe (HC-SR04) ölçer ve değerleri USB seri porttan saniyede 20 kez bilgisayara yollar. Bilgisayardaki Python programı değerleri canlı grafiklerle gösterir, kullanıcının girdiği eşikler aşılınca alarm verir, hataları gösterir ve kullanıcının komutlarıyla LED'i ve fanı kontrol eder.
**İleri düzey beklenti:** Veri alma ile arayüz güncelleme birbirini **bloke etmemeli** (biri yavaşlayınca öbürü donmamalı). İletişim gecikmesi ve arayüz güncelleme hızı **ölçülmeli**.

## 2. Kesinleşmiş teknik kararlar
Bu kararlar ekipçe alındı; kod bunlara uymalı.

| Konu | Karar | Sade açıklama |
|---|---|---|
| Arduino dili | Arduino C++ (Arduino IDE 2.x) | Arduino'nun standart dili ve programı |
| Bilgisayar dili ve kütüphaneler | Python 3.11+, **PySide6** (Qt), **pyqtgraph**, **pySerial**, numpy; testler için pytest | PySide6 pencereyi, pyqtgraph canlı grafikleri, pySerial seri port bağlantısını sağlar |
| Seri hız | 115200 baud | Bağlantı hızı; iki tarafta aynı |
| Mesaj kuralları | `docs/protokol.md` | Bu belgeyle birlikte verilir; birebir uyulur |
| Veri hızı | Varsayılan saniyede 20 mesaj (`RATE` komutuyla 1–100) | |
| Hız hedefleri | Değişiklik ekrana ≤ 100 ms'de yansır · ekran ≥ 25 FPS · olay döngüsü gecikmesi ≤ 50 ms · komut onayı ≤ 100 ms (500 ms'de gelmezse uyarı) | FPS: ekranın saniyede kaç kez yenilendiği. Olay döngüsü gecikmesi: programın tıklamalara ne kadar geç tepki verdiği |
| Okuma yapısı | **QThread** içinde pySerial ile, zaman aşımlı okuma döngüsü; okunan veri **Qt sinyaliyle** ana iş parçacığına gönderilir | Programda iki "işçi" var: biri yalnız Arduino'yu dinler (QThread), öbürü ekranı çizer. Dinleyen, ekrana kendisi dokunmaz; veriyi "sinyal" ile ekran tarafına iletir |
| Çizim | Ana iş parçacığında **QTimer** (≈30 Hz) birikmiş veriyi toplu çizer; her mesajda ayrı çizim yapılmaz | Ekran saniyede ≈30 kez, o ana kadar gelen tüm veriyle bir kerede güncellenir |
| Veri saklama (bellekte) | numpy **halka tampon**, son 60 sn | Sabit boyutlu liste: yeni veri gelince en eskisi silinir, bellek dolmaz |
| Port açma | `serial.serial_for_url(...)` | Aynı giriş kutusu `COM3` (gerçek kart), `socket://127.0.0.1:7777` (sahte Arduino), `socket://127.0.0.1:7778` (sanal Arduino) ve `rfc2217://localhost:4000` (Wokwi benzetimi) kabul eder. Bilgisayarın kendisi için `localhost` değil `127.0.0.1` yazılır (Windows'ta `localhost` önce IPv6 dener, bağlantı gecikebilir) |
| Alarm | Bilgisayarda hesaplanır; eşikleri kullanıcı girer; **histerezisli** | Histerezis: alarmın açılma ve kapanma sınırları farklı tutulur, sınırda titreme olmaz |
| Otomatik fan/LED kuralı | Arduino'da (`THR` ve `MODE` komutları) | Kablo çıksa bile Arduino kuralı uygulamaya devam eder |
| Işık birimi | Yüzde (0–100) | 0 karanlık, 100 çok aydınlık |
| Ayarların saklanması | Bilgisayarda JSON ayar dosyası | Program kapanınca eşikler kaybolmaz |
| Güvenli durum | Arduino 3 sn bilgisayardan mesaj alamazsa (manuel modda) fanı ve LED'i kapatır | |
| Alarm sesi ve durum rengi | Ekranda görsel alarm zorunlu; buzzer (`BUZ`) ve RGB LED (`RGB`) isteğe bağlı. Ne zaman öteceğine ve hangi rengin yanacağına bilgisayar karar verir | Alarm kırmızı, otomatik mavi, manuel yeşil. Buzzer yalnız paneldeki "Alarmda buzzer öttür" işaretliyken, onaylanmamış alarmda öter |
| Yaklaşma uyarısı | Ayrı bir Arduino kuralı yok; mesafe alt eşiği + buzzer ile yapılır | El yaklaşınca buzzer öter. Yalnız panel açık ve karta bağlıyken çalışır |
| Fan beslemesi | Fan 3 × AA pille ayrı beslenir, GND kartla ortak | Fan ≈0,5 A çekiyor; kartın 5V'u düşüp sıcaklık yanlış okunuyordu (`docs/fan-besleme-sorunu.md`) |

## 3. Donanım ve pin planı
"Pin": Arduino kartının kenarındaki bağlantı delikleri. A0–A5 analog girişler, D0–D13 dijital pinlerdir.

| Eleman | Arduino pini | Nasıl bağlanır |
|---|---|---|
| LM35 sıcaklık sensörü | Orta bacak → **A0** | Yazılı düz yüzü size dönük ve bacaklar aşağıdayken: **sol bacak 5V, orta bacak A0, sağ bacak GND.** Ters bağlanırsa ısınır; bağlamadan önce bir kez daha kontrol edin. Ayrıca A0 ile GND arasına **100 kΩ direnç** (sensör kopunca 0 okunsun ve hata anlaşılsın diye) |
| LDR 1 (ortam ışığı) | **A1** | LDR'nin bir ucu **5V**'a, öbür ucu **A1**'e. Aynı A1 noktasından bir **10 kΩ direnç GND**'ye. (Işık artınca okunan değer artar) |
| LDR 2 (isteğe bağlı, gecikme ölçümü) | **A2** | Kodda kullanılmıyor. Gecikme ölçümü LDR 1 ile yapılır: ölçüm sırasında LDR 1 LED'e çevrilir |
| HC-SR04 mesafe sensörü | TRIG → **D7**, ECHO → **D8** | VCC → 5V, GND → GND |
| Ana LED | **D6** | D6 → 220–330 Ω direnç → LED'in uzun bacağı; LED'in kısa bacağı → GND |
| Fan, **seçenek 1: MOSFET modülü** | **D5** → modülün sinyal (SIG) girişi | Fan modülün çıkış uçlarına. Fanın beslemesi kartın 5V'undan değil ayrı pilden alınır (aşağıda); modülün besleme uçları kendi belgesine göre bağlanır |
| Fan, **seçenek 2: L9110 fan modülü** | **D5** → 1 kΩ → INA, **D4** → INB | **Kullanılan seçenek bu.** Modülün VCC'si **3 × AA pilin +'sına**, GND'si pilin −'sine. D4 kodda sürekli LOW (0) tutulur |
| RGB LED (isteğe bağlı) | Kırmızı **D9**, yeşil **D10**, mavi **D11** | Her renk bacağına ayrı direnç; ortak (en uzun) bacak GND'ye |
| Buzzer (isteğe bağlı) | **D12** | Yalnız **aktif** buzzer modülü (kendi sesini kendisi üretir): sinyal → D12, VCC → 5V, GND → GND. Kodda `digitalWrite` ile açılıp kapanır; `tone()` kullanılmaz (RGB'nin mavi pinini bozar) |
| **Boş bırakılır** | D0, D1 | Bu iki pin USB bağlantısını taşır; bir şey takılırsa kod yüklenemez ve iletişim bozulur |

Fan için elinizdeki modüle göre **seçenek 1 ya da 2'den birini** kullanın. Kodda hangisinin kullanıldığı bir sabitle seçilir. Fan **asla doğrudan Arduino pinine bağlanmaz** (kartı bozabilir).
**Fan beslemesi:** Pilin −'si kartın GND'sine bağlanır (ortak GND), pilin +'sı kartın 5V'una **asla** bağlanmaz. Açarken önce pil, sonra USB; kapatırken önce USB, sonra pil. Breadboard yerleşimi: `docs/pin-plani.md` bölüm 5.
**Güvenlik:** Devreyi değiştirirken kartın USB kablosunu ve fanın pilini çıkarın. Güç vermeden önce bağlantıları ikinci bir kişi kontrol etsin.

## 4. Klasör yapısı ve dosya adları
Üç kişinin kodu aynı yerlere gitsin diye dosya adları baştan belirlendi.
```
arduino/sensor_panel/sensor_panel.ino     Arduino kodu (gerekirse aynı klasörde .h/.cpp dosyaları)
arduino/parca_testleri/                   Her parçayı tek başına deneyen küçük programlar
pc/main.py                                Bilgisayar programını başlatan dosya
pc/panel/protocol.py                      Mesajları çözme, oluşturma, doğrulama kodu
pc/panel/connection.py                    Port listeleme, bağlanma/kopma, güvenli yazma
pc/panel/reader.py                        Arduino'yu dinleyen işçi (QThread)
pc/panel/state.py                         Son değerler, halka tamponlar, hata sayaçları
pc/panel/alarms.py                        Eşik ve alarm mantığı
pc/panel/commands.py                      Gönderilen komutların takibi: onay/ret eşleme, 500 ms zaman aşımı
pc/panel/measure.py                       Gecikme, komut gecikmesi, FPS ölçümleri ve CSV
pc/panel/led_ldr.py                       LED → LDR fiziksel gecikme ölçümü
pc/panel/indicators.py                    RGB durum rengi ve alarm buzzer'ı: ne zaman hangi komut gider
pc/panel/recorder.py, csvio.py            Sensör verisinin CSV kaydı; ortak CSV biçimi (Türkçe Excel)
pc/panel/blocking_reader.py               Bilerek yanlış okuyucu (okuma ana iş parçacığında); yalnız karşılaştırma deneyi için, program kullanmaz
pc/panel/settings.py                      Ayar dosyası (JSON) okuma/yazma
pc/panel/ui/main_window.py                Ana pencere
pc/panel/ui/plots.py                      Canlı grafikler
pc/panel/ui/panels.py                     Eşik, komut, hata ve ölçüm panelleri
pc/tests/                                 Otomatik testler (ör. test_protocol.py)
pc/requirements.txt                       Kurulacak Python paketleri
sahte_arduino/sahte_arduino.py            Gerçek kart yokken onun yerine geçen Python programı (port 7777)
sahte_arduino/tests/                      Sahte Arduino testleri (test_sahte_v2.py: Arduino tarafı davranışı; gerçek Arduino kodu da bunları geçmeli)
pc/tests/sozlesme.py                      Ortak sözleşme testi: sahte, sanal ve gerçek kart aynı ölçütle denenir
sanal_arduino/kopru.mjs                   Sanal Arduino: derlenmiş Arduino kodunu benzetilmiş Uno'da çalıştırır (avr8js, Node.js; seri port 7778, test kontrol portu 7779)
sanal_arduino/sanal.py                    Sanal Arduino'yu Python testlerinden başlatıp yöneten yardımcı
sanal_arduino/ornekler/                   Sanal Arduino'yu doğrulayan küçük Arduino programları
sanal_arduino/tests/                      Sanal Arduino doğrulama testleri
sanal_arduino/package.json                Node.js paketi (avr8js, sürüm sabit)
tools/derle.py                            Arduino kodunu kartsız derler (arduino-cli), .hex dosyası build/ altına
tools/qt_deneme.py, tools/tests/          Kurulum denemesi penceresi ve araç testleri
tools/karsilastirma.py                    Bloke eden / etmeyen okuma deneyi: FPS ve olay döngüsü gecikmesi, CSV + grafik
tools/hiz_serisi.py                       10 / 20 / 50 / 100 Hz veri hızlarında ölçüm serisi
tools/dayaniklilik.py                     30 dakikalık dayanıklılık testi
olcumler/                                 Ölçüm çıktıları (CSV, PNG); şimdilik depoya girmez
pytest.ini, conftest.py                   Test ayarları (depo kökü; testler ekransız çalışır)
docs/                                     protokol.md, baglam-paketi.md, ilk-adimlar.md, pin-plani.md, demo-senaryosu.md, rapor
README.md                                 Deponun giriş sayfası
```
Yeni bir dosya gerekiyorsa bu yapıya uygun yere konur ve ekibe söylenir.

## 5. Kod yazım kuralları
- **Adlar:** Kod içindeki değişken, fonksiyon ve sınıf adları **İngilizce** olur. Python'da `kucuk_harf_alt_cizgi` (snake_case), sınıflarda `BuyukHarfleBaslayan` (PascalCase); Arduino fonksiyonlarında `ilkKelimeKucuk` (camelCase). **Yorumlar ve ekranda görünen yazılar Türkçe.** Dosya adlarında Türkçe karakter yok.
- Görevde yalnız görevin dosyalarına dokunulur. Başka bir dosyada değişiklik gerekiyorsa yapay zeka bunu **söyler, kendiliğinden yapmaz.**
- Mesaj biçimi koddan değiştirilmez. Gerekiyorsa öneri olarak yazılır, önce `docs/protokol.md` güncellenir.
- Koda gömülü anlamsız sayılar yerine adı olan sabitler kullanılır (ör. `ACK_TIMEOUT_MS = 500`; "500 nedir?" sorusu çıkmaz).
- Python fonksiyonlarında tür bilgisi (type hints, ör. `def parse(line: str) -> dict:`) ve kısa açıklama (docstring) yazılır.

## 6. Kod kontrol listesi (her kodda zorunlu)
Yapay zekanın ürettiği her kod birleştirilmeden önce bu listeyle kontrol edilir. Bu hatalar en sık yapılanlar ve projenin "bloke etmeme" şartını bozanlar.

**Arduino**
- [ ] `delay(` yok (yalnız `setup()` içinde çok kısa beklemeler olabilir). Zamanlama `millis()` ile. *(delay beklerken Arduino başka hiçbir şey yapamaz.)*
- [ ] `pulseIn` kullanılmıyor; yankı süresi `micros()` ile, en çok 25000 µs beklenerek ölçülüyor ve mesafe 70 ms'de bir ölçülüyor. *(`pulseIn` seri bağlantının kesmeleri yüzünden süreyi kısa ölçer. Bekleme sınırsız olursa sensör cevap vermediğinde Arduino donar; daha sık ölçülürse sensör yanlış değer verir.)*
- [ ] Gönderim zamanlaması `next += period` biçiminde (ayrıntı: `docs/protokol.md` bölüm 10).
- [ ] Gelen komutlar her `loop()` turunda parça parça okunuyor; satırın tamamını bekleyen döngü yok.
- [ ] `String` kullanılmıyor; `char` dizileri ve sabit metinler için `F("...")` kullanılıyor. *(Uno'nun belleği 2 KB.)*
- [ ] Gönderilen satırlar `docs/protokol.md` ile birebir aynı biçimde, doğrulama kodu dahil.

**Bilgisayar**
- [ ] Seri porttan okuma, ekranı çizen ana iş parçacığında **yapılmıyor**.
- [ ] Dinleyen işçi (QThread) ekrandaki öğelere doğrudan dokunmuyor; veriyi sinyalle iletiyor.
- [ ] Grafik zamanlayıcıyla toplu güncelleniyor; her mesajda ayrı çizim yok.
- [ ] Seri okuma zaman aşımlı; kablo çekilince program donmuyor.
- [ ] Veri listeleri sınırsız büyümüyor (halka tampon).
- [ ] Port açma ve yazma hataları yakalanıyor; kullanıcıya anlaşılır Türkçe mesaj gösteriliyor.

## 7. İster ve görev kimlikleri
Görevlerin kimlikleri: **50 görev** `G01`–`G48`, `G50`, `G51` (`G49` kullanılmadı) ve vakit kalırsa yapılacak 5 artı iş `G60`–`G64`. Aşamalara göre sırası `is-plani.md`'de, tam listesi (saat, bağımlılık) `fizibilite/3-is-bolumu-fizibilitesi.md` bölüm 3.1.2'de. Her görev bir ya da daha fazla **ister** karşılar.
- **Kabul ölçütü** (isterin karşılandığını gösteren test): her isterin ölçütü `fizibilite/2-isterler-fizibilitesi.md` bölüm 2.2'deki tablolarda, "Kabul ölçütü" sütununda. İstem şablonundaki "Kabul testi" satırına buradan kopyalanır.
- **"Bitti" tanımı** (bir iş ancak hepsi sağlanınca biter): (1) kabul ölçütü sağlandı ve nasıl denendiği yazıldı; (2) yapan dışında bir ekip üyesi denedi; (3) kod GitHub'a gönderildi, kayıt mesajında görev ve ister kimliği var; (4) kod kontrol listesi (bölüm 6) geçti; (5) protokol değiştiyse önce `docs/protokol.md` güncellendi ve ekibe duyuruldu.
- İster grupları: `ARD` Arduino · `ILT` protokol · `BAG` bağlantı · `GOS` gösterim · `ESK` eşik/alarm · `KMT` komut · `HAT` hata · `MIM` mimari · `OLC` ölçüm · `KAY` kayıt · `TST` test · `DOK` belge
- GitHub kayıt (commit) mesajı biçimi: `G19 / ARD-07: mesafe sensörüne zaman aşımı eklendi`

## 8. İstem şablonu
Köşeli parantezli yerleri doldurun, kalanı olduğu gibi bırakın.
```
Yukarıda projemizin ortak bağlam paketi ve protokol belgesi var; tüm kararlarına,
klasör yapısına ve mesaj kurallarına birebir uy.

Görev: [G kimliği] / [ister kimlikleri]: [görevin açıklaması]
Kabul testi: [isterin kabul ölçütü]
Dokunulacak dosya(lar): [dosya yolu]
Mevcut ilgili kod: [gerekiyorsa yapıştır, yoksa "yok"]

Kurallar: kod kontrol listesine (bölüm 6) uy, yalnız istenen dosyalara dokun,
mesaj biçimini değiştirme.
İstediğim çıktı:
(1) tam kod,
(2) ne yaptığının kısa Türkçe açıklaması (sunumda anlatabileceğim düzeyde),
(3) kabul testini nasıl yapacağım, adım adım,
(4) kontrol listesinin her maddesini nasıl karşıladığın.
```

**Doldurulmuş örnek:**
```
Yukarıda projemizin ortak bağlam paketi ve protokol belgesi var; tüm kararlarına,
klasör yapısına ve mesaj kurallarına birebir uy.

Görev: G19 / ARD-03, ARD-07: HC-SR04 mesafe ölçümünü zaman aşımlı yap; sensör cevap
vermezse veri mesajında mesafeyi boş bırak, sensör hata maskesine mesafe değerini (4) ekle ve
durum değiştiğinde bir kez $E,12,ECHO_TIMEOUT gönder; sensör düzelince $E,19,SENSOR_OK gönder.
Kabul testi: Mesafe sensörü sökülünce 1 saniye içinde veri mesajında mesafe boş ve hata
maskesi 4 oluyor; gönderim hızı saniyede 20'de kalıyor (yavaşlamıyor); sensör geri takılınca
değerler normale dönüyor.
Dokunulacak dosya(lar): arduino/sensor_panel/sensor_panel.ino
Mevcut ilgili kod: [sensor_panel.ino dosyasının şu anki hali]

Kurallar: kod kontrol listesine (bölüm 6) uy, yalnız istenen dosyalara dokun,
mesaj biçimini değiştirme.
İstediğim çıktı:
(1) tam kod,
(2) ne yaptığının kısa Türkçe açıklaması (sunumda anlatabileceğim düzeyde),
(3) kabul testini nasıl yapacağım, adım adım,
(4) kontrol listesinin her maddesini nasıl karşıladığın.
```

**Gelen cevapta dikkat:**
- Yapay zekanın "çalışır" demesi yetmez; kabul testini **siz** yapın.
- Anlamadığınız bir satır varsa "bu satırı açıkla" deyin. Sunumda soru gelebilir.
- Devre bağlantısı önerirse bölüm 3'teki pin planıyla karşılaştırın; farklıysa pin planı geçerlidir.

## 9. Değişiklik kaydı
| Sürüm | Tarih | Değişiklik |
|---|---|---|
| 1 (taslak) | 2026-12-06 | İlk sürüm |
| 1 (taslak, anlatım) | 2026-12-06 | Ekip için kullanım adımları, sade açıklamalar, ayrıntılı bağlantı tarifleri ve doldurulmuş istem örneği eklendi. Kararlar değişmedi |
| 1 (taslak, düzeltme) | 2026-12-06 | Gözden geçirme sonrası: LM35 için A0–GND 100 kΩ direnç; yalnız aktif buzzer; `pulseIn` zaman aşımı 25000 µs ve mesafe 70 ms'de bir; görev sayısı (50 + 5 artı, G49 yok); kabul ölçütlerinin yeri ve "bitti" tanımı eklendi; "hata kodu" yerine "sensör hata maskesi" |
| 1 (taslak, kullanım) | 2026-12-06 | Kullanım yolu: dosyalar ChatGPT/Claude "Proje" özelliğine bir kez yüklenir (önerilen); yapıştırma yedek yol. Kurallar değişmedi |
| 1 (klasörler) | 2026-12-17 | Bölüm 4'e geliştirme ortamı dosyaları eklendi: `sanal_arduino/` (kartsız Arduino testi), `tools/` (kartsız derleme), test ayarları. Mevcut dosya adları ve kurallar değişmedi |
| 1 (klasörler 2) | 2026-12-17 | Bölüm 4'e `sahte_arduino/tests/` ve `pc/tests/sozlesme.py` (ortak sözleşme testi) eklendi. Mevcut dosya adları ve kurallar değişmedi |
| 1 (adres) | 2026-12-17 | Bölüm 2 "Port açma": sahte Arduino örneği `socket://localhost:7777` yerine programın kullandığı `socket://127.0.0.1:7777`; sanal Arduino adresi `socket://127.0.0.1:7778` eklendi. Kurallar değişmedi |
| 1 (klasörler 3) | 2026-12-17 | Bölüm 4'e `pc/panel/commands.py` (komut onay takibi) eklendi; `sahte_arduino/tests/` satırına Arduino davranış testleri notu. Mevcut dosya adları ve kurallar değişmedi |
| 1 (klasörler 4) | 2026-12-17 | Bölüm 4'e `pc/panel/blocking_reader.py` (yalnız deney), `tools/karsilastirma.py` ve `olcumler/` eklendi. Mevcut dosya adları ve kurallar değişmedi |
| 1 (klasörler 5) | 2026-12-18 | Bölüm 4 `docs/` satırına `pin-plani.md` ve `demo-senaryosu.md` adları yazıldı. Kurallar değişmedi |
| 1 (donanım) | 2026-12-24 | Fan 3 × AA pille ayrı besleniyor (bölüm 2 ve 3; D5 ile INA arasına 1 kΩ). Alarm sesi, durum rengi ve yaklaşma uyarısı kararları yazıldı. İkinci LDR'nin kullanılmadığı belirtildi. Bölüm 6'daki `pulseIn` maddesi koda ve protokole uyduruldu. Bölüm 4'e eksik dosyalar eklendi. Pin numaraları ve mesaj biçimi değişmedi |
