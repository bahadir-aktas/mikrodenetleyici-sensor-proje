# Parça testleri (Faz 9, adım 9-1 / 9-3)

Her klasör tek bir parçayı deneyen küçük bir Arduino programıdır. Pinler ana programdaki pinlerle aynıdır (`../sensor_panel/config.h`), yani her parça devredeki asıl yerine takılarak denenir. Bütün programlar seri porta 115200 baud ile yazar.

Bunlar yalnız parçanın çalışıp çalışmadığını görmek içindir; kısa olsunlar diye `delay` ve `pulseIn` kullanırlar. Ana programın kuralları (`delay` yok, yankı `micros()` ile, bkz. [docs/baglam-paketi.md](../../docs/baglam-paketi.md) bölüm 6) yalnız `sensor_panel` için geçerlidir ve `pc/tests/test_arduino_kurallari.py` yalnız onu tarar.

Faz 9 sonuçları (2026-12-18): LM35 (orijinal) ✓, LM35 (yedek) ✗ çıkış vermiyor, LDR ×2 ✓, HC-SR04 ✓, LED ✓, fan modülü ✓ (128'de kalkıyor; kart yeniden başlamıyor).

| Program | Parça | Pin |
|---|---|---|
| t1_kart | Kartın kendisi (yükleme + seri bağlantı) | D13 (kart üstündeki L ışığı) |
| t2_lm35 | LM35 sıcaklık sensörü + 100 kΩ | A0 |
| t3_ldr | LDR + 10 kΩ bölücü | A1 |
| t4_hcsr04 | HC-SR04 mesafe sensörü | D7 TRIG, D8 ECHO |
| t5_led | Ana LED + 330 Ω | D6 |
| t6_fan | L9110 fan modülü + 100 µF | D5 INA, D4 INB |
| t7_artilar | İsteğe bağlı: RGB LED, buzzer, LDR 2 | D9/D10/D11, D12, A2 |

Yükleme (depo kökünde, port numarası örnektir):
```
arduino-cli compile --fqbn arduino:avr:uno arduino/parca_testleri/t2_lm35
arduino-cli upload -p COM3 --fqbn arduino:avr:uno arduino/parca_testleri/t2_lm35
arduino-cli monitor -p COM3 -c baudrate=115200
```
