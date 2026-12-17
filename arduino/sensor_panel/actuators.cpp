// LED (D6) ve fan (D5 PWM; L9110 için D4 sürekli LOW). Pin planı: docs/baglam-paketi.md bölüm 3.
#include "actuators.h"

static uint8_t led = 0;
static uint8_t fan = 0;
static char mode = MODE_MANUAL;

void actuatorsBegin() {
  pinMode(PIN_LED, OUTPUT);
  pinMode(PIN_FAN_PWM, OUTPUT);
  pinMode(PIN_FAN_DIR, OUTPUT);
  digitalWrite(PIN_FAN_DIR, LOW);
  setLed(0);
  setFan(0);
  mode = MODE_MANUAL;
}

void setMode(char value) { mode = value; }

void setLed(uint8_t value) {
  led = value;
  analogWrite(PIN_LED, value);
}

void setFan(uint8_t value) {
  fan = value;
  analogWrite(PIN_FAN_PWM, value);
}

uint8_t ledValue() { return led; }
uint8_t fanValue() { return fan; }
char currentMode() { return mode; }
