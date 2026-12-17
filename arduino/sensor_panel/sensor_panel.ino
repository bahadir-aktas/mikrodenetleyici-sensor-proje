// Sensör izleme ve kontrol paneli: Arduino Uno kodu.
// Mesaj kuralları: docs/protokol.md · pinler ve kurallar: docs/baglam-paketi.md
// Bu dosyada yalnız setup/loop ve modüllerin çağrısı var; ayrıntılar .h/.cpp dosyalarında.
// loop() hiçbir yerde beklemez: zamanlama millis()/micros() ile, komutlar parça parça okunur.

#include "config.h"
#include "protocol.h"
#include "sensors.h"
#include "actuators.h"
#include "commands.h"

static LineReader reader;
static uint16_t dataSeq = 0;               // 65535'ten sonra 0 (uint16_t taşması)
static unsigned long nextSendUs = 0;

static void sendHello() {
  LineBuilder out;
  out.begin('H');
  out.addText(PROTOCOL_VERSION);
  out.addText(FIRMWARE_VERSION);
  out.send();
}

static void sendData() {
  SensorReadings r = sensorsRead();
  LineBuilder out;
  out.begin('D');
  out.addUInt(dataSeq++);
  out.addUInt(millis());
  out.addTenths(r.tempX10);
  out.addInt(r.lightPct);
  out.addTenths(r.distX10);
  out.addUInt(ledValue());
  out.addUInt(fanValue());
  out.addChar(currentMode());
  out.addUInt(r.errorMask);
  out.send();
}

// Gelen baytlar: o an tamponda ne varsa (önce çekirdekten halkaya) alınır, satır tamamlanınca işlenir.
static void pollSerial() {
  rxPump();
  while (rxAvailable()) {
    LineStatus status = reader.feed(rxRead());
    if (status == LineStatus::READY) handleLine(reader.line());
    else if (status == LineStatus::TOO_LONG) handleTooLong(reader.line());
  }
}

// Gönderim zamanı: bir sonraki = öncekinin planlanan zamanı + aralık (protokol 10, next += period).
// Kısa gecikmede (ör. 25 ms yankı beklemesi) kaçanlar sonraki turlarda yetişilir; MAX_SEND_LAG_US'tan
// fazla geride kalınırsa art arda gönderim yerine yeniden hizalanır.
static void sendIfDue() {
  unsigned long now = micros();
  if ((long)(now - nextSendUs) < 0) return;
  sendData();
  nextSendUs += dataPeriodUs();
  if ((long)(now - nextSendUs) >= (long)MAX_SEND_LAG_US) nextSendUs = now + dataPeriodUs();
}

void setup() {
  Serial.begin(SERIAL_BAUD);
  actuatorsBegin(millis());
  sensorsBegin();
  sendHello();
  nextSendUs = micros();
}

void loop() {
  pollSerial();
  unsigned long nowMs = millis();
  if (sensorsUpdate(nowMs)) applyAutoRule(sensorsRead());
  failsafeUpdate(nowMs);
  sendIfDue();
}
