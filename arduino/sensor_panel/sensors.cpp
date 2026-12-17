// Sensör okuma (docs/protokol.md bölüm 5.1 $D, bölüm 10 mesafe ve kopukluk notları).
#include "sensors.h"

static int16_t lastDistX10 = NO_VALUE;
static unsigned long lastDistMs = 0;
static bool distMeasured = false;

void sensorsBegin() {
  pinMode(PIN_TRIG, OUTPUT);
  digitalWrite(PIN_TRIG, LOW);
  pinMode(PIN_ECHO, INPUT);
}

// Tek mesafe ölçümü: en çok ECHO_TIMEOUT_US bekler (zaman aşımında 0 döner).
// pulseIn değil pulseInLong: pulseIn süreyi döngü sayarak ölçer, araya giren kesmeler (seri gönderim,
// millis zamanlayıcısı) sayımı kısaltır ve mesafe %4'e kadar kısa çıkıyordu. pulseInLong micros() ile
// ölçer (4 µs çözünürlük ≈ 0,07 cm); kesmelerden etkilenmez.
static int16_t measureDistanceX10() {
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(TRIG_PULSE_US);
  digitalWrite(PIN_TRIG, LOW);
  unsigned long echoUs = pulseInLong(PIN_ECHO, HIGH, ECHO_TIMEOUT_US);
  if (echoUs == 0) return NO_VALUE;
  uint32_t x10 = (echoUs * 100UL + ECHO_US_PER_CM_X10 / 2) / ECHO_US_PER_CM_X10;  // µs → onda bir cm
  if (x10 < (uint32_t)DIST_MIN_X10 || x10 > (uint32_t)DIST_MAX_X10) return NO_VALUE;
  return (int16_t)x10;
}

void sensorsUpdate(unsigned long nowMs) {
  if (distMeasured && nowMs - lastDistMs < DIST_PERIOD_MS) return;
  lastDistMs = nowMs;
  distMeasured = true;
  lastDistX10 = measureDistanceX10();
}

static int16_t readTempX10() {
  uint32_t raw = (uint32_t)analogRead(PIN_TEMP);
  int16_t x10 = (int16_t)((raw * VREF_MV + ADC_MAX / 2) / ADC_MAX);   // mV = onda bir °C
  if (x10 < TEMP_MIN_X10 || x10 > TEMP_MAX_X10) return NO_VALUE;
  return x10;
}

static int16_t readLightPct() {
  uint32_t raw = (uint32_t)analogRead(PIN_LIGHT);
  return (int16_t)((raw * 100UL + ADC_MAX / 2) / ADC_MAX);
}

SensorReadings sensorsRead() {
  SensorReadings r;
  r.tempX10 = readTempX10();
  r.lightPct = readLightPct();
  r.distX10 = distMeasured ? lastDistX10 : NO_VALUE;
  r.errorMask = 0;
  if (r.tempX10 == NO_VALUE) r.errorMask |= MASK_TEMP;
  if (r.distX10 == NO_VALUE) r.errorMask |= MASK_DIST;
  return r;
}
