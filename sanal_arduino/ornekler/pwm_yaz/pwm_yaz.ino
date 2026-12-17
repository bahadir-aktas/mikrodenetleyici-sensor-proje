// Sanal Arduino doğrulama programı: "<pin> <değer>" satırı gelince analogWrite(pin, değer) yapar, "OK" yazar.
// Beklenen: kontrol portu D5/D6 için aynı PWM değerlerini (0/128/255) bildirir.

const size_t LINE_MAX = 16;
char line[LINE_MAX];
size_t lineLength = 0;

void setup() {
  Serial.begin(115200);
  pinMode(5, OUTPUT);
  pinMode(6, OUTPUT);
}

void handleLine() {
  int pin = 0;
  int value = 0;
  if (sscanf(line, "%d %d", &pin, &value) == 2) {
    analogWrite(pin, value);
    Serial.println("OK");
  } else {
    Serial.println("ERR");
  }
}

void loop() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n') {
      line[lineLength] = '\0';
      handleLine();
      lineLength = 0;
    } else if (lineLength < LINE_MAX - 1) {
      line[lineLength++] = c;
    }
  }
}
