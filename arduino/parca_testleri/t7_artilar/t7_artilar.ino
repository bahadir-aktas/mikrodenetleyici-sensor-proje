// t7_artilar: isteğe bağlı parçalar (ana program bunları kullanmaz).
// RGB LED (ortak katot): kırmızı D9, yeşil D10, mavi D11, her renk 330 Ohm ile; ortak (en uzun) bacak GND.
// Aktif buzzer modülü: I/O (ya da S) -> D12, VCC -> 5V, GND -> GND. HIGH'da öter.
// LDR 2: LDR 1 gibi bölücü, orta nokta A2.
// Beklenen: RGB sırayla kırmızı, yeşil, mavi, beyaz; her turun başında buzzer kısa bip; A2 değeri yazılır.
// Ortak anot RGB takıldıysa renkler ters davranır (yanması gereken söner).
const uint8_t PIN_R = 9, PIN_G = 10, PIN_B = 11;
const uint8_t PIN_BUZZER = 12;
const uint8_t PIN_LIGHT2 = A2;

void renk(uint8_t r, uint8_t g, uint8_t b, const __FlashStringHelper *ad) {
  analogWrite(PIN_R, r);
  analogWrite(PIN_G, g);
  analogWrite(PIN_B, b);
  Serial.print(F("RGB="));
  Serial.print(ad);
  Serial.print(F("  LDR2 ham="));
  Serial.println(analogRead(PIN_LIGHT2));
  delay(1500);
}

void setup() {
  pinMode(PIN_R, OUTPUT);
  pinMode(PIN_G, OUTPUT);
  pinMode(PIN_B, OUTPUT);
  pinMode(PIN_BUZZER, OUTPUT);
  Serial.begin(115200);
  Serial.println(F("t7_artilar basladi"));
}

void loop() {
  digitalWrite(PIN_BUZZER, HIGH);
  delay(150);
  digitalWrite(PIN_BUZZER, LOW);
  renk(255, 0, 0, F("kirmizi"));
  renk(0, 255, 0, F("yesil"));
  renk(0, 0, 255, F("mavi"));
  renk(255, 255, 255, F("beyaz"));
  renk(0, 0, 0, F("sonuk"));
}
