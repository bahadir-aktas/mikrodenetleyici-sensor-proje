// Gelen satırların işlenmesi (docs/protokol.md 5.1 $P cevabı, 5.2).
#include "commands.h"

const uint32_t MAX_ID = 65535;

// $P,<numara> → hemen $P,<numara>,<millis> ($D ile aynı millis() saati: veri yaşı OLC-05).
static void handlePing(const IncomingLine &in) {
  uint32_t id;
  if (in.count != 2 || !parseUInt(in.fields[1], MAX_ID, id)) return;
  LineBuilder out;
  out.begin('P');
  out.addUInt(id);
  out.addUInt(millis());
  out.send();
}

void handleLine(char *line) {
  IncomingLine in;
  if (!splitLine(line, in)) return;                // '$' ya da '*KOD' yok: çöp satır
  if (!in.checksumOk || in.tooManyFields) return;  // M3: komutsa ERR,3 cevabı
  if (strcmp(in.fields[0], "P") == 0) handlePing(in);
}

void handleTooLong() {
  // M3: komut satırıysa ERR,4 cevabı.
}
