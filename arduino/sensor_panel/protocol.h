// Mesaj biçimi: satır oluşturma, doğrulama kodu, gelen satırı parça parça toplama ve bölme.
// Kurallar: docs/protokol.md bölüm 3 ve 10. String kullanılmaz, sabit boyutlu char dizileri.
#pragma once

#include "config.h"

// '$' ile '*' arasındaki karakterlerin XOR'u (protokol 10).
uint8_t checksumOf(const char *body, uint8_t length);

// Giden satırı kurar: begin('D') → add...() → send(). Alanlar virgülle eklenir.
class LineBuilder {
public:
  void begin(char type);
  void addUInt(uint32_t value);
  void addTenths(int16_t valueX10);    // 1 ondalık (24.9); NO_VALUE → boş alan
  void addInt(int16_t value);          // tam sayı; NO_VALUE → boş alan
  void addChar(char value);
  void addText(const char *text);      // komut adı gibi RAM'deki metin
  void addText(const __FlashStringHelper *text);   // F("...") ile program belleğindeki sabit metin
  void send();                         // "$" + gövde + "*" + 2 hane kod + "\n"

private:
  void put(char c);
  void putUInt(uint32_t value);
  void separator();
  char body_[OUT_MAX_LEN + 1];
  uint8_t length_ = 0;
};

// Gelen bayt halkası. Uno'nun alma tamponu 63 bayt; kart beklerken (yankı ölçümü en çok 25 ms,
// dolu gönderim tamponu) 115200 baud'da ≈5,5 ms'de dolar ve fazlası kaybolur. Her bekleme döngüsü
// rxPump() çağırır; loop() baytları rxRead() ile buradan alır.
void rxPump();
bool rxAvailable();
char rxRead();

// $E,<kod>,<ad> (bir durum değişince bir kez; protokol 5.1).
void sendEvent(uint8_t code, const __FlashStringHelper *name);

// Gelen baytları her loop() turunda alır; '\n' gelince satırı verir (bekleyen döngü yok).
enum class LineStatus : uint8_t { NONE, READY, TOO_LONG };

class LineReader {
public:
  LineStatus feed(char c);
  char *line() { return buffer_; }     // READY sonrası geçerli; sonraki feed'e kadar

private:
  char buffer_[CMD_MAX_LEN + 1];
  uint8_t length_ = 0;
  bool overflow_ = false;
};

// Gelen satırın parçaları: "$C,7,LED,255*27" → fields = {"C", "7", "LED", "255"}.
const uint8_t MAX_FIELDS = 8;

struct IncomingLine {
  char *fields[MAX_FIELDS];
  uint8_t count;
  bool checksumOk;
  bool tooManyFields;
};

// Satırı yerinde böler. '$' ile başlamıyor ya da '*' + 2 hane yoksa false (çöp satır).
bool splitLine(char *line, IncomingLine &out);

// "42" → 42. Yalnız rakam ve boş değilse true; çok büyük sayı DIGITS_SATURATE'te durur
// (aralık denetimi çağıranda: "300" ile "99999999999" ikisi de "aralık dışı" olsun).
const uint32_t DIGITS_SATURATE = 1000000UL;
bool parseDigits(const char *text, uint32_t &value);

// Ping numarası gibi tam uint32 değer: yalnız rakam, 0..4294967295; aşarsa false (doymaz).
bool parseUInt32(const char *text, uint32_t &value);

// "30.5" → 30500 (binde bir). Biçim: rakamlar, isteğe bağlı '.' ve en az bir rakam (bilgisayardaki
// _FLOAT_RE ile aynı). Üçüncü haneden sonraki ondalıklar atılır; tam kısım DIGITS_SATURATE'te durur.
bool parseMilli(const char *text, int32_t &value);
