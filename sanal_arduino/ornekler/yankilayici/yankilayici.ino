// Sanal Arduino doğrulama programı: seri porttan gelen her baytı aynen geri yollar.
// Beklenen: gönderilen satırlar (64 baytlıklar dahil) bayt kaybı olmadan geri gelir.

void setup() {
  Serial.begin(115200);
}

void loop() {
  while (Serial.available() > 0) {
    Serial.write(Serial.read());
  }
}
