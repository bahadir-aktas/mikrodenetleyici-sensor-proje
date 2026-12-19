// Pinler ve adı olan sabitler. Pin planı: docs/baglam-paketi.md bölüm 3.
// Zamanlama ve sınırlar: docs/protokol.md bölüm 2, 6, 7, 10.
#pragma once

#include <Arduino.h>

// --- Sürümler (protokol 5.1, $H) ---
#define PROTOCOL_VERSION "1"
#define FIRMWARE_VERSION "0.1.0"

// --- Seri bağlantı ---
const unsigned long SERIAL_BAUD = 115200;
const uint8_t CMD_MAX_LEN = 48;        // bilgisayardan gelen en uzun satır ('\n' hariç)
const uint8_t OUT_MAX_LEN = 80;        // Arduino'nun gönderdiği en uzun satır
// Gelen baytlar için kendi tamponumuz (Uno çekirdeğinin alma tamponu yalnız 63 bayt; bağlanınca
// gelen THR + THR + RATE + ping ≈84 bayt). Bekleyen döngüler baytları buraya aktarır (rxPump).
const uint8_t RX_BUFFER_SIZE = 128;    // 2'nin kuvveti olmalı (halka indeksi maskeyle)

// --- Pinler ---
const uint8_t PIN_TEMP = A0;           // LM35 (A0-GND arası 100 kΩ)
const uint8_t PIN_LIGHT = A1;          // LDR 1 bölücü
const uint8_t PIN_TRIG = 7;            // HC-SR04 TRIG
const uint8_t PIN_ECHO = 8;            // HC-SR04 ECHO
const uint8_t PIN_LED = 6;             // ana LED (PWM)
const uint8_t PIN_FAN_PWM = 5;         // fan: MOSFET SIG ya da L9110 INA (PWM)
const uint8_t PIN_FAN_DIR = 4;         // L9110 INB: sürekli LOW
const uint8_t PIN_RGB_R = 9;           // RGB durum LED'i (isteğe bağlı; Timer1 OC1A)
const uint8_t PIN_RGB_G = 10;          // Timer1 OC1B
const uint8_t PIN_RGB_B = 11;          // Timer2 OC2A (tone() kullanılmaz: Timer2'yi bozar)
const uint8_t PIN_BUZZER = 12;         // aktif buzzer modülü, digitalWrite (HIGH = öter)
// RGB LED tipi: false = ortak katot (sipariş edilen; değer pine aynen), true = ortak anot (ters).
const bool RGB_COMMON_ANODE = false;
// Fan sürücüsü (baglam-paketi bölüm 3): true = seçenek 2 L9110 (D5 INA + D4 INB LOW; sipariş edilen),
// false = seçenek 1 MOSFET modülü (yalnız D5 SIG; D4 kullanılmaz, giriş olarak bırakılır).
const bool FAN_DRIVER_L9110 = true;

// --- Zamanlama ---
const uint8_t DEFAULT_RATE_HZ = 20;            // açılış veri hızı (protokol 7)
const unsigned long DIST_PERIOD_MS = 70;       // mesafe ölçüm aralığı (protokol 6)
const unsigned long ECHO_TIMEOUT_US = 25000;   // yankı bekleme sınırı (≈4,3 m; sensors.cpp echoPulseUs)
const unsigned long TRIG_PULSE_US = 10;        // HC-SR04 tetik darbesi
const unsigned long FAILSAFE_MS = 3000;        // güvenli duruma geçiş (protokol 6)

// --- Örnekleme, filtreler ve hata kararı (protokol 10, ARD-07, ARD-08) ---
const unsigned long SAMPLE_PERIOD_MS = 10;     // sıcaklık ve ışık örnekleme aralığı (en yüksek RATE 100 Hz)
const uint8_t TEMP_AVG_SAMPLES = 8;            // sıcaklık hareketli ortalaması (80 ms)
const uint8_t DIST_MEDIAN_SAMPLES = 5;         // mesafe medyanı (5 ölçüm)
const uint8_t FAIL_CONFIRM_SAMPLES = 3;        // art arda bu kadar kötü örnek → hata; iyi örnek → düzeldi
const uint16_t LIGHT_RAW_LOW_MAX = 2;          // ham 0-2: LDR kablosu kopuk
const uint16_t LIGHT_RAW_HIGH_MIN = 1021;      // ham 1021-1023: bölücü direnci kopuk
const unsigned long LIGHT_FAIL_MS = 1000;      // uç değer bu kadar sürerse LIGHT_FAIL

// --- Komutlar ($C, protokol 5.2) ve ret kodları ($A, protokol 5.1) ---
const char MODE_MANUAL = 'M';
const char MODE_AUTO = 'A';
const uint32_t CMD_ID_MIN = 1;
const uint32_t CMD_ID_MAX = 65535;
const uint32_t PWM_MAX = 255;
const uint8_t REASON_UNKNOWN_COMMAND = 1;
const uint8_t REASON_BAD_VALUE = 2;
const uint8_t REASON_BAD_CHECKSUM = 3;
const uint8_t REASON_TOO_LONG = 4;
const uint8_t REASON_OUT_OF_RANGE = 5;
const uint8_t REASON_AUTO_MODE = 6;
const uint8_t ACK_OK = 0;                      // ret kodu yok: "OK"

// --- Veri hızı (RATE) ---
const uint32_t RATE_MIN_HZ = 1;
const uint32_t RATE_MAX_HZ = 100;
// Gönderim bu kadar geride kalırsa yeniden hizalanır; daha azında kaçan mesajlar arka arkaya
// gönderilip yetişilir (yankı ölçümü 25 ms'ye kadar bekletir; 100 Hz'de ortalama korunur).
const unsigned long MAX_SEND_LAG_US = 100000UL;

// --- Otomatik kurallar (THR, protokol 5.2 ve 7) ---
// Sıcaklık sınırları binde bir °C (30.0 → 30000): "30.05" gibi değerler de doğru karşılaştırılır.
const int32_t THR_TEMP_ON_DEFAULT = 30000;     // 30,0 °C'de fan aç
const int32_t THR_TEMP_OFF_DEFAULT = 28000;    // 28,0 °C'de kapat
const int32_t THR_TEMP_MIN = 2000;             // 2,0 °C
const int32_t THR_TEMP_MAX = 110000;           // 110,0 °C
const uint8_t THR_LIGHT_ON_DEFAULT = 20;       // %20'de LED yak
const uint8_t THR_LIGHT_OFF_DEFAULT = 30;      // %30'da söndür
const uint8_t LIGHT_MAX_PCT = 100;
const uint32_t BUZZER_MAX = 1;                 // BUZ: 0 kapalı, 1 açık
const uint8_t AUTO_FULL = 255;                 // kural açınca tam güç

// --- Olay kodları ($E, protokol 5.1) ---
const uint8_t EVENT_FAILSAFE_ON = 20;
const uint8_t EVENT_FAILSAFE_OFF = 21;
const uint8_t EVENT_TEMP_FAIL = 10;
const uint8_t EVENT_LIGHT_FAIL = 11;
const uint8_t EVENT_ECHO_TIMEOUT = 12;
const uint8_t EVENT_SENSOR_OK = 19;

// --- Ölçüm dönüşümleri ---
const uint16_t ADC_MAX = 1023;
const uint16_t VREF_MV = 5000;                 // LM35: 10 mV/°C → onda bir °C = mV
const uint16_t ECHO_US_PER_CM_X10 = 580;       // HC-SR04: süre(µs) = mesafe(cm) × 58 → onda bir cm için ×10

// --- Geçerli aralıklar (onda bir birim; dışı boş gönderilir, protokol 5.1) ---
const int16_t TEMP_MIN_X10 = 20;               // 2,0 °C
const int16_t TEMP_MAX_X10 = 1100;             // 110,0 °C
const int16_t DIST_MIN_X10 = 20;               // 2,0 cm
const int16_t DIST_MAX_X10 = 4000;             // 400,0 cm

// --- Sensör hata maskesi (protokol 5.1) ---
const uint8_t MASK_TEMP = 1;
const uint8_t MASK_LIGHT = 2;
const uint8_t MASK_DIST = 4;

// "Ölçülemedi" (boş alan) işareti
const int16_t NO_VALUE = INT16_MIN;
