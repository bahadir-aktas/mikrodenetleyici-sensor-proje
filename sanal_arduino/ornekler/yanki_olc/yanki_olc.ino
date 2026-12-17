// Sanal Arduino doğrulama programı: HC-SR04'ü 70 ms'de bir tetikler (D7), yankı süresini (D8) yazar.
// Beklenen: 50 cm → ≈2900 µs (±%2); yankı yoksa 0 (pulseIn zaman aşımı).

const uint8_t TRIG_PIN = 7;
const uint8_t ECHO_PIN = 8;
const unsigned long MEASURE_INTERVAL_MS = 70;
const unsigned long ECHO_TIMEOUT_US = 25000;
unsigned long lastMeasureMs = 0;

void setup() {
  Serial.begin(115200);
  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);
  digitalWrite(TRIG_PIN, LOW);
}

void loop() {
  unsigned long now = millis();
  if (now - lastMeasureMs >= MEASURE_INTERVAL_MS) {
    lastMeasureMs = now;
    digitalWrite(TRIG_PIN, LOW);
    delayMicroseconds(2);
    digitalWrite(TRIG_PIN, HIGH);
    delayMicroseconds(10);
    digitalWrite(TRIG_PIN, LOW);
    unsigned long echoUs = pulseIn(ECHO_PIN, HIGH, ECHO_TIMEOUT_US);
    Serial.print("ECHO=");
    Serial.println(echoUs);
  }
}
