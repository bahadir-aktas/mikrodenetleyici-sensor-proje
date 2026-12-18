# Pin Planı ve Devre Kurulumu

Bu belge devreyi kuracak kişi içindir: hangi parçanın hangi pine bağlandığını, kurulumun sırasını ve güç vermeden önce yapılacak kontrolleri anlatır. Bağlantı tarifinin asıl kaynağı [baglam-paketi.md](baglam-paketi.md) bölüm 3'tür. Kodda kullanılan pinler [arduino/sensor_panel/config.h](../arduino/sensor_panel/config.h) dosyasındadır. Bu belge ikisiyle birebir aynıdır. Bir pin değişirse önce bağlam paketi ve `config.h` değişir, sonra bu belge.

## 1. Kodda kullanılan pinler
| Eleman | Pin | `config.h` sabiti | Not |
|---|---|---|---|
| LM35 sıcaklık sensörü (orta bacak) | A0 | `PIN_TEMP` | A0 ile GND arasına 100 kΩ direnç gelir. Sensör kopunca A0 0 okur ve kod bunu hata olarak bildirir. |
| LDR 1, ortam ışığı (10 kΩ ile bölücü) | A1 | `PIN_LIGHT` | Işık arttıkça okunan değer artar. |
| HC-SR04 TRIG | D7 | `PIN_TRIG` | |
| HC-SR04 ECHO | D8 | `PIN_ECHO` | |
| Ana LED (220–330 Ω ile) | D6 | `PIN_LED` | PWM pini olduğu için parlaklık ayarlanabilir. |
| Fan modülü L9110: INA | D5 | `PIN_FAN_PWM` | PWM ile fan hızını belirler. |
| Fan modülü L9110: INB | D4 | `PIN_FAN_DIR` | Kod bu pini sürekli LOW tutar. |
| Boş | D0, D1 | — | USB bağlantısını bu pinler taşır. Bir şey takılırsa kod yüklenemez. |

**Fan sürücüsü:** Kod L9110 modülüne göre ayarlıdır (`FAN_DRIVER_L9110 = true`). MOSFET modülü kullanılacaksa bu sabit `false` yapılır. O durumda yalnız D5 modülün SIG girişine bağlanır, D4 boş kalır.

**Kodda henüz kullanılmayan isteğe bağlı parçalar** (bağlam paketinde pinleri ayrılmış): LDR 2 → A2 (LED'den ışık sensörüne geçen süreyi ölçmek için), RGB LED → D9/D10/D11, aktif buzzer → D12. Bunlar bağlanmazsa programın çalışması etkilenmez.

## 2. Bağlantı şeması
```
              Arduino Uno
          ┌─────────────────┐
  LM35 ───┤ A0          D4  ├─── L9110 INB (sürekli LOW)
  LDR1 ───┤ A1          D5  ├─── L9110 INA (PWM) ──► fan
          │             D6  ├─── 220 Ω ─── LED ─── GND
          │             D7  ├─── HC-SR04 TRIG
          │             D8  ├─── HC-SR04 ECHO
          │ D0, D1: BOŞ     │
          │ 5V, GND ────────┼─── breadboard güç hatları
          └────────┬────────┘
                   │ USB (güç + veri)
               Bilgisayar
```
Bütün modüllerin (HC-SR04, L9110) VCC ucu 5V'a, GND ucu GND'ye gider. Fan modülünün VCC ve GND uçları arasına, modülün yanına **100 µF elektrolitik kondansatör** takılır. Uzun bacağı +'ya, şeritli tarafı −'ye gelir. Fan kalkarken gerilim düşer; kondansatör bunun kartı yeniden başlatmasını ve sıcaklık okumasının zıplamasını önler.

## 3. Kurulum sırası
Her adım **USB kablosu çıkarken** yapılır. Adım bitince kablo takılır, o parça denenir, sonra sonraki adıma geçilir.

1. **Güç hatları:** Kartın 5V ve GND pinleri breadboard'un + ve − hatlarına bağlanır. Breadboard'un güç hatları ortadan bölünmüş olabilir. Multimetrenin bip kademesiyle kontrol edilir, bölünmüşse kabloyla birleştirilir.
2. **LM35 + 100 kΩ:** Yazılı düz yüzü sana dönük, bacakları aşağıdayken sol bacak 5V'a, orta bacak A0'a, sağ bacak GND'ye bağlanır. Ters bağlanan LM35 ısınır. **Deneme:** sıcaklık oda sıcaklığına yakın görünür, parmakla tutunca yükselir.
3. **LDR 1 + 10 kΩ:** LDR'nin bir ucu 5V'a, öbür ucu A1'e bağlanır. Aynı A1 noktasından 10 kΩ direnç GND'ye gider. **Deneme:** sensörün üstü elle kapatılınca ışık yüzdesi düşer.
4. **HC-SR04:** VCC 5V'a, GND GND'ye, TRIG D7'ye, ECHO D8'e bağlanır. **Deneme:** 20, 50 ve 100 cm'deki bir nesne cetvelle karşılaştırılır, fark ±1 cm içinde olmalı.
5. **LED:** D6'dan 220–330 Ω dirence, dirençten LED'in uzun bacağına gidilir. LED'in kısa bacağı GND'ye bağlanır. **Deneme:** programdan LED açılıp kapatılır.
6. **Fan modülü (L9110) + 100 µF:** INA D5'e, INB D4'e, VCC 5V'a, GND GND'ye bağlanır. Kondansatör VCC–GND arasına gelir. **Deneme:** programdan fan 0, 128 ve 255 değerleriyle çalıştırılır, hız farkı duyulmalı.

## 4. Güç vermeden önce kontrol listesi
Her USB takışından önce:
- [ ] D0 ve D1 boş.
- [ ] Fan doğrudan bir Arduino pinine bağlı değil; arada fan modülü var.
- [ ] LM35'in bacakları doğru: düz yüz sana dönükken sol 5V, orta A0, sağ GND.
- [ ] 5V ile GND arasında kısa devre yok (multimetre bip kademesi: bip **sesi gelmemeli**).
- [ ] 100 µF kondansatörün yönü doğru: uzun bacak +, şeritli taraf −.
- [ ] Kablo renkleri tutarlı: kırmızı 5V, siyah GND, diğer renkler sinyal.
- [ ] Bağlantılar yukarıdaki tabloyla tek tek karşılaştırıldı.

> [!WARNING]
> Bir parça ısınırsa ya da yanık kokusu gelirse USB kablosunu hemen çek. Kart USB'den beslendiği için kabloyu çekmek bütün devrenin gücünü keser.

## 5. Fotoğraf
_Gerçek devrenin fotoğrafı kurulumdan sonra buraya eklenecek._
