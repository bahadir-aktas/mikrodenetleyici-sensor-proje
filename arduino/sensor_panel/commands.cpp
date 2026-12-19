// Gelen satırların işlenmesi (docs/protokol.md 5.1 $A ve $P cevabı, 5.2 komutlar).
//
// Kurallar (sahte Arduino ile aynı):
// - Son '$'dan önceki karakterler çöp sayılır.
// - Komut satırı ("$C" ile başlayan) bozuksa da cevap verilir: doğrulama kodu yok/tutmuyor → ERR,3,
//   48 karakteri aşıyor → ERR,4, alanlar hatalı → ERR,2. Numara okunabildiyse o numarayla, yoksa 0.
// - Bozuk ping ve bilinmeyen türler sessizce atılır.
// - Komutta önce değer, sonra aralık, en son mod denetlenir.
#include "commands.h"
#include "actuators.h"

// "$C,<1-5 rakam>" ardından ',' '*' ya da satır sonu → numara (1-65535); okunamazsa 0.
static uint16_t readableCmdId(const char *msg) {
  if (strncmp(msg, "$C,", 3) != 0) return 0;
  const char *p = msg + 3;
  uint32_t id = 0;
  uint8_t digits = 0;
  while (*p >= '0' && *p <= '9' && digits < 6) {
    id = id * 10 + (uint32_t)(*p - '0');
    p++;
    digits++;
  }
  if (digits == 0 || digits > 5) return 0;
  if (*p != ',' && *p != '*' && *p != '\0') return 0;
  return (id >= CMD_ID_MIN && id <= CMD_ID_MAX) ? (uint16_t)id : 0;
}

static void sendAck(uint16_t id, uint8_t reason) {
  LineBuilder out;
  out.begin('A');
  out.addUInt(id);
  if (reason == ACK_OK) {
    out.addText(F("OK"));
  } else {
    out.addText(F("ERR"));
    out.addUInt(reason);
  }
  out.send();
}

// Komut adı biçimi: büyük harfle başlar, büyük harf ve '_' (bilgisayardaki _NAME_RE ile aynı).
static bool validName(const char *name) {
  if (*name < 'A' || *name > 'Z') return false;
  for (; *name; name++) {
    if (!((*name >= 'A' && *name <= 'Z') || *name == '_')) return false;
  }
  return true;
}

// LED / FAN: tek değer 0-255; otomatik modda reddedilir.
static uint8_t applyLevel(const IncomingLine &in, bool isLed) {
  uint32_t level;
  if (in.tooManyFields || in.count != 4 || !parseDigits(in.fields[3], level)) return REASON_BAD_VALUE;
  if (level > PWM_MAX) return REASON_OUT_OF_RANGE;
  if (currentMode() == MODE_AUTO) return REASON_AUTO_MODE;
  if (isLed) setLed((uint8_t)level);
  else setFan((uint8_t)level);
  return ACK_OK;
}

// MODE: M ya da A; otomatiğe geçince kural hemen uygulanır.
static uint8_t applyMode(const IncomingLine &in) {
  if (in.tooManyFields || in.count != 4) return REASON_BAD_VALUE;
  const char *value = in.fields[3];
  if (value[1] != '\0' || (value[0] != MODE_MANUAL && value[0] != MODE_AUTO)) return REASON_BAD_VALUE;
  setMode(value[0], sensorsRead());
  return ACK_OK;
}

// THR,T,açma,kapama (sıcaklık; 2,0 ≤ kapama < açma ≤ 110,0) ya da THR,L,açma,kapama (ışık, tam sayı;
// 0 ≤ açma < kapama ≤ 100). Otomatik moddaysa yeni kural hemen uygulanır.
static uint8_t applyThreshold(const IncomingLine &in) {
  if (in.tooManyFields || in.count != 6) return REASON_BAD_VALUE;
  const char *kind = in.fields[3];
  if (strcmp(kind, "T") == 0) {
    int32_t on, off;
    if (!parseMilli(in.fields[4], on) || !parseMilli(in.fields[5], off)) return REASON_BAD_VALUE;
    if (!(THR_TEMP_MIN <= off && off < on && on <= THR_TEMP_MAX)) return REASON_OUT_OF_RANGE;
    setTempRule(on, off, sensorsRead());
    return ACK_OK;
  }
  if (strcmp(kind, "L") == 0) {
    uint32_t on, off;
    if (!parseDigits(in.fields[4], on) || !parseDigits(in.fields[5], off)) return REASON_BAD_VALUE;
    if (!(on < off && off <= LIGHT_MAX_PCT)) return REASON_OUT_OF_RANGE;
    setLightRule((uint8_t)on, (uint8_t)off, sensorsRead());
    return ACK_OK;
  }
  return REASON_BAD_VALUE;
}

// RGB,kırmızı,yeşil,mavi (her biri 0-255) ve BUZ,0|1: bilgisayarın göstergeleri, her modda kabul.
static uint8_t applyRgb(const IncomingLine &in) {
  uint32_t v[3];
  if (in.tooManyFields || in.count != 6) return REASON_BAD_VALUE;
  for (uint8_t i = 0; i < 3; i++) {
    if (!parseDigits(in.fields[3 + i], v[i])) return REASON_BAD_VALUE;
  }
  for (uint8_t i = 0; i < 3; i++) {
    if (v[i] > PWM_MAX) return REASON_OUT_OF_RANGE;
  }
  setRgb((uint8_t)v[0], (uint8_t)v[1], (uint8_t)v[2]);
  return ACK_OK;
}

static uint8_t applyBuzzer(const IncomingLine &in) {
  uint32_t on;
  if (in.tooManyFields || in.count != 4 || !parseDigits(in.fields[3], on)) return REASON_BAD_VALUE;
  if (on > BUZZER_MAX) return REASON_OUT_OF_RANGE;
  setBuzzer(on == 1);
  return ACK_OK;
}

// RATE: saniyede 1-100 veri mesajı.
static uint8_t applyRate(const IncomingLine &in) {
  uint32_t hz;
  if (in.tooManyFields || in.count != 4 || !parseDigits(in.fields[3], hz)) return REASON_BAD_VALUE;
  if (hz < RATE_MIN_HZ || hz > RATE_MAX_HZ) return REASON_OUT_OF_RANGE;
  setDataRate((uint8_t)hz);
  return ACK_OK;
}

static uint8_t applyCommand(const IncomingLine &in) {
  const char *name = in.fields[2];
  if (strcmp(name, "LED") == 0) return applyLevel(in, true);
  if (strcmp(name, "FAN") == 0) return applyLevel(in, false);
  if (strcmp(name, "MODE") == 0) return applyMode(in);
  if (strcmp(name, "THR") == 0) return applyThreshold(in);
  if (strcmp(name, "RATE") == 0) return applyRate(in);
  if (strcmp(name, "RGB") == 0) return applyRgb(in);
  if (strcmp(name, "BUZ") == 0) return applyBuzzer(in);
  return REASON_UNKNOWN_COMMAND;
}

// $C,<numara>,<AD>,<değerler>: alanlar doğruysa uygular ve onaylar.
// Biçimi doğru her komut (değeri reddedilse de) "geçerli mesaj" sayılır (sahte Arduino ile aynı).
static void handleCommand(const IncomingLine &in, uint16_t readableId) {
  uint32_t id;
  if (in.count < 3 || !parseDigits(in.fields[1], id) || id < CMD_ID_MIN || id > CMD_ID_MAX
      || !validName(in.fields[2])) {
    sendAck(readableId, REASON_BAD_VALUE);
    return;
  }
  noteValidMessage(millis());                      // güvenli durumdaysa önce $E,21
  sendAck((uint16_t)id, applyCommand(in));
}

// $P,<numara> → hemen $P,<numara>,<millis> ($D ile aynı millis() saati: veri yaşı OLC-05).
static void handlePing(const IncomingLine &in) {
  uint32_t id;
  // Ping numarası komut numarasından geniş: 0..4294967295 (bilgisayar sıfırlamadan sayar; protokol 5.2)
  if (in.count != 2 || !parseUInt32(in.fields[1], id)) return;
  noteValidMessage(millis());
  LineBuilder out;
  out.begin('P');
  out.addUInt(id);
  out.addUInt(millis());
  out.send();
}

void handleLine(char *line) {
  char *msg = strrchr(line, '$');
  if (msg == nullptr) return;                      // '$' yok: çöp
  bool isCommand = strncmp(msg, "$C", 2) == 0;
  uint16_t readableId = readableCmdId(msg);        // splitLine satırı böldüğünden önce okunur
  IncomingLine in;
  if (!splitLine(msg, in) || !in.checksumOk) {
    if (isCommand) sendAck(readableId, REASON_BAD_CHECKSUM);
    return;
  }
  if (strcmp(in.fields[0], "C") == 0) handleCommand(in, readableId);
  else if (strcmp(in.fields[0], "P") == 0) handlePing(in);
  else if (isCommand) sendAck(readableId, REASON_BAD_VALUE);   // "$CX..." gibi bilinmeyen tür
}

void handleTooLong(char *line) {
  char *msg = strrchr(line, '$');
  if (msg != nullptr && strncmp(msg, "$C", 2) == 0) sendAck(readableCmdId(msg), REASON_TOO_LONG);
}
