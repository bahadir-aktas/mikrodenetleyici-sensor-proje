// t3_ldr: LDR + 10 kOhm bölücü, A1 (LDR 5V ile A1 arasında, 10 kOhm A1 ile GND arasında).
// Beklenen: ışık arttıkça değer artar; elle kapatınca belirgin düşer.
// Ham 0-2: LDR kablosu kopuk. Ham 1021-1023: 10 kOhm kopuk (ana program bunları hata sayar).
const uint8_t PIN_LIGHT = A1;

void setup() {
  Serial.begin(115200);
  Serial.println(F("t3_ldr basladi (ham, yuzde)"));
}

void loop() {
  int ham = analogRead(PIN_LIGHT);
  Serial.print(F("ham="));
  Serial.print(ham);
  Serial.print(F("  isik=%"));
  Serial.print((ham * 100L + 511) / 1023);
  if (ham <= 2) Serial.print(F("  << LDR kopuk olabilir"));
  if (ham >= 1021) Serial.print(F("  << 10k direnc kopuk olabilir"));
  Serial.println();
  delay(300);
}
