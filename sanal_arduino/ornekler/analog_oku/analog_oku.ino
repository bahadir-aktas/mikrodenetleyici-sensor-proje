// Sanal Arduino doğrulama programı: A0 ve A1'i 50 ms'de bir okuyup "A0=<değer> A1=<değer>" yazar.
// Beklenen: 0,25 V → ≈51, 2,5 V → ≈512, 5 V → 1023 (±1).

const unsigned long READ_INTERVAL_MS = 50;
unsigned long lastReadMs = 0;

void setup() {
  Serial.begin(115200);
}

void loop() {
  unsigned long now = millis();
  if (now - lastReadMs >= READ_INTERVAL_MS) {
    lastReadMs = now;
    int a0 = analogRead(A0);
    int a1 = analogRead(A1);
    Serial.print("A0=");
    Serial.print(a0);
    Serial.print(" A1=");
    Serial.println(a1);
  }
}
