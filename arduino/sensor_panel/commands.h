// Bilgisayardan gelen satırların işlenmesi: ping ($P) ve komutlar ($C).
// M1: yalnız ping. Komutlar ve ret kodları Faz 7 M3'te (docs/protokol.md 5.2).
#pragma once

#include "config.h"
#include "protocol.h"

// Tamamlanmış bir satırı işler (READY).
void handleLine(char *line);

// 48 karakteri aşan satır (TOO_LONG).
void handleTooLong();
