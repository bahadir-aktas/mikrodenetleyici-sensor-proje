// t5_led: ana LED, D6 -> 330 Ohm -> LED uzun bacak; LED kısa bacak -> GND.
// Beklenen: 0 (sönük), 64, 128, 255 (tam) adımları 2'şer saniye; sonra yavaşça yanıp söner, baştan.
const uint8_t PIN_LED = 6;
const uint8_t ADIM[] = {0, 64, 128, 255};

void setup() {
  pinMode(PIN_LED, OUTPUT);
  Serial.begin(115200);
  Serial.println(F("t5_led basladi"));
}

void loop() {
  for (uint8_t i = 0; i < 4; i++) {
    analogWrite(PIN_LED, ADIM[i]);
    Serial.print(F("LED parlaklik="));
    Serial.println(ADIM[i]);
    delay(2000);
  }
  Serial.println(F("yavas yanip sonme"));
  for (int v = 255; v >= 0; v -= 5) { analogWrite(PIN_LED, v); delay(20); }
  for (int v = 0; v <= 255; v += 5) { analogWrite(PIN_LED, v); delay(20); }
  analogWrite(PIN_LED, 0);
  delay(1000);
}
