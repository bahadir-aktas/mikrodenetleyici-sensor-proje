// t2_lm35: LM35 sıcaklık sensörü, A0 (A0-GND arası 100 kOhm).
// LM35 her 1 derece için 10 mV verir: 25 derece = 250 mV.
// Beklenen: oda sıcaklığı (yaklaşık 18-28); parmakla tutunca birkaç saniyede yükselir.
// Sensör kopuksa ham değer 0'a yakın olur (100 kOhm A0'ı GND'ye çeker).
const uint8_t PIN_TEMP = A0;

void setup() {
  Serial.begin(115200);
  Serial.println(F("t2_lm35 basladi (ham, mV, derece)"));
}

void loop() {
  long ham = analogRead(PIN_TEMP);
  long mv = (ham * 5000L + 511) / 1023;
  Serial.print(F("ham="));
  Serial.print(ham);
  Serial.print(F("  mV="));
  Serial.print(mv);
  Serial.print(F("  sicaklik="));
  Serial.print(mv / 10.0, 1);
  Serial.println(F(" C"));
  delay(500);
}
