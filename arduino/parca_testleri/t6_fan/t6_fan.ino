// t6_fan: L9110 fan modülü. INA -> 1 kOhm -> D5 (PWM, hız), INB -> D4 (sürekli LOW).
// VCC -> 3 x AA pilin +'sı (kartın 5V'u DEĞİL), GND -> pilin -'si; pilin -'si kartın GND'sine de bağlanır.
// Modülün VCC-GND'sine 100 uF (uzun bacak +, şeritli taraf -).
// Döngü: kapalı 4 sn -> 128 -> 180 -> 255 (her biri 5 sn) -> kapalı, baştan.
// "t6_fan basladi" yazısı döngü ortasında yeniden görünürse kart kendiliğinden yeniden başlamış demektir
// (fan kalkarken gerilim düşmesi): hemen USB'yi çek, kondansatörü kontrol et.
const uint8_t PIN_FAN_PWM = 5;
const uint8_t PIN_FAN_DIR = 4;
const uint8_t ADIM[] = {0, 128, 180, 255};

void setup() {
  pinMode(PIN_FAN_DIR, OUTPUT);
  digitalWrite(PIN_FAN_DIR, LOW);
  pinMode(PIN_FAN_PWM, OUTPUT);
  analogWrite(PIN_FAN_PWM, 0);
  Serial.begin(115200);
  Serial.println(F("t6_fan basladi"));
}

void loop() {
  for (uint8_t i = 0; i < 4; i++) {
    analogWrite(PIN_FAN_PWM, ADIM[i]);
    Serial.print(F("fan="));
    Serial.println(ADIM[i]);
    delay(i == 0 ? 4000 : 5000);
  }
}
