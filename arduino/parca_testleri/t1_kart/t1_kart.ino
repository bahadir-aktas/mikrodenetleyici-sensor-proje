// t1_kart: yükleme ve seri bağlantı denemesi.
// Beklenen: kart üstündeki "L" ışığı saniyede bir yanıp söner, seri ekranda sayaç artar.
void setup() {
  pinMode(LED_BUILTIN, OUTPUT);
  Serial.begin(115200);
  Serial.println(F("t1_kart basladi"));
}

void loop() {
  static unsigned long sayac = 0;
  digitalWrite(LED_BUILTIN, HIGH);
  delay(500);
  digitalWrite(LED_BUILTIN, LOW);
  delay(500);
  Serial.print(F("kart calisiyor, sayac="));
  Serial.println(++sayac);
}
