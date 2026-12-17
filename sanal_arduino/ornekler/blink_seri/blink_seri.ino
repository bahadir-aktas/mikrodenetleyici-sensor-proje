// Sanal Arduino doğrulama programı: D13 her 250 ms'de değişir, her saniye bir satır yazılır.
// Beklenen: seri porttan "TICK 0", "TICK 1", ... ; kontrol portunda d13 0/1 değişir.

const unsigned long BLINK_INTERVAL_MS = 250;
const unsigned long LINE_INTERVAL_MS = 1000;
const uint8_t LED_PIN = 13;

unsigned long lastBlinkMs = 0;
unsigned long lastLineMs = 0;
unsigned long lineCount = 0;
bool ledOn = false;

void setup() {
  pinMode(LED_PIN, OUTPUT);
  Serial.begin(115200);
}

void loop() {
  unsigned long now = millis();
  if (now - lastBlinkMs >= BLINK_INTERVAL_MS) {
    lastBlinkMs = now;
    ledOn = !ledOn;
    digitalWrite(LED_PIN, ledOn ? HIGH : LOW);
  }
  if (now - lastLineMs >= LINE_INTERVAL_MS) {
    lastLineMs = now;
    Serial.print("TICK ");
    Serial.println(lineCount++);
  }
}
