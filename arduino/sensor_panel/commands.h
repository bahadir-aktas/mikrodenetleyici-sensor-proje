// Bilgisayardan gelen satırların işlenmesi: ping ($P) ve komutlar ($C) (docs/protokol.md 5.1, 5.2).
// Davranış sahte Arduino ile aynı (sahte_arduino/sahte_arduino.py _handle_line, _apply).
#pragma once

#include "config.h"
#include "protocol.h"

// Tamamlanmış bir satırı işler (LineStatus::READY).
void handleLine(char *line);

// 48 karakteri aşan satır (LineStatus::TOO_LONG); line ilk 48 karakteri tutar.
void handleTooLong(char *line);
