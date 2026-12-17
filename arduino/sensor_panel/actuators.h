// LED ve fan: şu anki değerler (veri mesajında gerçek durum) ve mod.
#pragma once

#include "config.h"

void actuatorsBegin();               // açılış: LED 0, fan 0, mod manuel (protokol 7)
void setLed(uint8_t value);
void setFan(uint8_t value);
uint8_t ledValue();
uint8_t fanValue();
char currentMode();                  // 'M' ya da 'A'
void setMode(char value);            // MODE_MANUAL ya da MODE_AUTO (otomatik kural M4'te)
