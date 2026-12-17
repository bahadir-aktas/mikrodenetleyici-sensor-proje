// Sensör okuma: sıcaklık (LM35, A0), ışık (LDR, A1), mesafe (HC-SR04, D7/D8).
// Değerler onda bir birimle tutulur (24.9 °C → 249); ölçülemeyen değer NO_VALUE.
#pragma once

#include "config.h"

struct SensorReadings {
  int16_t tempX10;     // onda bir °C
  int16_t lightPct;    // 0-100
  int16_t distX10;     // onda bir cm
  uint8_t errorMask;   // MASK_TEMP | MASK_LIGHT | MASK_DIST
};

void sensorsBegin();

// Her loop() turunda çağrılır: zamanı geldiyse örnek alır (sıcaklık/ışık 10 ms, mesafe 70 ms).
// Yeni örnek alındıysa true (otomatik kural o zaman yeniden değerlendirilir).
bool sensorsUpdate(unsigned long nowMs);

// Veri mesajı için anlık değerler (sıcaklık ve ışık o an okunur, mesafe son ölçüm).
SensorReadings sensorsRead();
