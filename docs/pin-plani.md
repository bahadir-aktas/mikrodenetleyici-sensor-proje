# Pin Planı ve Devre Kurulumu

Bu belge devreyi kuracak kişi içindir: hangi parçanın hangi pine bağlandığını, kurulumun sırasını, breadboard yerleşimini ve güç vermeden önce yapılacak kontrolleri anlatır. Bağlantı tarifinin asıl kaynağı [baglam-paketi.md](baglam-paketi.md) bölüm 3'tür. Kodda kullanılan pinler [arduino/sensor_panel/config.h](../arduino/sensor_panel/config.h) dosyasındadır. Bir pin değişirse önce bağlam paketi ve `config.h` değişir, sonra bu belge.

> **Güncelleme (2026-12-24):** Fan artık kartın 5V'undan değil, **3 adet AA pilden** beslenir. Nedeni ve ölçümler: [fan-besleme-sorunu.md](fan-besleme-sorunu.md).

## 1. Kodda kullanılan pinler
| Eleman | Pin | `config.h` sabiti | Not |
|---|---|---|---|
| LM35 sıcaklık sensörü (orta bacak) | A0 | `PIN_TEMP` | A0 ile GND arasına 100 kΩ direnç gelir. Sensör kopunca A0 0 okur ve kod bunu hata olarak bildirir. |
| LDR 1, ortam ışığı (10 kΩ ile bölücü) | A1 | `PIN_LIGHT` | Işık arttıkça okunan değer artar. |
| HC-SR04 TRIG | D7 | `PIN_TRIG` | |
| HC-SR04 ECHO | D8 | `PIN_ECHO` | |
| Ana LED (220–330 Ω ile) | D6 | `PIN_LED` | PWM pini olduğu için parlaklık ayarlanabilir. |
| Fan modülü L9110: INA | D5 | `PIN_FAN_PWM` | PWM ile fan hızını belirler. Araya **1 kΩ** direnç girer. |
| Fan modülü L9110: INB | D4 | `PIN_FAN_DIR` | Kod bu pini sürekli LOW tutar. |
| Aktif buzzer modülü (isteğe bağlı) | D12 | `PIN_BUZZER` | Panelde "Alarmda buzzer öttür" işaretliyken alarmda öter. |
| RGB LED, ortak katot (isteğe bağlı) | D9 kırmızı, D10 yeşil, D11 mavi | `PIN_RGB_R/G/B` | Her renge ayrı 330 Ω. Manuel yeşil, otomatik mavi, alarm kırmızı. |
| Boş | D0, D1 | — | USB bağlantısını bu pinler taşır. Bir şey takılırsa kod yüklenemez. |

**Fan sürücüsü:** Kod L9110 modülüne göre ayarlıdır (`FAN_DRIVER_L9110 = true`). MOSFET modülü kullanılacaksa bu sabit `false` yapılır. O durumda yalnız D5 modülün SIG girişine bağlanır, D4 boş kalır.

**İsteğe bağlı parçalar** bağlanmazsa programın çalışması etkilenmez. Eldeki RGB LED ortak anotsa `RGB_COMMON_ANODE` sabiti `true` yapılır. İkinci LDR (A2) kodda kullanılmıyor.

## 2. Bağlantı şeması
```
              Arduino Uno
          ┌─────────────────┐
  LM35 ───┤ A0          D4  ├─── L9110 INB (sürekli LOW)
  LDR1 ───┤ A1          D5  ├─── 1 kΩ ─── L9110 INA (PWM) ──► fan
          │             D6  ├─── 330 Ω ─── LED ─── GND
          │             D7  ├─── HC-SR04 TRIG
          │             D8  ├─── HC-SR04 ECHO
          │             D9  ├─── 330 Ω ─── RGB kırmızı ┐
          │             D10 ├─── 330 Ω ─── RGB yeşil   ├── ortak bacak ── GND
          │             D11 ├─── 330 Ω ─── RGB mavi    ┘
          │             D12 ├─── buzzer modülü (sinyal)
          │ D0, D1: BOŞ     │
          │ 5V, GND ────────┼─── breadboard KART güç sırası
          └────────┬────────┘         │ yalnız GND ortak
                   │ USB              │
               Bilgisayar    3 × AA pil ─── breadboard PİL güç sırası ─── L9110 VCC, GND
```
**İki ayrı güç sırası var:**
- **Kart sırası** (kartın 5V ve GND'si): sensörler, buzzer ve LED'lerin GND'si.
- **Pil sırası** (3 × AA, ≈4,5–4,8 V): yalnız fan modülünün VCC ve GND'si ile 100 µF kondansatör.
- İki sıranın **GND'leri (−) bir kabloyla birleşir**, **+ hatları asla birleşmez.** GND ortak olmazsa fan komuta cevap vermez.

Fan modülünün VCC ve GND uçları arasına, modülün yanına **100 µF elektrolitik kondansatör** takılır. Uzun bacağı +'ya, şeritli tarafı −'ye gelir. INA hattındaki 1 kΩ, pil kapalıyken karttan modüle kaçabilecek akımı sınırlar.

## 3. Kurulum sırası
Her adım **USB kablosu ve pil çıkıkken** yapılır. Adım bitince USB takılır, o parça denenir, sonra sonraki adıma geçilir. Fan ve pil en sona kalır.

1. **Güç hatları:** Kartın 5V ve GND pinleri breadboard'un bir kenarındaki + ve − hatlarına bağlanır. Breadboard'un güç hatları ortadan bölünmüş olabilir. Multimetrenin bip kademesiyle kontrol edilir, bölünmüşse kabloyla birleştirilir.
2. **LM35 + 100 kΩ:** Yazılı düz yüzü sana dönük, bacakları aşağıdayken sol bacak 5V'a, orta bacak A0'a, sağ bacak GND'ye bağlanır. Ters bağlanan LM35 ısınır. **Deneme:** sıcaklık oda sıcaklığına yakın görünür, parmakla tutunca yükselir.
3. **LDR 1 + 10 kΩ:** LDR'nin bir ucu 5V'a, öbür ucu A1'e bağlanır. Aynı A1 noktasından 10 kΩ direnç GND'ye gider. **Deneme:** sensörün üstü elle kapatılınca ışık yüzdesi düşer.
4. **LED:** D6'dan 220–330 Ω dirence, dirençten LED'in uzun bacağına gidilir. LED'in kısa bacağı GND'ye bağlanır. **Deneme:** programdan LED açılıp kapatılır.
5. **HC-SR04:** VCC 5V'a, GND GND'ye, TRIG D7'ye, ECHO D8'e bağlanır. **Deneme:** 20, 50 ve 100 cm'deki bir nesne cetvelle karşılaştırılır, fark ±1 cm içinde olmalı.
6. **Buzzer (isteğe bağlı):** sinyal (I/O ya da S) D12'ye, VCC 5V'a, GND GND'ye bağlanır. **Deneme:** panelde "Alarmda buzzer öttür" işaretlenir, mesafe alt eşiği 20 yapılır; el yaklaşınca öter, uzaklaşınca susar.
7. **RGB LED (isteğe bağlı):** en uzun bacak GND'ye, diğer üç bacak birer 330 Ω ile D9, D10 ve D11'e bağlanır. **Deneme:** manuel modda yeşil, otomatik modda mavi, alarmda kırmızı yanar. Yeşil ile mavi yer değiştirmişse D10 ve D11 kabloları değiştirilir.
8. **Fan modülü (L9110) + 100 µF + 1 kΩ:** VCC ve GND **pil sırasına**, INA 1 kΩ üzerinden D5'e, INB D4'e bağlanır. Kondansatör pil sırasında VCC–GND arasına gelir. Pil sırasının −'si kart sırasının −'sine bir kabloyla bağlanır.
9. **Pil:** 3 adet AA alkalin seri bağlanır (kablolu 3'lü pil yatağı önerilir) ve pil sırasına takılır. 4 pil (≈6 V) ve 9 V kare pil kullanılmaz. **Deneme:** programdan fan 0, 128 ve 255 değerleriyle çalıştırılır, hız farkı duyulmalı; fan dönerken sıcaklık değeri sıçramamalı.

**Açma ve kapatma sırası:** açarken önce pil, sonra USB. Kapatırken önce USB, sonra pil.

## 4. Güç vermeden önce kontrol listesi
Her USB takışından önce:
- [ ] D0 ve D1 boş.
- [ ] Fan doğrudan bir Arduino pinine bağlı değil; arada fan modülü var.
- [ ] LM35'in bacakları doğru: düz yüz sana dönükken sol 5V, orta A0, sağ GND.
- [ ] Kart sırasının + ile −'si arasında kısa devre yok (multimetre bip kademesi: bip **sesi gelmemeli**).
- [ ] Pil sırasının + ile −'si arasında kısa devre yok (bip gelmemeli).
- [ ] Kart sırasının +'sı ile pil sırasının +'sı birbirine değmiyor (bip gelmemeli).
- [ ] İki sıranın −'leri birbirine bağlı (bip **gelmeli**).
- [ ] 100 µF kondansatörün yönü doğru: uzun bacak +, şeritli taraf −.
- [ ] Kablo renkleri tutarlı: kırmızı 5V, siyah GND, diğer renkler sinyal.
- [ ] Bağlantılar yukarıdaki tabloyla tek tek karşılaştırıldı.

Bip ölçümleri pil **çıkıkken** yapılır. Pil takılı ve USB çıkıkken kart sırasında ≈1,4 V görülmesi normaldir (fan modülünün sinyal uçlarından sızar). ≈4,8 V görülürse iki + birbirine değiyordur; USB takılmaz.

> [!WARNING]
> Bir parça ısınırsa ya da yanık kokusu gelirse **USB kablosunu çek ve pili ayır.** Fan pilden beslendiği için yalnız USB'yi çekmek bütün devrenin gücünü kesmez.

## 5. Breadboard yerleşimi

### 5.1 Plan: büyük breadboard, her parça ayrı bölgede
Küçük breadboard'da kablolar karıştığı için devre **tam boy (büyük) breadboard'da** baştan kurulacak. Pinler ve bağlantılar (bölüm 1–2) aynı kalır, yalnız parçaların yeri değişir.

- Her parça, direnci ve kablolarıyla birlikte **kendi bölgesine** takılır; bölgeler arasında birkaç boş sütun bırakılır.
- Soldan sağa önerilen sıra: LM35 → LDR → LED → RGB LED → buzzer ve HC-SR04 kabloları → fan sinyali ve pil. LED ile LDR yan yana durur, çünkü gecikme ölçümünde birbirine bakarlar (bölüm 6). Fan ve pil sensörlerden en uzak uçtadır.
- Bir kenarın güç sıraları yalnız karta, öbür kenarınki yalnız pile ayrılır (bölüm 2).
- Büyük breadboard'larda güç sıraları çoğunlukla ortadan bölünmüştür. Kurulumdan önce bip kademesiyle ölçülür, bölünmüşse iki yarı kabloyla birleştirilir.

Kesin delik adresleri, breadboard'un sütun sayısı ve güç sıraları kontrol edildikten sonra buraya yazılacak.

### 5.2 Küçük breadboard'daki yerleşim (kayıt, delik delik)
Yarım boy breadboard (30 sütun) içindir. Harf satırı, sayı sütunu gösterir (ör. `e10`). **a kenarı** = a satırının yanındaki güç sıraları (kart gücü), **j kenarı** = j satırının yanındaki güç sıraları (yalnız pil ve fan).

**Durum:** Sensörler, LED ve pilli fan bu adreslerle 2026-12-22'de çalıştı. Buzzer ve RGB henüz gerçek kartta çalıştırılmadı. Hangi ucun nereye gittiğini görmek için büyük breadboard'da da örnek alınabilir.

| Parça | Bir ucu | Öbür ucu |
|---|---|---|
| Güç kablosu, 5V | kart 5V | a kenarı +, sütun 2 |
| Güç kablosu, GND | kart GND | a kenarı −, sütun 2 |
| LM35 (düz yüz sana dönük) | bacaklar e10, e11, e12 | — |
| LM35 kabloları | a10; a11; a12 | a kenarı +; kart A0; kartın ikinci GND pini |
| 100 kΩ | b11 | a kenarı −, sütun 11 |
| LDR | bacaklar e16, e19 | — |
| LDR kabloları | a16; a19 | a kenarı +; kart A1 |
| 10 kΩ | b19 | a kenarı −, sütun 19 |
| LED (uzun bacak e27, kısa bacak e28) | — | — |
| 330 Ω (LED) | c24 | c27 |
| LED kabloları | a24; a28 | kart D6; a kenarı −, sütun 28 |
| HC-SR04 (kablolarla, breadboard'a girmez) | VCC; GND; TRIG; ECHO | a kenarı +, sütun 5; a kenarı −, sütun 5; kart D7; kart D8 |
| Buzzer modülü | sinyal; VCC; GND | kart D12; a kenarı +, sütun 7; a kenarı −, sütun 7 |
| RGB LED (en uzun bacak b4) | bacaklar b3, b4, b5, b6 | a4'ten a kenarı −, sütun 4'e kablo |
| 330 Ω, 3 adet (RGB) | e3; e5; e6 | g3; g5; g6 |
| RGB kabloları | j3; j5; j6 | kart D9; kart D10; kart D11 |
| Fan modülü | VCC; GND; INA; INB | j kenarı +, sütun 29; j kenarı −, sütun 29; j24; kart D4 |
| Fan sinyali | kart D5 | j20 |
| 1 kΩ (fan sinyali) | f20 | f24 |
| 100 µF (uzun bacak +) | j kenarı +, sütun 30 | j kenarı −, sütun 30 |
| GND köprüsü | a kenarı −, sütun 29 | j kenarı −, sütun 26 |
| Pil (en son takılır) | pil +; pil − | j kenarı +, sütun 27; j kenarı −, sütun 27 |

## 6. LED → LDR gecikme ölçümü için düzen (isteğe bağlı)
LED (D6) ile LDR (A1) birbirine bakacak biçimde yaklaştırılır ve ortam ışığı girmesin diye üstleri kapatılır. Panelde Manuel modda, *Ölçümler* sekmesindeki **LED → LDR ölç** düğmesine basılır (≈15 sn). Kablo değişikliği gerekmez.

## 7. Fotoğraf
_Gerçek devrenin fotoğrafı büyük breadboard'daki kurulumdan sonra buraya eklenecek._
