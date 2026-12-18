// t4_hcsr04: HC-SR04 mesafe sensörü, TRIG D7, ECHO D8.
// Her satır 5 ölçümün ortancasıdır (tek tük hatalı ölçüm görünmesin diye).
// Beklenen: cetvelle 20, 50, 100 cm'de fark en çok 1-2 cm. "yanit yok": kablo ya da sensör sorunu
// ya da 4 m'den uzak / yumuşak yüzey.
const uint8_t PIN_TRIG = 7;
const uint8_t PIN_ECHO = 8;

unsigned long olcUs() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);
  return pulseIn(PIN_ECHO, HIGH, 25000UL);   // basit deneme için yeterli; 0 = yanıt yok
}

void setup() {
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);
  Serial.begin(115200);
  Serial.println(F("t4_hcsr04 basladi (cm, 5 olcumun ortancasi)"));
}

void loop() {
  unsigned long d[5];
  for (uint8_t i = 0; i < 5; i++) {
    d[i] = olcUs();
    delay(60);                                 // yankılar karışmasın
  }
  for (uint8_t i = 1; i < 5; i++) {            // küçükten büyüğe sırala
    unsigned long x = d[i];
    int8_t j = i - 1;
    while (j >= 0 && d[j] > x) { d[j + 1] = d[j]; j--; }
    d[j + 1] = x;
  }
  unsigned long us = d[2];
  if (us == 0) {
    Serial.println(F("yanit yok"));
  } else {
    Serial.print(F("mesafe="));
    Serial.print(us / 58.0, 1);                // ses hızı: 1 cm gidiş-dönüş ~58 us
    Serial.println(F(" cm"));
  }
}
