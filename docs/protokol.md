# Seri Haberleşme Protokolü — v1
Proje: Gerçek Zamanlı Sensör İzleme ve Kontrol Paneli
Durum: **geçerli, v1 (2026-12-06).** Okuyunca isterseniz işaretleyin (zorunlu değil): ☐ Kişi 1 · ☐ Kişi 2 · ☐ Kişi 3. Katılmadığınız bir kural varsa ekibe söyleyin; değişiklik önce bu belgeye yazılır.
(İş planındaki karşılığı: görev G03; isterler DOK-01, ILT-01…05)

---

## 0. Bu belge ne işe yarar?
Arduino ile bilgisayar USB kablosu üzerinden birbirine **yazı satırları** gönderir. Bu belge o satırların **kurallarını** tanımlar: hangi mesaj ne anlama gelir, içinde hangi bilgiler hangi sırayla bulunur, bozuk mesaj nasıl anlaşılır.

Bunu iki kişinin ortak dili gibi düşünün: Arduino kodunu yazan da bilgisayar programını yazan da **aynı kurallara** uyarsa parçalar ilk denemede birbirini anlar. Biri kendi bildiği gibi yazarsa sistem çalışmaz.

**Kurallar:**
- Arduino kodu, bilgisayar programı ve sahte Arduino bu belgeye **birebir** uyar.
- Bir şey değişecekse **önce bu belge** güncellenir (en alttaki değişiklik kaydına yazılır), ekibe haber verilir, **sonra** kod değişir.
- Claude ya da ChatGPT'ye kod yazdırırken bu belge **olduğu gibi** yapıştırılır.

**Kim neyi okumalı:** Herkes 0–5. ve 9. bölümleri okur. Kod yazanlar belgenin tamamını okur.

## 1. Kısa sözlük
| Terim | Anlamı |
|---|---|
| Seri port | Bilgisayarın Arduino'yu gördüğü bağlantı noktası (Windows'ta `COM3`, `COM4` gibi) |
| Baud | Bağlantının hızı. İki taraf aynı hızı seçmezse yazılar anlamsız karakterlere döner |
| Satır sonu (`\n`) | Bir mesajın bittiğini gösteren görünmez karakter ("Enter" gibi). `\r` de bir başka görünmez karakter; yok sayılır |
| Doğrulama kodu (sağlama) | Mesajın sonuna eklenen 2 karakterlik kontrol kodu. Yolda bir harf bozulursa kod tutmaz ve mesaj atılır |
| Onaltılık sayı | 0–9 ve A–F harfleriyle yazılan sayı. Doğrulama kodu bu biçimde yazılır (ör. `7A`, `1C`) |
| PWM değeri (0–255) | LED parlaklığı ya da fan hızı: 0 = kapalı, 128 ≈ yarı, 255 = tam |
| `millis` | Arduino'nun açıldığından beri geçen süre, milisaniye cinsinden |
| Ping | "Orada mısın?" mesajı. Karşı taraf hemen cevap verir; aradaki süre ölçülerek **gecikme** bulunur |
| Manuel / otomatik mod | Manuel: LED ve fanı kullanıcı yönetir. Otomatik: Arduino, eşik değerlerine bakarak kendisi yönetir |

## 2. Bağlantı ayarları
| Ayar | Değer | Sade açıklama |
|---|---|---|
| Bağlantı | USB kablosu (Arduino Uno, CH340) | Kart takılınca bilgisayarda bir COM portu olarak görünür |
| Hız | **115200 baud** | Arduino kodunda `Serial.begin(115200)`, bilgisayar programında da 115200 seçilir. Başka ayar gerekmez (teknik adı 8N1, varsayılandır) |
| Karakterler | Yalnız İngilizce harfler, rakamlar ve işaretler | Türkçe karakter (ç, ş, ı …) gönderilmez |
| Satır sonu | Her mesaj `\n` ile biter | Arduino'nun `Serial.println` komutu `\r\n` ekler; bu da kabul edilir, `\r` yok sayılır |
| En uzun mesaj | Arduino → bilgisayar: 80 karakter · Bilgisayar → Arduino: **48 karakter** | Arduino'nun gelen mesajlar için ayırdığı yer (tampon) 64 karakter; güvenli pay bırakıldı |

**Önemli:** Bilgisayar portu açtığı anda Arduino kendini yeniden başlatır (bu kartların doğal davranışı). Bu yüzden bilgisayar, Arduino'dan **"hazırım" (`$H`) mesajını görmeden komut göndermez.** En çok 3 saniye bekler; gelmezse ekranda "Arduino yanıt vermiyor" yazar.

## 3. Bir mesajın yapısı
Her mesaj tek bir satırdır ve şu kalıptadır:
```
$  TÜR , değer , değer , ... *  KOD  (satır sonu)
```
Gerçek bir örneği parçalayalım: `$D,152,48213,23.5,61,87.4,0,128,M,0*1C`

| Parça | Bu örnekte | Anlamı |
|---|---|---|
| `$` | `$` | Mesaj burada başlar. `$` görülmeden gelen karakterler çöp sayılıp atılır |
| Tür harfi | `D` | Mesajın türü: D = veri (tüm türler bölüm 4'te) |
| Değerler | `152,48213,23.5,61,87.4,0,128,M,0` | Virgülle ayrılmış değerler. **Sıraları sabittir**, bölüm 5'teki tablolardaki sırayla |
| `*` | `*` | Değerler bitti, doğrulama kodu başlıyor |
| Doğrulama kodu | `1C` | `$` ile `*` arasındaki yazıdan hesaplanan 2 karakterlik kontrol kodu |

**Dikkat edilecekler:**
- **Değerlerin adları gönderilmez.** Belgede `<sıcaklık>` gibi yazılanlar yalnız açıklamadır; mesajda sadece sayı vardır (`23.5`). Hangi sayının ne olduğunu sırası belirler.
- Değerler arasında **boşluk yok**.
- Ondalık sayılarda **nokta** kullanılır: `23.5` (virgül değil, çünkü virgül ayraç).
- **Boş değer = ölçülemedi.** İki virgül yan yanaysa (`,,`) o değer yok demektir. Ör. mesafe sensörü cevap vermezse: `...,60,,0,...`
- Doğrulama kodu tutmayan, `*` içermeyen ya da en uzun mesaj sınırını aşan satır **atılır** ve ekrandaki hata sayacı bir artar. **Tek istisna:** bu satır bilgisayardan gelen bir komutsa Arduino onu uygulamaz ama sessizce de atmaz; "yapamadım" cevabı verir (ret kodu 3 ya da 4, bölüm 5.1 `$A`).

**Doğrulama kodu neden var?** Kablodan gelen bir harf bozulabilir (ör. `23.5` → `28.5`). Kod, mesajın içeriğinden hesaplandığı için harf bozulunca kod artık tutmaz ve yanlış değer ekrana hiç gelmez. Nasıl hesaplandığı bölüm 10'da (kod yazanlar için).

## 4. Mesaj türleri (özet)
| Harf | Adı | Kim gönderir | Ne zaman |
|---|---|---|---|
| `H` | Hazırım | Arduino | Açılınca bir kez |
| `D` | Veri | Arduino | Sürekli (varsayılan saniyede 20 kez) |
| `A` | Onay | Arduino | Her komuttan sonra: "yaptım" ya da "yapamadım" |
| `E` | Olay / hata | Arduino | Bir sensör bozulunca ya da düzelince, güvenli duruma girip çıkınca |
| `P` | Ping | İkisi de | Bilgisayar sorar, Arduino hemen cevaplar |
| `C` | Komut | Bilgisayar | Kullanıcı bir düğmeye bastığında ya da ayar değiştirdiğinde |

## 5. Mesajların ayrıntısı

### 5.1 Arduino → bilgisayar

#### `$H`: Hazırım
Arduino açılınca bir kez gönderir. Biçim: `$H,<protokol sürümü>,<Arduino yazılımı sürümü>*KOD`
Örnek: `$H,1,0.1.0*48` → "Hazırım, protokol 1'e göre konuşuyorum, yazılımım 0.1.0."
Bilgisayar, protokol sürümü 1 değilse "uyumsuz protokol" uyarısı verir.

#### `$D`: Veri
Varsayılan olarak saniyede 20 kez gönderilir. Değerler **bu sırayla**:

| Sıra | Değer | Örnekte | Ne demek | Neden var |
|---|---|---|---|---|
| 1 | Sıra numarası | `152` | Her veri mesajında 1 artar. 65535'ten sonra 0'dan yeniden başlar | Atlanan numara = yolda kaybolan mesaj; bilgisayar bunları sayar |
| 2 | Zaman | `48213` | Ölçüm anında `millis` değeri (Arduino açılalı 48,2 sn olmuş) | Gecikme ölçümü için |
| 3 | Sıcaklık | `23.5` | °C, 1 ondalık. 2,0 ile 110,0 dışında ya da okunamazsa **boş** | LM35 bu bağlantıyla 2 °C altını ölçemez; kopuk sensör 0 okunur ve hata sayılır (bölüm 10) |
| 4 | Işık | `61` | Yüzde, tam sayı: 0 karanlık, 100 çok aydınlık. Okunamazsa boş | |
| 5 | Mesafe | `87.4` | cm, 1 ondalık. 2,0–400,0 dışında ya da sensör cevap vermezse **boş** | Mesafe saniyede yaklaşık 14 kez ölçülür (70 ms'de bir; sensör daha sık ölçemez). Veri mesajı daha sık gönderilirse **son ölçülen değer tekrar** yazılır |
| 6 | LED | `0` | Ana LED'in **şu anki** parlaklığı (0–255) | Ekranda gerçek durumu göstermek için (yalnız gönderilen komuta güvenilmez) |
| 7 | Fan | `128` | Fanın **şu anki** hızı (0–255) | Aynı neden |
| 8 | Mod | `M` | `M` = manuel, `A` = otomatik | |
| 9 | Sensör hata maskesi | `0` | Hangi sensörlerde hata var (aşağıdaki tablo) | Ekranda sensör bazında hata göstermek için |

**Sensör hata maskesi nasıl okunur:** Her sensörün bir değeri var; hatalı sensörlerin değerleri toplanır. (Bu belgede üç ayrı numara türü var, karıştırılmasın: veri mesajındaki **sensör hata maskesi**, onaydaki **ret kodu** ve olay mesajındaki **olay kodu**.)
| Hatalı sensör | Değeri |
|---|---|
| Yok (hepsi sağlam) | 0 |
| Sıcaklık | 1 |
| Işık | 2 |
| Mesafe | 4 |

Örnek: `5` = 1 + 4 → sıcaklık **ve** mesafe hatalı. `7` = üçü de hatalı. (Kod yazanlar için: bu bir bit maskesidir; bit0 sıcaklık, bit1 ışık, bit2 mesafe.)

Örnekler:
- Her şey normal: `$D,152,48213,23.5,61,87.4,0,128,M,0*1C`
- Mesafe sensörü cevap vermiyor (mesafe boş, hata maskesi 4): `$D,153,48263,23.5,60,,0,128,M,4*0A`
- Sıcaklık ve mesafe okunamıyor (ikisi boş, hata maskesi 5): `$D,154,48313,,60,,0,128,M,5*10`

#### `$A`: Onay
Arduino her komutu **uyguladıktan sonra**, en geç 50 milisaniye içinde gönderir. Komuttaki sıra numarasını aynen geri yollar; bilgisayar böylece hangi komutun onaylandığını bilir.
- Başarılı: `$A,<komut numarası>,OK*KOD` → örnek `$A,7,OK*72` ("7 numaralı komutu yaptım")
- Başarısız: `$A,<komut numarası>,ERR,<ret kodu>*KOD` → örnek `$A,8,ERR,6*26` ("8 numaralı komutu yapamadım, sebep 6")

| Ret kodu | Anlamı | Örnek durum (yalnız komut kısmı; doğrulama kodu gösterilmedi) |
|---|---|---|
| 1 | Bilinmeyen komut | `$C,5,FANN,100` (yazım hatası) |
| 2 | Eksik ya da hatalı değer | `$C,5,FAN,` (hız yazılmamış) |
| 3 | Doğrulama kodu tutmadı | Mesaj yolda bozulmuş. Komut numarası okunabildiyse o numarayla, okunamadıysa 0 ile cevap verilir |
| 4 | Mesaj çok uzun | 48 karakteri aşan komut |
| 5 | Değer izin verilen aralığın dışında ya da kurala aykırı | `$C,5,FAN,300` (en çok 255) · `$C,5,THR,T,28.0,30.0` (fan kuralında açma değeri kapamadan büyük olmalı) |
| 6 | Otomatik moddayken elle LED/fan komutu | Otomatik modda fanı Arduino yönetir; elle komut kabul edilmez |

#### `$E`: Olay / hata bildirimi
Bir durum **değiştiğinde bir kez** gönderilir (sürekli tekrarlanmaz). Biçim: `$E,<olay kodu>,<kısa açıklama>*KOD`

| Olay kodu | Açıklama | Ne oldu |
|---|---|---|
| 10 | `TEMP_FAIL` | Sıcaklık okunamıyor ya da anlamsız değer veriyor (ölçüt: bölüm 10) |
| 11 | `LIGHT_FAIL` | Işık sensörü kopuk görünüyor (ölçüt: bölüm 10) |
| 12 | `ECHO_TIMEOUT` | Mesafe sensörü cevap vermiyor (ses dalgasının yankısı gelmedi) |
| 19 | `SENSOR_OK` | Hatalı bir sensör düzeldi (hangisi olduğu veri mesajındaki sensör hata maskesinden anlaşılır) |
| 20 | `FAILSAFE_ON` | Bilgisayardan 3 saniyedir mesaj gelmiyor; Arduino **güvenli duruma** geçti |
| 21 | `FAILSAFE_OFF` | Bilgisayardan yeniden mesaj geldi; güvenli durumdan çıkıldı |

Örnekler: `$E,12,ECHO_TIMEOUT*43` · `$E,20,FAILSAFE_ON*0A` · `$E,21,FAILSAFE_OFF*45`

**Güvenli durum nedir?** Kablo çıkarsa ya da bilgisayar programı kapanırsa Arduino komut alamaz. Fan açık kalıp kontrolsüz çalışmasın diye Arduino 3 saniye sonra **manuel moddaysa fanı ve LED'i kapatır.** Otomatik moddaysa zaten kendi kuralıyla çalıştığı için devam eder. RGB LED ve buzzer bilgisayarın göstergeleridir: **her modda** kapanır (bilgisayar yokken gösterdikleri eskidir).
**Güvenli durumdan çıkınca** fan ve LED kapalı kalır, eski değerlerine kendiliğinden dönmez. Ekran gerçek durumu veri mesajından gösterir; kullanıcı isterse yeniden açar.

#### `$P`: Ping cevabı
Bilgisayardan ping gelince Arduino **hemen** cevap verir: `$P,<ping numarası>,<millis>*KOD`
Örnek: `$P,42,48300*69`. Bilgisayar, ping'i gönderdiği an ile bu cevabın geldiği an arasındaki süreyi ölçer: **gidiş-dönüş gecikmesi** budur.

### 5.2 Bilgisayar → Arduino

#### `$C`: Komut
Biçim: `$C,<komut numarası>,<KOMUT ADI>,<değerler>*KOD`
Komut numarası 1'den başlar, her komutta 1 artar (65535'ten sonra yeniden 1). Arduino onayı aynı numarayla gönderir.

| Komut | Değer(ler) | Örnek | Ne yapar |
|---|---|---|---|
| `LED` | 0–255 | `$C,7,LED,255*27` | Ana LED'in parlaklığı (0 = kapalı, 255 = tam). Yalnız manuel modda |
| `FAN` | 0–255 | `$C,8,FAN,180*27` | Fan hızı (0 = kapalı, 255 = tam). Yalnız manuel modda |
| `MODE` | `M` ya da `A` | `$C,9,MODE,A*14` | Manuel ya da otomatik moda geç |
| `THR` | `T`, açma, kapama | `$C,10,THR,T,30.0,28.0*7D` | Otomatik modda **fan kuralı** (aşağıda) |
| `THR` | `L`, açma, kapama | `$C,11,THR,L,20,30*6C` | Otomatik modda **LED kuralı** (aşağıda) |
| `RATE` | 1–100 | `$C,12,RATE,50*6B` | Veri mesajının saniyede kaç kez gönderileceği |
| `RGB` | kırmızı, yeşil, mavi (her biri 0–255) | `$C,13,RGB,255,0,0*08` | **İsteğe bağlı** renkli durum LED'i. Her modda kabul edilir. Arduino'da yapılmadıysa `ERR,1` döner |
| `BUZ` | `0` ya da `1` | `$C,14,BUZ,1*16` | **İsteğe bağlı** aktif buzzer: 1 öter, 0 susar. Her modda kabul edilir. Arduino'da yapılmadıysa `ERR,1` döner |

**Otomatik kurallar (`THR`) nasıl çalışır?**
- **Fan kuralı (`T`, sıcaklık):** `$C,10,THR,T,30.0,28.0` → sıcaklık **30,0 °C veya üstüne** çıkınca fan tam hızda açılır; **28,0 °C veya altına** inince kapanır. Açma değeri kapamadan **büyük** olmalı.
- **LED kuralı (`L`, ışık):** `$C,11,THR,L,20,30` → ortam **%20 veya altına** kararınca LED yanar; **%30 veya üstüne** aydınlanınca söner. Burada açma değeri kapamadan **küçük** olmalı (karanlıkta yanar).
- Sıcaklık değerleri 1 ondalıklı (`30.0`), ışık değerleri tam sayı (`20`) yazılır.

**Neden iki ayrı değer (açma/kapama)?** Tek bir sınır olsaydı (ör. 30 °C), sıcaklık 29,9 ile 30,1 arasında gidip gelirken fan saniyede birkaç kez açılıp kapanırdı. Arada pay bırakınca bu titreme olmaz.

**Ekrandaki alarm ile bu kural aynı şey mi?** Hayır, ikisi ayrı:
- **Ekrandaki alarm** (kırmızı uyarı) bilgisayarda hesaplanır; Arduino'ya gönderilmez. Ör. "sıcaklık 35 °C'yi geçerse alarm ver."
- **`THR`** yalnız Arduino'nun otomatik modda fanı ve LED'i yönetmesi içindir. Ör. "30 °C'de fanı aç."
İsterseniz ikisine aynı değeri verebilirsiniz; ama birini değiştirmek diğerini değiştirmez.

**Mod değişince:**
- Otomatikten manuele geçince LED ve fan o anki durumunda kalır; sonra kullanıcı elle değiştirir.
- Manuelden otomatiğe geçince kural **hemen** uygulanır: değer açma sınırının ötesindeyse açılır, kapama sınırının ötesindeyse kapanır. Değer iki sınırın **arasındaysa** LED ve fan o anki durumunda kalır. Otomatik kural açınca fan tam hızda (255), LED tam parlaklıkta (255) yanar.

#### `$P`: Ping
Biçim: `$P,<ping numarası>*KOD` → örnek `$P,42*7A`
Ping numarası 0–4294967295 arasındadır; bilgisayar her ping'te 1 artırır, yeniden bağlanınca sıfırlamaz (komut numarasından farklı olarak 65535'te başa dönmez). Arduino aralığın tamamını kabul eder ve numarayı aynen geri yollar; aralık dışı numaralı ping bozuk satır gibi cevapsız kalır.
Bilgisayar, ölçüm yapmadığı zamanlarda bile **en az saniyede bir** ping (ya da herhangi bir komut) gönderir. Arduino böylece bilgisayarın hâlâ bağlı olduğunu anlar; 3 saniye hiçbir şey gelmezse güvenli duruma geçer.

## 6. Zamanlama kuralları
| Kural | Değer | Sade açıklama |
|---|---|---|
| Veri gönderim hızı | Saniyede 20 (`RATE` ile 1–100) | Ekrandaki değerler saniyede 20 kez yenilenir |
| Mesafe ölçüm aralığı | 70 ms (saniyede ≈14) | HC-SR04 iki ölçüm arasında en az ≈60 ms ister; veri mesajı son değeri tekrarlar |
| Arduino'nun onay süresi | En geç 50 ms | Komutu alır almaz uygular ve "yaptım" der |
| Bilgisayarın onay bekleme süresi | 500 ms | Yarım saniyede onay gelmezse ekranda "komut uygulanamadı" uyarısı |
| Bilgisayarın "buradayım" sıklığı | En az 1 sn'de bir ping ya da komut | Arduino bağlantının sürdüğünü bilsin diye |
| Arduino'nun güvenli duruma geçmesi | 3 sn mesaj gelmezse | Manuel modda fan ve LED kapanır |
| Bilgisayarın "bağlantı koptu" demesi | 2 sn hiç geçerli mesaj gelmezse | Ekranda "koptu" yazar, yeniden bağlanmayı dener |
| "Hazırım" bekleme süresi | Port açıldıktan sonra en çok 3 sn | Arduino yeniden başlarken beklenir |

## 7. Arduino açılınca başlangıç ayarları
| Ayar | Başlangıç değeri |
|---|---|
| Mod | Manuel (`M`) |
| LED, fan | Kapalı (0, 0) |
| RGB LED, buzzer (isteğe bağlı) | Kapalı |
| Veri gönderim hızı | Saniyede 20 |
| Fan kuralı (`THR,T`) | 30,0 °C'de aç, 28,0 °C'de kapat |
| LED kuralı (`THR,L`) | %20'de yak, %30'da söndür |

## 8. Örnek bir konuşma
Aşağıdaki satırların hepsi gerçek, doğrulama kodları doğru; test için kopyalanabilir.
```
Bilgisayar                              Arduino
(port açılır)                  ───────► (kendini yeniden başlatır)
                               ◄─────── $H,1,0.1.0*48                         "Hazırım"
                               ◄─────── $D,0,1520,23.4,61,87.6,0,0,M,0*28     ilk veri
$P,1*4D                        ───────►                                       "Orada mısın?"
                               ◄─────── $P,1,1530*66                          "Buradayım" (gecikme ölçülür)
$C,1,FAN,180*2E                ───────►                                       "Fanı 180'e getir"
                               ◄─────── $A,1,OK*74                            "1 numaralı komutu yaptım"
                               ◄─────── $D,1,1570,23.4,61,87.5,0,180,M,0*26   fan artık 180
$C,2,MODE,A*1F                 ───────►                                       "Otomatik moda geç"
                               ◄─────── $A,2,OK*77                            "2 numaralı komutu yaptım"
$C,3,LED,128*2A                ───────►                                       "LED'i yarıya getir"
                               ◄─────── $A,3,ERR,6*2D                         "Yapamam: otomatik moddayım"
(USB kablosu çekilir)                   (3 sn sonra) otomatik modda olduğu için kural çalışmaya devam eder;
                                        manuel modda olsaydı fan ve LED kapanırdı
```

## 9. Sık karıştırılanlar
- **Alan adları gönderilmez**, yalnız değerler sırayla gönderilir.
- **Ondalık ayırıcı nokta** (`23.5`), virgül değil.
- **Boş değer** (`,,`) sıfır demek değildir, "ölçülemedi" demektir. Ekranda 0 değil "—" ya da "HATA" gösterilir.
- **Ekrandaki alarm eşiği ≠ `THR`** (bölüm 5.2).
- **Port açılınca Arduino yeniden başlar**; `$H` gelmeden komut gönderilmez.
- **Bilgisayar programı açıkken Arduino'ya kod yüklenemez** (port aynı anda tek programda açık olabilir). Ayrıca Arduino IDE'nin Serial Monitor'ü açıkken bilgisayar programı bağlanamaz.

## 10. Kod yazanlar için notlar
**Doğrulama kodunun hesabı:** `$` ile `*` **arasındaki** her karakterin (ikisi de hariç) XOR'u alınır, iki haneli büyük harf onaltılık sayı olarak yazılır.

Python:
```python
def checksum(body: str) -> str:          # body: '$' ile '*' arası, ör. "P,42"
    x = 0
    for ch in body:
        x ^= ord(ch)
    return f"{x:02X}"

assert checksum("P,42") == "7A"          # $P,42*7A
```
Arduino (C++):
```cpp
uint8_t checksum(const char *body) {      // '$' ile '*' arası
  uint8_t x = 0;
  while (*body) x ^= (uint8_t)*body++;
  return x;
}
// Yazdırırken iki hane olmalı: if (x < 0x10) Serial.print('0'); Serial.print(x, HEX);
```

**Arduino tarafı**
- Gelen karakterler her `loop()` turunda okunup bir `char` dizisine eklenir; `\n` gelince satır işlenir. Satırın tamamını bekleyen döngü yazılmaz (programı kilitler).
- 48 karakteri aşan satır atılır ve `ERR,4` döner.
- Ondalık sayıyı yazıya çevirmek için `dtostrf` ya da tam sayı aritmetiği kullanılır (Uno'da `sprintf` ondalık sayı yazamaz).
- `String` yerine `char[]` kullanılır (Uno'nun belleği 2 KB; `String` belleği parçalar).
- **Gönderim zamanlaması:** bir sonraki gönderim zamanı, bir öncekinin **planlanan** zamanına aralık eklenerek bulunur (`next += period`), şimdiki zamana göre değil. Böylece mesafe ölçümü bir gönderimi biraz geciktirse de ortalama hız kaymaz.
- **Mesafe:** 70 ms'de bir ölçülür; yankı darbesi en çok 25 ms (≈ 4,3 m) beklenir ve süresi `micros()` ile ölçülür. `pulseIn` kullanılmaz: seri bağlantının kesmeleri yüzünden süreyi kısa ölçer. Beklerken gelen baytlar okunur, kaybolmaz. Ölçüm sürerken Arduino en çok 25 ms başka iş yapamaz; `RATE` 50 ve üstünde ölçülen hız ±%5'i tutmazsa yankı süresi kesmeyle (interrupt) ölçülür (ARD-03).
- **Analog okuma:** Sıcaklık ve ışık girişleri iki kez okunur, ilk sonuç atılır. Uno'da analog okuyucu tektir; kanal değişince ilk okuma önceki kanalın değerine doğru kayar (gerçek kartta A1'den sonra A0 ≈ 6 °C düşük okundu).
- **Sıcaklık kopukluğu:** A0 ile GND arasına 100 kΩ direnç konur. LM35 kopunca okuma ≈0 olur, 2,0 °C altı geçersiz sayıldığı için hata (`TEMP_FAIL`) verilir. Direnç yoksa boşta kalan pin rastgele değer okur ve kopukluk anlaşılmaz.
- **Işık kopukluğu:** ham okuma (0–1023) 1 saniye boyunca 0–2 ya da 1021–1023 arasında kalırsa `LIGHT_FAIL`. (Tam karanlıkta bile LDR'li bölücü ≈10'un üstünde okur; tam 0 kablo kopuk, tam 1023 direnç kopuk demektir.)
- **Buzzer:** yalnız **aktif** buzzer, `digitalWrite` ile. `tone()` kullanılmaz: Timer2'yi kullanır ve D11'deki (RGB mavi) PWM'i bozar.

**Bilgisayar tarafı**
- Ayrıştırıcı `$` ile başlamayan, `*` içermeyen ve doğrulama kodu tutmayan satırı reddeder; tür harfine göre değer sayısını denetler (`D` için 9 değer).
- Her `$D` mesajının geldiği an `time.perf_counter()` ile kaydedilir (ölçümler için).
- `$D` sıra numarasındaki atlamalar "kayıp mesaj", reddedilen satırlar "bozuk mesaj" sayacına eklenir.

## 11. Değişiklik kaydı
| Sürüm | Tarih | Değişiklik | Onaylayan |
|---|---|---|---|
| 1 (taslak) | 2026-12-06 | İlk sürüm | ☐ ☐ ☐ |
| 1 (taslak, anlatım) | 2026-12-06 | Anlatım sadeleştirildi, sözlük, örnekli açıklamalar ve doğrulama kodları tam örnek akış eklendi. Kurallar değişmedi | — |
| 1 (taslak, düzeltme) | 2026-12-06 | Gözden geçirme sonrası: mesafe 70 ms'de bir ölçülür, veri mesajı son değeri tekrarlar; sıcaklık geçerli aralığı 2,0–110,0; sıcaklık/ışık kopukluk ölçütleri; yalnız aktif buzzer; `THR` kurala aykırıysa ret kodu 5; otomatiğe geçişte ve güvenli durumdan çıkışta davranış; üç numara türüne ayrı ad (sensör hata maskesi, ret kodu, olay kodu); bozuk komut istisnası. Mesaj biçimi ve örnekler değişmedi | — |
| 1 (açıklama) | 2026-12-17 | Ping numarasının aralığı yazıldı (0–4294967295, 5.2): bilgisayar ve sahte Arduino zaten böyle çalışıyordu; Arduino kodu 65535'te kesiyordu, düzeltildi. Mesaj biçimi değişmedi | — |
| 1 (açıklama) | 2026-12-18 | Bölüm 10 mesafe ölçümü koda uyduruldu: yankı `micros()` ile ölçülüyor, `pulseIn` kullanılmıyor (Faz 7'de değişmişti, belge eski kalmıştı). Mesaj biçimi ve davranış değişmedi | — |
| 1 (açıklama) | 2026-12-18 | Bölüm 10'a analog okuma kuralı eklendi (iki kez oku, ilkini at): gerçek kartta sıcaklık kanal değişimi yüzünden oynuyordu. Mesaj biçimi değişmedi | — |
| 1 (ekleme) | 2026-12-19 | İsteğe bağlı `BUZ` komutu eklendi (5.2); `RGB` ve `BUZ` her modda kabul edilir, güvenli durumda her modda ve açılışta kapalıdır (5.1, 7). Arduino kodu ikisini de uyguluyor. Sürüm numarası değişmedi: yeni komutu bilmeyen kart `ERR,1` döner, eski mesajların biçimi aynı | — |
