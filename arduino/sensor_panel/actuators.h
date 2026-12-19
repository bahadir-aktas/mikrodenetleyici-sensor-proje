// Kartın kontrol durumu: LED, fan, mod, otomatik kurallar, güvenli durum ve veri hızı.
// Davranış: docs/protokol.md 5.1 (güvenli durum), 5.2 (kurallar, mod değişimi), 7 (açılış ayarları).
#pragma once

#include "config.h"
#include "sensors.h"

void actuatorsBegin(unsigned long nowMs);   // açılış ayarları; güvenli durum sayacı buradan başlar

// --- Çıkışlar ve mod ---
void setLed(uint8_t value);
void setFan(uint8_t value);
uint8_t ledValue();
uint8_t fanValue();
void setRgb(uint8_t r, uint8_t g, uint8_t b);   // durum LED'i; her modda (bilgisayarın göstergesi)
void setBuzzer(bool on);                       // aktif buzzer; her modda
char currentMode();                         // MODE_MANUAL ya da MODE_AUTO
void setMode(char value, const SensorReadings &now);   // otomatiğe geçince kural hemen uygulanır

// --- Otomatik kurallar ---
void setTempRule(int32_t onMilli, int32_t offMilli, const SensorReadings &now);
void setLightRule(uint8_t onPct, uint8_t offPct, const SensorReadings &now);
void applyAutoRule(const SensorReadings &now);         // yalnız otomatik modda bir şey yapar

// --- Güvenli durum ---
void noteValidMessage(unsigned long nowMs);  // geçerli satır geldi (güvenli durumdan çıkış: $E,21)
void failsafeUpdate(unsigned long nowMs);    // 3 sn sessizlik → $E,20; manuelde LED/fan 0

// --- Veri hızı ---
void setDataRate(uint8_t hz);
unsigned long dataPeriodUs();
