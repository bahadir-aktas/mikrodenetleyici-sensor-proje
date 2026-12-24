# Fan açılınca sıcaklık yanlış okunuyor: ölçümler ve iki çözüm (A, B)

Tarih: 2026-12-18 · Güncelleme: 2026-12-24 · Durum: **çözüldü; fan 3 × AA pille ayrı besleniyor (uygulandı 2026-12-22)** · Kalan: otomatik modda fanın kendiliğinden kapanmasının denenmesi

## Sonuç (2026-12-22, gerçek kart)
- Fan pille beslenince sıcaklık artık şişmiyor. 40 sn tam hızda sıcaklık 25,8 → 24,9 °C arasında yavaşça düştü, sıçrama olmadı. Pilden önce aynı durumda ≈10 °C fazla okunuyordu.
- Mesafe sensörü kesilmedi, kart yeniden başlamadı, veri ≈21 mesaj/sn ile aktı.
- Pil yatağı bulunamadığı için 3 pil kabloyla seri bağlandı (boşta 4,83 V). Sunum için kablolu 3'lü yatak önerilir.
- Bölüm 0'daki plandan iki fark: GND köprüsü a tarafı − sütun 29 ↔ j tarafı − sütun 26'ya takıldı. USB çıkık ve pil takılıyken a + ↔ a − arasında ≈0 V yerine ≈1,4 V görüldü; bu, fan modülünün sinyal uçlarından gelen sızıntıdır ve normaldir. ≈4,8 V görülürse iki + birbirine değiyordur.
- **Henüz yapılmadı:** 5–10 dk sürekli çalışma, pil beslemesinde fan akımı ölçümü, otomatik modda fanın sıcaklık düşünce kendiliğinden kapanması.

Güncel bağlantı tarifi: [pin-plani.md](pin-plani.md). Aşağısı kararın ve ölçümlerin kaydıdır.

## 0. Karar: fan 3 × AA pille beslenir
Bölüm 4–6'daki seçenekler değerlendirildi; seçilen yol, B'nin şarj aleti yerine pille yapılan hali. Pil, şarj aletine göre daha kolay (kablo kesme ve tel bulma yok, ≈10 dk) ve prize bağlı değil.

**Malzeme:** kablolu 3'lü AA pil yatağı (tercihen kapaklı-anahtarlı) + 3 adet AA alkalin pil. 1 kΩ direnç ve kablolar elde var.

**Neden 3 × AA:** yeni alkalin üçlü ≈4,5–4,8 V verir, 5 V'luk fana en yakın değer. L9110 sürücü 2,5–12 V arası çalışır, 800 mA sürekli akım verir ([Elecrow belgesi](https://elecrow.com/download/Datasheet-l9110.pdf)). 4 × AA alkalin (≈6–6,4 V) motoru zorlar; 9 V kare pil hem yüksek hem bu akımı veremez. Süre tahmini: fan sürekli tam hızda ≈1,5–3 saat (tahmin); demoda fan aralıklı çalışır, sunum günü yeni pil takılır.

**Bağlantı (her adımdan önce USB çıkar; pil yatağı kapalı):** breadboard'un bugüne kadar boş kalan j tarafındaki + / − sıraları pile ayrılır.
1. Ön kontrol, multimetre bip kademesi: j tarafı + sırası sütun 1 ↔ 30 bip vermeli, − sırası da; j tarafı + ile a tarafı + arasında bip **gelmemeli**.
2. Fan modülü VCC kablosu: a tarafı + sütun 29 → j tarafı + sütun 29.
3. Fan modülü GND kablosu: a tarafı − sütun 29 → j tarafı − sütun 29 (fan akımı yalnız pil tarafında döner, LM35'in toprak yolundan geçmez).
4. 100 µF: sütun 30'da j tarafına taşınır (uzun bacak +, şeritli taraf −).
5. GND köprüsü: a tarafı − sütun 1 ↔ j tarafı − sütun 1 (kartla pilin tek ortak noktası).
6. Pil yatağı kırmızı tel → j tarafı + sütun 27; siyah tel → j tarafı − sütun 27.
7. INA hattına seri 1 kΩ: fan modülü INA kablosu kart D5'ten çıkar → j24; yeni kablo kart D5 → j20; 1 kΩ f20 ↔ f24. Neden: kart 5 V sinyal verirken modül 4,5 V'ta (pil kapalıyken 0 V'ta) olabilir; L9110 girişinin bu farka dayanımı belgede bulunamadı, direnç olası kaçak akımı sınırlar. INB → D4 değişmez.
8. Güç öncesi, multimetre DCV 20, USB çıkık, pil açık: j + ↔ j − ≈4,5–4,8 V; **a + ↔ a − ≈0 V** (4,5 V görülürse pil + kartın 5V'una değiyor, USB takılmaz).
9. Kullanım sırası: açarken önce pil, sonra USB; kapatırken önce USB, en son pil. Programda değişiklik yok.

**Kurulumdan sonra doğrulama:** pil beslemesinde fan akımı bir kez ölçülür (0,51–0,52 A, çökmüş 3,4 V'ta ölçülmüştü; 4,5 V'ta daha yüksek olabilir); fan kapalı / tam hız / yarım hızda sıcaklık ≈22 °C'de kalmalı, kartın 5V'u ≈5,0 V kalmalı; 5–10 dk tam hızda kart kopmamalı, mesafe sensörü kesilmemeli; sonra otomatik modda fan sıcaklık düşünce kendiliğinden kapanmalı. Fanın havası LM35'e doğru üflemeli (iki modülden biri ters yöne üflüyor; doğru yöne üfleyen kullanılır).

## 1. Kısaca
- Fan tam hızda dönünce panel sıcaklığı ≈10 °C fazla gösteriyor (22 °C yerine ≈32 °C). Otomatik modda fan bu yüzden hiç kapanmıyor.
- Sebep LM35 değil. Fan ≈0,5 A çekiyor; kartı besleyen bilgisayar USB'si bunu taşıyamıyor ve kartın 5V'u 3,4 V'a düşüyor. Arduino sıcaklığı 5V'a göre hesapladığı için değer şişiyor.
- Değerlendirilen çözümler: **A** program tarafında düzeltme (malzeme yok), **B** fanı ayrı bir 5V kaynaktan beslemek. Seçilen: B, pille (bölüm 0). Karşılaştırma bölüm 6'da.

## 2. Ne ölçtük (gerçek kart, 2026-12-18)
Panel kapalıyken küçük bir deneme programıyla fan açılıp kapatıldı; sıcaklık kartın gönderdiği verilerden, gerilim ve akım DT830D multimetreyle okundu.

| Ölçüm | Fan kapalı | Fan tam hız (255) | Not |
|---|---|---|---|
| Kartın okuduğu sıcaklık | 22,0 °C | ≈31,5–32 °C | Fan kapanınca 1 sn içinde 22'ye döner; gerçek ısınma böyle anında inip çıkmaz |
| Kartın okuduğu sıcaklık, fan yarım hız (128) | 22,0 °C | ≈15,6 °C | Bu düşüş 5V düşmesiyle açıklanamıyor (bkz. bölüm 7) |
| LM35 çıkışı (multimetre, LM35 orta ve sağ bacak) | 231 mV | **228 mV, sabit** | LM35 doğru çalışıyor: 228 mV = 22,8 °C |
| Kartın 5V hattı (LM35 sol ve sağ bacak arası) | 5,0 V | **3,40 V**, yavaşça 3,36 V'a iner | Fan kapanınca 5,0 V'a döner |
| Fanın çektiği akım, birinci modül | – | **0,51 A** | Pervane serbest dönüyordu |
| Fanın çektiği akım, yedek modül | – | **0,52 A** | İki modül aynı → arıza değil, bu modelin çekişi |

Hesapla doğrulama: 22 °C × (5,0 / 3,4) ≈ 32 °C. Ölçülen değerle tutuyor.

Ölçüm notları:
- Multimetre DT830D; akım 10A girişinde (DCA 10A kademesi, çözünürlük 0,01 A). 200 mA kademesi bu akımda sigortasını yakar, kullanılmaz.
- Kartın güvenlik özelliği bilgisayardan 3 sn mesaj gelmezse fanı kapatır. Arada mesaj göndermeyen bir deneme programı fanı kısa süre açık tutar ve yanıltıcı "sorun yok" sonucu verir (bizde iki kez oldu). Deneme programı saniyede bir mesaj göndermeli.

## 3. Neden oluyor
1. Fan modülü (L9110, 75 mm pervane, Robotistan) 5V'tan ≈0,5 A çekiyor. İnternetteki benzer modüller için verilen değerler daha düşük: 100 mA (Conrad), ≈200 mA ölçüm (codrey.com), ≈230 mA (Botland). Bizim modelimiz bunların 2–5 katı.
2. Kart ≈0,05 A harcar (yaygın değer, ölçülmedi). Toplam ≈0,57 A. Bilgisayar USB portunun sözü 0,5 A.
3. Kartın USB girişinde 0,5 A'lik kendini sıfırlayan bir sigorta (polyfuse) var: 0,5 A'i sürekli taşır, 1,0 A'de kesin açar; arada kalan akımda ısınıp direnci artar (Bourns MF-MSMF050 belgesi). Gerilimin 3,40'tan 3,36'ya yavaşça inmesi buna uyuyor (tahmin, ölçülmedi). Klon kartımızdaki sigortanın modeli bilinmiyor.
4. Arduino'nun analog okuması kendi 5V'unu cetvel olarak kullanır. Cetvel 3,4 V'a kısalınca LM35'in 0,228 V'u daha büyük görünür.

## 4. Seçenek A: program tarafında düzeltme
**Ne:** Arduino her sıcaklık ölçümünde kendi besleme gerilimini de ölçer ve sıcaklığı o anki gerilime göre hesaplar. Devreye hiçbir şey eklenmez.

**Nasıl çalışır:** ATmega328P (Uno'nun çipi) içinde ≈1,1 V'luk sabit bir gerilim kaynağı var. Analog okuma bunu ölçünce o anki 5V hesaplanır: `besleme = 1,1 × 1023 / okunan`. Sıcaklık sonra `okunan_A0 × besleme / 1023 × 100` olur. Bilinen bir yöntem (Microchip uygulama örneği, felias-fogg/Vcc kütüphanesi).

**Ayar:** Bu iç gerilim çipten çipe 1,0–1,2 V arası değişir (±%9). Bir kez ayarlanır: fan kapalıyken multimetre 5V'u 5,00 V gösterdi; kart o anda iç gerilimi okur, gerçek değeri buradan hesaplanıp koda sabit olarak yazılır.

**Beklenen doğruluk (hesap):** 3,4 V'ta iç gerilim ≈330 birim okunur; ±1 birim ≈%0,3 → 22 °C'de ±0,1 °C. Sıcaklık çözünürlüğü 3,4 V'ta ≈0,33 °C (5 V'ta 0,49 °C).

| Konu | Değer |
|---|---|
| Malzeme | Yok |
| Süre | ≈1–2 saat (önce test, sonra kod, karta yükleme, gerçek kartta deneme). Yarım hız sorunu (bölüm 7) çıkarsa artar |
| Çözdüğü | Fan kapalı ve tam hızdayken sıcaklık doğru okunur; otomatik mod çalışır |
| Çözmediği | 5V yine 3,4 V'a düşer; aşağıdaki riskler kalır |

**Riskler ve bilinmeyenler:**
- **Kart sigortası uzun süre:** 0,57 A sigortanın sürekli taşıdığı 0,5 A'in üstünde. Fan dakikalarca dönerse sigorta açabilir; kart sıfırlanır ya da USB bağlantısı kopar. En uzun deneme 30 sn idi. **Denenmeli:** fan tam hızda 5–10 dk.
- **Mesafe sensörü (HC-SR04):** 5V için yapılmış; 3,4 V'ta doğru ölçüp ölçmediği denenmedi.
- **LM35:** belgesinde en az 4 V istiyor. 3,4 V'ta ölçtüğümüz çıkış doğruydu (228 mV), ama belge dışında.
- **Yarım hız:** 15,6 °C okuması bu yöntemle düzelmeyebilir (bölüm 7).
- **Bilgisayarın USB portu:** sürekli 0,5 A üstü çekiliyor. Portların çoğunun koruması var, ama zorlanıyor.

## 5. Seçenek B: fanı ayrı bir 5V kaynaktan beslemek
**Ne:** Fan modülünün beslemesi (VCC) bilgisayar yerine bir telefon şarj aletinden alınır. Kart yine bilgisayar USB'sinden beslenir ve veri alışverişi değişmez. 5V hiç düşmez; sorunun kökü çözülür.

**Bağlantı:**
- Şarj aletinin **+5V** ucu → fan modülünün **VCC**'si.
- Şarj aletinin **GND** ucu → fan modülünün **GND**'si **ve** kartın GND'si (ortak GND şart; yoksa kartın INA sinyali fan sürücüsüne ulaşmaz).
- INA → D5, INB → D4 değişmez.
- **Kartın 5V'u ile şarj aletinin 5V'u asla birbirine bağlanmaz.** Breadboard'da şarj aleti için ayrı bir + sırası kullanılır (ör. breadboard'un j tarafındaki boş + / − sıraları; − sırası bir kabloyla kartın GND'sine bağlanır).
- 100 µF kondansatör fan modülünün yanında, yeni beslemenin + ile − arasında kalır.

**Şarj aletini breadboard'a bağlamanın yolları:**

| Yol | Gereken | Not |
|---|---|---|
| B1. Ucu kesilmiş eski USB kablosu | Kullanılmayan bir USB kablosu, makas/maket bıçağı, bant, multimetre | Bedava. İçinden genelde 4 tel çıkar; kırmızı +5V, siyah GND olur ama renk garanti değil: takmadan önce multimetreyle gerilim ve yön ölçülür. Açık tel uçları birbirine değerse şarj aleti kısa devre olur; uçlar bantlanır ya da erkek jumper'a sarılıp bantlanır |
| B2. USB dişi breadboard adaptörü | Küçük bir modül (Robotistan'da USB-B dişi adaptör bulundu; USB-A dişi breadboard adaptörü aranmalı) | Kablo kesmeden. Kargo süresi var |
| B3. Breadboard güç modülü (MB102 tipi) | Modül + 6,5–12 V adaptör | Uygun değil: adaptör yok ve bazılarının çıkışı 700 mA'in altında |

**Şarj aleti:** 5 V, en az 1 A yazan sıradan bir telefon şarj aleti yeter (fan 0,52 A). **Powerbank önerilmez:** birçoğu çekilen akım ≈50–200 mA'in altına düşünce kendini kapatır; fan kapalıyken kapanıp sonra açılmayabilir.

| Konu | Değer |
|---|---|
| Malzeme | Telefon şarj aleti (≥1 A) + B1 ya da B2 |
| Süre | B1: ≈30–45 dk (kablo hazırlama + ölçüm + bağlama). B2: modül gelince ≈15 dk |
| Çözdüğü | 5V düşmez: sıcaklık, mesafe sensörü ve LM35 doğru beslenir; kart sigortası ve PC portu zorlanmaz |
| Çözmediği | Kurulum biraz karmaşıklaşır (iki fiş). Demo sırasında şarj aleti için priz gerekir |

**Riskler:** kablo kesmede kısa devre (uçlar bantlanınca küçük); GND ortak bağlanmazsa fan dönmez (zararsız); iki 5V yanlışlıkla birleştirilirse şarj aleti ile bilgisayar birbirini beslemeye çalışır (yerleşim bunu önleyecek biçimde verilir).

## 6. Karşılaştırma
| | A (program) | B (ayrı besleme) | A + B |
|---|---|---|---|
| Malzeme | yok | şarj aleti + kablo ya da modül | B ile aynı |
| Bugün bitebilir mi | evet | B1 ile evet, B2 ile hayır | evet (B1) |
| 5V düşmesi | kalır | çözülür | çözülür |
| Sıcaklık, tam hızda | düzelir | düzelir | düzelir |
| Sıcaklık, yarım hızda | belirsiz | büyük olasılıkla düzelir (tahmin) | büyük olasılıkla düzelir |
| Uzun süre fan (sigorta) | risk var | risk yok | risk yok |
| Mesafe sensörü | 3,4 V'ta denenmedi | 5 V | 5 V |

## 7. Açık sorular ve sonraki ölçümler
- Yarım hızda (128) sıcaklık neden düşük okunuyor (≈15,6 °C)? Tahmin: fan açık-kapalı sinyaliyle (PWM, ≈980 Hz) kartın ölçüm anı denk geliyor; besleme anlık iniş çıkış yapıyor. Ölçülmedi. B uygulanırsa büyük olasılıkla kaybolur.
- A seçilirse: fan tam hızda 5–10 dk (sigorta) ve fan açıkken mesafe ölçümü denenmeli.
- Ölçüm sırasında LM35 tarafına dokunulunca "nabız gibi" hafif elektrik hissedildi. 5V deri üzerinden hissedilmez; büyük olasılıkla bilgisayarın topraksız prizden gelen küçük kaçak akımı (tahmin, ölçülmedi). Devrede metal uçlara çıplak elle dokunulmaması iyi olur; prizin topraklaması kontrol edilebilir.

## 8. Kaynaklar
- Fan akımı: [codrey.com ölçümü](https://www.codrey.com/?p=10779), [Conrad kılavuzu](https://asset.conrad.com/media10/add/160267/c1/-/en/002268122ML00/manual-2268122-tru-components-tc-9072488-ventilator-vhodne-pre-arduino.pdf), [Botland](https://botland.com.pl/en/fans/8239-fire-fighting-robot-l9110-fan-module.html), [Tinytronics](https://www.tinytronics.nl/en/mechanics-and-actuators/motors/dc-motors/keyestudio-l9110-fan-module), [Robotistan ürün sayfası](https://www.robotistan.com/l9110-suruculu-motor-ve-fan-modulu), [Direnç.net](https://www.direnc.net/l9110-arduino-fan-modulu)
- Kart sigortası: [Bourns MF-MSMF belgesi](https://www.bourns.com/pdfs/MF-MSMF.pdf)
- Uno güç seçimi: [Arduino forum](https://forum.arduino.cc/t/how-does-the-arduino-uno-auto-select-usb-or-dc-power/119771), [Arduino destek](https://support.arduino.cc/hc/en-us/articles/360018922259-What-power-supply-can-I-use-with-my-Arduino-board)
- İç gerilimle besleme ölçümü: [Microchip örneği](https://onlinedocs.microchip.com/oxy/GUID-FA376641-F912-4E26-9F61-76DDF7ECD009-en-US-4/GUID-35E24487-B782-4324-B183-A033BCA4AAC2.html), [best-microcontroller-projects](https://www.best-microcontroller-projects.com/arduino-voltage-reference.html), [felias-fogg/Vcc](https://github.com/felias-fogg/Vcc)
- Powerbank kendini kapatma: [flaviocopes](https://flaviocopes.com/arduino-power-bank), [Arduino forum](https://forum.arduino.cc/t/arduino-nano-doesnt-consume-enough-power-to-keep-portable-power-bank-on/556316)
- Breadboard güç modülleri: [Robotistan USB-B adaptör](https://www.robotistan.com/usb-b-dip-freezer), [Direnç.net breadboard güç kartı](https://www.direnc.net/breadboard-power-modul-guc-kaynagi-3v3-5v)
