// LED (D6), fan (D5 PWM; L9110 için D4 sürekli LOW), RGB (D9-D11), buzzer (D12), mod, otomatik kurallar, güvenli durum, veri hızı.
// Pin planı: docs/baglam-paketi.md bölüm 3. Davranış sahte Arduino ile aynı (_Board.apply_rule, _tick).
#include "actuators.h"
#include "protocol.h"

static uint8_t led = 0;
static uint8_t fan = 0;
static char mode = MODE_MANUAL;
static int32_t tempOnMilli = THR_TEMP_ON_DEFAULT;
static int32_t tempOffMilli = THR_TEMP_OFF_DEFAULT;
static uint8_t lightOnPct = THR_LIGHT_ON_DEFAULT;
static uint8_t lightOffPct = THR_LIGHT_OFF_DEFAULT;
static bool failsafe = false;
static unsigned long lastValidMs = 0;
static unsigned long periodUs = 1000000UL / DEFAULT_RATE_HZ;

void actuatorsBegin(unsigned long nowMs) {
  pinMode(PIN_LED, OUTPUT);
  pinMode(PIN_FAN_PWM, OUTPUT);
  pinMode(PIN_RGB_R, OUTPUT);
  pinMode(PIN_RGB_G, OUTPUT);
  pinMode(PIN_RGB_B, OUTPUT);
  pinMode(PIN_BUZZER, OUTPUT);
  if (FAN_DRIVER_L9110) {
    pinMode(PIN_FAN_DIR, OUTPUT);
    digitalWrite(PIN_FAN_DIR, LOW);
  }
  setLed(0);
  setFan(0);
  setRgb(0, 0, 0);
  setBuzzer(false);
  mode = MODE_MANUAL;
  lastValidMs = nowMs;
}

void setLed(uint8_t value) {
  led = value;
  analogWrite(PIN_LED, value);
}

void setFan(uint8_t value) {
  fan = value;
  analogWrite(PIN_FAN_PWM, value);
}

static void writeRgbPin(uint8_t pin, uint8_t value) {
  analogWrite(pin, RGB_COMMON_ANODE ? (uint8_t)(PWM_MAX - value) : value);
}

void setRgb(uint8_t r, uint8_t g, uint8_t b) {
  writeRgbPin(PIN_RGB_R, r);
  writeRgbPin(PIN_RGB_G, g);
  writeRgbPin(PIN_RGB_B, b);
}

void setBuzzer(bool on) { digitalWrite(PIN_BUZZER, on ? HIGH : LOW); }

uint8_t ledValue() { return led; }
uint8_t fanValue() { return fan; }
char currentMode() { return mode; }

// Açma sınırının ötesinde aç, kapama sınırının ötesinde kapat, arada koru; ölçülemeyen değerde koru.
void applyAutoRule(const SensorReadings &now) {
  if (mode != MODE_AUTO) return;
  if (now.tempX10 != NO_VALUE) {
    int32_t tempMilli = (int32_t)now.tempX10 * 100;
    if (tempMilli >= tempOnMilli) {
      if (fan != AUTO_FULL) setFan(AUTO_FULL);
    } else if (tempMilli <= tempOffMilli) {
      if (fan != 0) setFan(0);
    }
  }
  if (now.lightPct != NO_VALUE) {
    if (now.lightPct <= lightOnPct) {
      if (led != AUTO_FULL) setLed(AUTO_FULL);
    } else if (now.lightPct >= lightOffPct) {
      if (led != 0) setLed(0);
    }
  }
}

void setMode(char value, const SensorReadings &now) {
  mode = value;
  applyAutoRule(now);                // otomatikten manuele geçişte çıkışlar olduğu gibi kalır
}

void setTempRule(int32_t onMilli, int32_t offMilli, const SensorReadings &now) {
  tempOnMilli = onMilli;
  tempOffMilli = offMilli;
  applyAutoRule(now);
}

void setLightRule(uint8_t onPct, uint8_t offPct, const SensorReadings &now) {
  lightOnPct = onPct;
  lightOffPct = offPct;
  applyAutoRule(now);
}

void noteValidMessage(unsigned long nowMs) {
  lastValidMs = nowMs;
  if (failsafe) {
    failsafe = false;                // LED/fan kapalı kalır, eski değerlerine dönmez
    sendEvent(EVENT_FAILSAFE_OFF, F("FAILSAFE_OFF"));
  }
}

void failsafeUpdate(unsigned long nowMs) {
  if (failsafe || nowMs - lastValidMs < FAILSAFE_MS) return;
  failsafe = true;
  sendEvent(EVENT_FAILSAFE_ON, F("FAILSAFE_ON"));
  setRgb(0, 0, 0);                   // bilgisayarın göstergeleri eskidi: her modda kapanır
  setBuzzer(false);
  if (mode == MODE_MANUAL) {         // otomatikte kural çalışmaya devam eder
    setLed(0);
    setFan(0);
  }
}

void setDataRate(uint8_t hz) { periodUs = 1000000UL / hz; }
unsigned long dataPeriodUs() { return periodUs; }
