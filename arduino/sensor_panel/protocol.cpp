// Mesaj biçimi uygulaması (docs/protokol.md bölüm 3, 10).
#include "protocol.h"

uint8_t checksumOf(const char *body, uint8_t length) {
  uint8_t x = 0;
  for (uint8_t i = 0; i < length; i++) x ^= (uint8_t)body[i];
  return x;
}

static char hexDigit(uint8_t nibble) {
  return nibble < 10 ? (char)('0' + nibble) : (char)('A' + nibble - 10);
}

static int8_t hexValue(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  return -1;                                       // küçük harf kabul edilmez (protokol 10: büyük harf)
}

// --- LineBuilder ---

void LineBuilder::begin(char type) {
  length_ = 0;
  put(type);
}

void LineBuilder::put(char c) {
  // Satır sonu, '$', '*' ve 2 hane kod için yer bırakılır; taşan karakter yazılmaz.
  if (length_ < OUT_MAX_LEN - 4) body_[length_++] = c;
}

void LineBuilder::putUInt(uint32_t value) {
  char digits[10];
  uint8_t n = 0;
  do {
    digits[n++] = (char)('0' + value % 10);
    value /= 10;
  } while (value > 0);
  while (n > 0) put(digits[--n]);
}

void LineBuilder::separator() { put(','); }

void LineBuilder::addUInt(uint32_t value) {
  separator();
  putUInt(value);
}

void LineBuilder::addTenths(int16_t valueX10) {
  separator();
  if (valueX10 == NO_VALUE) return;
  int32_t v = valueX10;
  if (v < 0) {
    put('-');
    v = -v;
  }
  putUInt((uint32_t)(v / 10));
  put('.');
  put((char)('0' + v % 10));
}

void LineBuilder::addInt(int16_t value) {
  separator();
  if (value == NO_VALUE) return;
  int32_t v = value;
  if (v < 0) {
    put('-');
    v = -v;
  }
  putUInt((uint32_t)v);
}

void LineBuilder::addChar(char value) {
  separator();
  put(value);
}

void LineBuilder::addText(const char *text) {
  separator();
  while (*text) put(*text++);
}

void LineBuilder::addText(const __FlashStringHelper *text) {
  separator();
  const char *p = reinterpret_cast<const char *>(text);
  for (char c = (char)pgm_read_byte(p); c != '\0'; c = (char)pgm_read_byte(++p)) put(c);
}

void sendEvent(uint8_t code, const __FlashStringHelper *name) {
  LineBuilder out;
  out.begin('E');
  out.addUInt(code);
  out.addText(name);
  out.send();
}

void LineBuilder::send() {
  uint8_t sum = checksumOf(body_, length_);
  Serial.write('$');
  Serial.write((const uint8_t *)body_, length_);
  Serial.write('*');
  Serial.write(hexDigit(sum >> 4));
  Serial.write(hexDigit(sum & 0x0F));
  Serial.write('\n');
}

// --- LineReader ---

LineStatus LineReader::feed(char c) {
  if (c == '\r') return LineStatus::NONE;          // "\r\n" de kabul (protokol 2)
  if (c == '\n') {
    bool tooLong = overflow_;
    buffer_[length_] = '\0';
    length_ = 0;
    overflow_ = false;
    return tooLong ? LineStatus::TOO_LONG : LineStatus::READY;
  }
  if (length_ < CMD_MAX_LEN) {
    buffer_[length_++] = c;
  } else {
    overflow_ = true;                               // satır sonuna kadar gelenler atılır
  }
  return LineStatus::NONE;
}

// --- Gelen satırı bölme ---

bool splitLine(char *line, IncomingLine &out) {
  out.count = 0;
  out.checksumOk = false;
  out.tooManyFields = false;
  if (line[0] != '$') return false;
  char *body = line + 1;
  char *star = strchr(body, '*');
  if (star == nullptr) return false;
  int8_t high = hexValue(star[1]);
  int8_t low = high < 0 ? -1 : hexValue(star[2]);
  if (low < 0 || star[3] != '\0') return false;
  out.checksumOk = checksumOf(body, (uint8_t)(star - body)) == (uint8_t)((high << 4) | low);
  *star = '\0';

  char *start = body;
  while (true) {
    char *comma = strchr(start, ',');
    if (out.count < MAX_FIELDS) {
      out.fields[out.count++] = start;
    } else {
      out.tooManyFields = true;
    }
    if (comma == nullptr) break;
    *comma = '\0';
    start = comma + 1;
  }
  return true;
}

bool parseDigits(const char *text, uint32_t &value) {
  if (*text == '\0') return false;
  uint32_t v = 0;
  for (; *text; text++) {
    if (*text < '0' || *text > '9') return false;
    if (v < DIGITS_SATURATE) v = v * 10 + (uint32_t)(*text - '0');
  }
  value = v < DIGITS_SATURATE ? v : DIGITS_SATURATE;
  return true;
}

bool parseMilli(const char *text, int32_t &value) {
  const char *dot = strchr(text, '.');
  uint32_t whole;
  if (dot == nullptr) {
    if (!parseDigits(text, whole)) return false;
    value = (int32_t)(whole * 1000UL);
    return true;
  }
  if (dot == text || dot[1] == '\0') return false;          // ".5" ve "5." geçersiz
  whole = 0;
  for (const char *p = text; p < dot; p++) {
    if (*p < '0' || *p > '9') return false;
    if (whole < DIGITS_SATURATE) whole = whole * 10 + (uint32_t)(*p - '0');
  }
  if (whole > DIGITS_SATURATE) whole = DIGITS_SATURATE;
  uint32_t fraction = 0;
  uint8_t places = 0;
  for (const char *p = dot + 1; *p; p++) {
    if (*p < '0' || *p > '9') return false;
    if (places < 3) {
      fraction = fraction * 10 + (uint32_t)(*p - '0');
      places++;
    }
  }
  while (places < 3) {
    fraction *= 10;
    places++;
  }
  value = (int32_t)(whole * 1000UL + fraction);
  return true;
}
