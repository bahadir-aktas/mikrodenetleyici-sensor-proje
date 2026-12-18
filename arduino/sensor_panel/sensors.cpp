// Sensör okuma, filtreler ve hata kararı (docs/protokol.md 5.1 $D ve $E, bölüm 10).
//
// Sıcaklık ve ışık 10 ms'de bir, mesafe 70 ms'de bir örneklenir; $D bunların son filtreli değerini
// yazar (gönderim hızından bağımsız). Hata kararı tek örneğe dayanmaz:
// - Sıcaklık: art arda 3 geçersiz örnek (2,0-110,0 dışı) → TEMP_FAIL; art arda 3 geçerli → SENSOR_OK.
//   Ortalama yalnız geçerli örneklerden; kopma anında 25 ile 0 arasında sahte bir değer görünmez.
// - Işık: ham değer 1 sn boyunca 0-2 ya da 1021-1023 → LIGHT_FAIL; uç değerden çıkınca SENSOR_OK.
// - Mesafe: art arda 3 ölçüm yankısız ya da aralık dışı (≈210 ms) → ECHO_TIMEOUT; geçerli ölçümde SENSOR_OK.
//   Değer son 5 geçerli ölçümün medyanı: tek ölçümlük sıçrama geçmez (ARD-08).
#include "sensors.h"
#include "protocol.h"

// --- Sıcaklık ---
static int16_t tempSamples[TEMP_AVG_SAMPLES];
static uint8_t tempCount = 0;          // tampondaki geçerli örnek sayısı
static uint8_t tempNext = 0;
static uint8_t tempStreak = 0;         // duruma aykırı art arda örnek sayısı
static bool tempFailed = false;

// --- Işık ---
static int16_t lightPct = NO_VALUE;
static bool lightExtreme = false;
static unsigned long lightExtremeSinceMs = 0;
static bool lightFailed = false;

// --- Mesafe ---
static int16_t distSamples[DIST_MEDIAN_SAMPLES];
static uint8_t distCount = 0;
static uint8_t distNext = 0;
static uint8_t distStreak = 0;
static bool distFailed = false;

static unsigned long lastSampleMs = 0;
static unsigned long lastDistMs = 0;
static bool started = false;

void sensorsBegin() {
  pinMode(PIN_TRIG, OUTPUT);
  digitalWrite(PIN_TRIG, LOW);
  pinMode(PIN_ECHO, INPUT);
}

// ECHO pininin `level`'den çıkmasını bekler; `start`'tan beri ECHO_TIMEOUT_US geçerse false.
static bool waitEchoLeaves(uint8_t level, unsigned long start) {
  while (digitalRead(PIN_ECHO) == level) {
    rxPump();                                      // beklerken gelen baytlar kaybolmasın
    if (micros() - start >= ECHO_TIMEOUT_US) return false;
  }
  return true;
}

// Yankı darbesinin süresi (µs); zaman aşımında 0. pulseInLong(PIN_ECHO, HIGH, ECHO_TIMEOUT_US) ile
// aynı mantık (önceki darbe bitsin → yükselen kenar → düşen kenar, süre micros() ile; pulseIn gibi
// döngü sayarak ölçmez, kesmeler sonucu kısaltmaz: kararlar.md 2026-12-17 20:49), ama beklerken
// rxPump() çağırır: en çok 25 ms'lik beklemede Uno'nun 63 baytlık alma tamponu taşmaz
// (Faz 7 incelemesi bulgu 3). Döngü turu birkaç µs: çözünürlük ≈0,1–0,2 cm.
static unsigned long echoPulseUs() {
  const unsigned long start = micros();
  if (!waitEchoLeaves(HIGH, start)) return 0;
  if (!waitEchoLeaves(LOW, start)) return 0;
  const unsigned long rise = micros();
  if (!waitEchoLeaves(HIGH, start)) return 0;
  return micros() - rise;
}

// Tek mesafe ölçümü: en çok ECHO_TIMEOUT_US bekler (zaman aşımında NO_VALUE).
static int16_t measureDistanceX10() {
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(TRIG_PULSE_US);
  digitalWrite(PIN_TRIG, LOW);
  unsigned long echoUs = echoPulseUs();
  if (echoUs == 0) return NO_VALUE;
  uint32_t x10 = (echoUs * 100UL + ECHO_US_PER_CM_X10 / 2) / ECHO_US_PER_CM_X10;  // µs → onda bir cm
  if (x10 < (uint32_t)DIST_MIN_X10 || x10 > (uint32_t)DIST_MAX_X10) return NO_VALUE;
  return (int16_t)x10;
}

// Bozuk/düzgün durumunu art arda örnek sayısıyla günceller; durum değiştiyse true.
static bool confirmState(bool sampleBad, bool &failed, uint8_t &streak) {
  if (sampleBad != failed) {
    if (++streak >= FAIL_CONFIRM_SAMPLES) {
      failed = sampleBad;
      streak = 0;
      return true;
    }
  } else {
    streak = 0;
  }
  return false;
}

// Analog girişi iki kez okur, ilkini atar. Uno'nun ADC'si tek kanallıdır: kanal değişince ilk okuma
// bir önceki kanalın gerilimine doğru kayar (gerçek kartta A1'den sonra A0: ham 31, doğrusu 44;
// Faz 9, 2026-12-18). İkinci okuma ≈110 µs sürer.
static uint16_t readAnalogSettled(uint8_t pin) {
  analogRead(pin);
  return (uint16_t)analogRead(pin);
}

static void sampleTemperature() {
  uint32_t raw = (uint32_t)readAnalogSettled(PIN_TEMP);
  int16_t x10 = (int16_t)((raw * VREF_MV + ADC_MAX / 2) / ADC_MAX);   // mV = onda bir °C
  bool bad = x10 < TEMP_MIN_X10 || x10 > TEMP_MAX_X10;
  if (!bad) {
    tempSamples[tempNext] = x10;
    tempNext = (uint8_t)((tempNext + 1) % TEMP_AVG_SAMPLES);
    if (tempCount < TEMP_AVG_SAMPLES) tempCount++;
  }
  if (confirmState(bad, tempFailed, tempStreak)) {
    if (tempFailed) {
      tempCount = 0;                     // düzelince ortalama yeni örneklerle başlasın
      tempNext = 0;
      sendEvent(EVENT_TEMP_FAIL, F("TEMP_FAIL"));
    } else {
      sendEvent(EVENT_SENSOR_OK, F("SENSOR_OK"));
    }
  }
}

static void sampleLight(unsigned long nowMs) {
  uint16_t raw = readAnalogSettled(PIN_LIGHT);
  lightPct = (int16_t)(((uint32_t)raw * 100UL + ADC_MAX / 2) / ADC_MAX);
  bool extreme = raw <= LIGHT_RAW_LOW_MAX || raw >= LIGHT_RAW_HIGH_MIN;
  if (extreme && !lightExtreme) lightExtremeSinceMs = nowMs;
  lightExtreme = extreme;
  bool bad = extreme && nowMs - lightExtremeSinceMs >= LIGHT_FAIL_MS;
  if (bad != lightFailed) {
    lightFailed = bad;
    if (bad) sendEvent(EVENT_LIGHT_FAIL, F("LIGHT_FAIL"));
    else sendEvent(EVENT_SENSOR_OK, F("SENSOR_OK"));
  }
}

static void sampleDistance() {
  int16_t x10 = measureDistanceX10();
  bool bad = x10 == NO_VALUE;
  if (!bad) {
    distSamples[distNext] = x10;
    distNext = (uint8_t)((distNext + 1) % DIST_MEDIAN_SAMPLES);
    if (distCount < DIST_MEDIAN_SAMPLES) distCount++;
  }
  // Düzelme tek geçerli ölçümle (yankı geldiyse sensör bağlı); bozulma art arda 3 ölçümle.
  if (distFailed && !bad) {
    distFailed = false;
    distStreak = 0;
    sendEvent(EVENT_SENSOR_OK, F("SENSOR_OK"));
  } else if (confirmState(bad, distFailed, distStreak) && distFailed) {
    distCount = 0;
    distNext = 0;
    sendEvent(EVENT_ECHO_TIMEOUT, F("ECHO_TIMEOUT"));
  }
}

bool sensorsUpdate(unsigned long nowMs) {
  bool sampled = false;
  if (!started || nowMs - lastSampleMs >= SAMPLE_PERIOD_MS) {
    lastSampleMs = nowMs;
    sampleTemperature();
    sampleLight(nowMs);
    sampled = true;
  }
  if (!started || nowMs - lastDistMs >= DIST_PERIOD_MS) {
    lastDistMs = nowMs;
    sampleDistance();
    sampled = true;
  }
  started = true;
  return sampled;
}

static int16_t averageTemp() {
  if (tempFailed || tempCount == 0) return NO_VALUE;
  int32_t sum = 0;
  for (uint8_t i = 0; i < tempCount; i++) sum += tempSamples[i];
  return (int16_t)((sum + tempCount / 2) / tempCount);
}

static int16_t medianDistance() {
  if (distFailed || distCount == 0) return NO_VALUE;
  int16_t sorted[DIST_MEDIAN_SAMPLES];
  for (uint8_t i = 0; i < distCount; i++) {           // ekleme sıralaması (en çok 5 öğe)
    int16_t v = distSamples[i];
    uint8_t j = i;
    while (j > 0 && sorted[j - 1] > v) {
      sorted[j] = sorted[j - 1];
      j--;
    }
    sorted[j] = v;
  }
  return sorted[distCount / 2];
}

SensorReadings sensorsRead() {
  SensorReadings r;
  r.tempX10 = averageTemp();
  r.lightPct = lightFailed ? NO_VALUE : lightPct;
  r.distX10 = medianDistance();
  r.errorMask = 0;
  if (r.tempX10 == NO_VALUE) r.errorMask |= MASK_TEMP;
  if (lightFailed) r.errorMask |= MASK_LIGHT;
  if (r.distX10 == NO_VALUE) r.errorMask |= MASK_DIST;
  return r;
}
