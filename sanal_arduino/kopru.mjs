// Sanal Arduino köprüsü: derlenmiş Arduino kodunu (.hex) avr8js ile benzetilmiş bir Uno'da
// gerçek zamanlı çalıştırır ve seri portu TCP'ye bağlar.
//
// Çalıştırma:  node sanal_arduino/kopru.mjs --hex build/x/x.ino.hex [--seri 7778] [--kontrol 7779]
//   --seri:     Arduino'nun seri portu (bilgisayar programı socket://127.0.0.1:7778 ile bağlanır)
//   --kontrol:  testlerin senaryo portu; satır başına bir JSON, her isteğe bir JSON cevap
//   Port 0 verilirse işletim sistemi boş bir port seçer.
// Hazır olunca standart çıktıya "HAZIR seri=<port> kontrol=<port>" yazar.
// Seri porta yeni bağlantı gelince işlemci baştan başlar (gerçek kartta port açılınca reset);
// program BOOT_DELAY_MS sonra çalışmaya başlar (önyükleyici beklemesi).
// Kontrol istekleri: {"sorgu":"pinler"} → pin durumları ve benzetim saati;
//   {"a0_volt":0.25}, {"a1_volt":3.1}, {"a2_volt":2.5}, {"mesafe_cm":50}, {"yanki":false},
//   {"mesafe_sicrama_cm":300} (yalnız bir sonraki ölçüm) → {"tamam":true}.
// Pin planı: docs/baglam-paketi.md bölüm 3.

import { readFileSync } from 'node:fs';
import net from 'node:net';
import { performance } from 'node:perf_hooks';
import {
  CPU, avrInstruction, AVRTimer, AVRIOPort, AVRUSART, AVRADC, PinState,
  timer0Config, timer1Config, timer2Config,
  portBConfig, portCConfig, portDConfig, usart0Config, adcConfig,
} from 'avr8js';

const CLOCK_HZ = 16_000_000;
const FLASH_WORDS = 0x4000;          // 32 KB flash (16 bit kelime)
const SRAM_BYTES = 2048;             // ATmega328P
const MAX_CYCLES_PER_STEP = 320_000; // bir adımda en fazla 20 ms benzetim; olay döngüsü tıkanmasın
const DEFAULT_SERIAL_PORT = 7778;
const DEFAULT_CONTROL_PORT = 7779;
const LED_BIT = 5;                   // D13 = PB5
const UCSRA_RXC = 0x80;              // "bayt geldi" bayrağı (gerçek işlemcide salt okunur)
const UCSRA_UDRE = 0x20;             // "gönderme yazmacı boş" bayrağı (salt okunur)
const UCSRB_RXEN = 0x10;             // alıcı açık
const TCCRA_COMA1 = 0x80;            // OCnA pini zamanlayıcıya bağlı (PWM çıkışı)
const TCCRA_COMB1 = 0x20;            // OCnB pini zamanlayıcıya bağlı
const CYCLES_PER_US = CLOCK_HZ / 1_000_000;
const TRIG_BIT = 7;                  // D7 = PD7 (HC-SR04 TRIG)
const ECHO_BIT = 0;                  // D8 = PB0 (HC-SR04 ECHO)
const ECHO_START_DELAY_US = 250;     // tetikten sonra yankı darbesinin başlaması (HC-SR04 ses patlaması)
const US_PER_CM = 58;                // HC-SR04 veri sayfası: süre(µs) = mesafe(cm) × 58
const MAX_VOLT = 5;
const LDR_STEP_CYCLES = 8_000;      // ışık modeli 0,5 ms'de bir güncellenir (LED → LDR, Faz 9A M4)
// Port açılınca gerçek Uno önce önyükleyicide bekler (≈1 sn), program sonra başlar. Burada kısaltılmış
// bir bekleme var: pySerial socket:// açılışta giriş tamponunu boşaltır; kart hemen yazarsa açılış
// satırı ($H) o boşaltmaya denk gelip kaybolabiliyordu (Faz 7 M1).
const BOOT_DELAY_MS = 300;

// Sensör senaryosu: yeniden başlamada korunur (kart resetlenince sensörler aynı kalır).
// Varsayılanlar: 25 °C (LM35 0,25 V), orta ışık (2,5 V), 100 cm, yankı var.
// mesafe_sicrama_cm: yalnız bir sonraki ölçümde kullanılır, sonra silinir (tek örnekli sıçrama, filtre testi).
// led_isik: null ya da {karanlik_volt, aydinlik_volt, tau_ms}: LDR (A1) LED'e (D6) bakıyor; A1 gerilimi
// LED parlaklığına göre karanlık → aydınlık arasında, tau_ms zaman sabitiyle (birinci derece) değişir.
// Açıkken a1_volt kullanılmaz (LED → LDR gecikme ölçümü, Faz 9A M4; LDR yükselişi tipik ≈20 ms).
const sensors = { a0_volt: 0.25, a1_volt: 2.5, a2_volt: 2.5, mesafe_cm: 100, yanki: true, mesafe_sicrama_cm: null,
                  led_isik: null };

function parseArgs(argv) {
  const args = { hex: null, seri: DEFAULT_SERIAL_PORT, kontrol: DEFAULT_CONTROL_PORT };
  for (let i = 0; i < argv.length; i += 2) {
    const key = argv[i].replace(/^--/, '');
    if (!(key in args)) throw new Error(`Bilinmeyen seçenek: ${argv[i]}`);
    args[key] = key === 'hex' ? argv[i + 1] : Number(argv[i + 1]);
  }
  if (!args.hex) throw new Error('--hex <dosya> gerekli');
  return args;
}

// Intel HEX dosyasındaki veri kayıtlarını (tür 00) program belleğine yazar.
function loadHex(source, target) {
  for (const line of source.split('\n')) {
    if (line[0] === ':' && line.substr(7, 2) === '00') {
      const count = parseInt(line.substr(1, 2), 16);
      const address = parseInt(line.substr(3, 4), 16);
      for (let i = 0; i < count; i++) {
        target[address + i] = parseInt(line.substr(9 + i * 2, 2), 16);
      }
    }
  }
}

const args = parseArgs(process.argv.slice(2));
const hexText = readFileSync(args.hex, 'utf8');

let machine = null;
let serialClient = null;
let rxQueue = [];
let txBuffer = [];

// Yeni bir sanal Uno kurar (açılış / yeniden başlama).
function createMachine() {
  const program = new Uint16Array(FLASH_WORDS);
  loadHex(hexText, new Uint8Array(program.buffer));
  const cpu = new CPU(program, SRAM_BYTES);
  const m = {
    cpu,
    timers: [timer0Config, timer1Config, timer2Config].map((c) => new AVRTimer(cpu, c)),
    portB: new AVRIOPort(cpu, portBConfig),
    portC: new AVRIOPort(cpu, portCConfig),
    portD: new AVRIOPort(cpu, portDConfig),
    usart: new AVRUSART(cpu, usart0Config, CLOCK_HZ),
    adc: new AVRADC(cpu, adcConfig),
    startWallMs: performance.now() + BOOT_DELAY_MS,   // o ana kadar step() çevrim işletmez
  };
  m.usart.onByteTransmit = (value) => txBuffer.push(value);
  m.usart.onRxComplete = feedRx;
  patchUsartRxLoss(cpu, m.usart);
  applyAnalogInputs(m);
  attachUltrasonic(m);
  attachLdrModel(m);
  return m;
}

function applyAnalogInputs(m) {
  m.adc.channelValues[0] = sensors.a0_volt;
  m.adc.channelValues[1] = sensors.led_isik ? (m.ldrVolt ?? sensors.led_isik.karanlik_volt) : sensors.a1_volt;
  m.adc.channelValues[2] = sensors.a2_volt;
}

// LED → LDR modeli: her LDR_STEP_CYCLES'ta A1 gerilimi hedefe (LED parlaklığıyla orantılı) üstel yaklaşır.
function attachLdrModel(m) {
  const step = () => {
    const model = sensors.led_isik;
    if (model) {
      const level = pwmValue(timer0Config, 'A', m.portD, 6, m) / 255;   // D6 = OC0A
      const target = model.karanlik_volt + (model.aydinlik_volt - model.karanlik_volt) * level;
      const current = m.ldrVolt ?? model.karanlik_volt;
      const dtMs = LDR_STEP_CYCLES / (CLOCK_HZ / 1000);
      m.ldrVolt = current + (target - current) * (1 - Math.exp(-dtMs / model.tau_ms));
      m.adc.channelValues[1] = m.ldrVolt;
    }
    m.cpu.addClockEvent(step, LDR_STEP_CYCLES);
  };
  m.cpu.addClockEvent(step, LDR_STEP_CYCLES);
}

// HC-SR04 modeli: TRIG (D7) düşen kenarında, yankı açıksa ECHO (D8) mesafe × 58 µs yüksek kalır.
// Yankı kapalıysa ECHO hiç yükselmez (Arduino'da pulseIn zaman aşımı → 0).
function attachUltrasonic(m) {
  let trigWasHigh = false;
  m.portD.addListener(() => {
    const trigHigh = m.portD.pinState(TRIG_BIT) === PinState.High;
    if (trigWasHigh && !trigHigh && sensors.yanki) {
      const distanceCm = sensors.mesafe_sicrama_cm ?? sensors.mesafe_cm;
      sensors.mesafe_sicrama_cm = null;
      const pulseCycles = Math.round(distanceCm * US_PER_CM * CYCLES_PER_US);
      m.cpu.addClockEvent(() => {
        m.portB.setPin(ECHO_BIT, true);
        m.cpu.addClockEvent(() => m.portB.setPin(ECHO_BIT, false), pulseCycles);
      }, ECHO_START_DELAY_US * CYCLES_PER_US);
    }
    trigWasHigh = trigHigh;
  });
}

// avr8js 0.21.1 düzeltmesi: Arduino gönderirken UCSRB'ye (UDRIE açıp kapatma) ve UCSRA'ya
// (TXC temizleme) yazar. avr8js bu yazmalarda bekleyen "bayt geldi" kesmesini ve bayrağını
// siliyor; gerçek işlemcide RXC salt okunurdur ve yalnız alıcı kapatılınca temizlenir.
// Sonuç: aynı anda gönderip alırken gelen baytlar kayboluyordu (test_2 yakaladı).
function patchUsartRxLoss(cpu, usart) {
  const { UCSRA, UCSRB } = usart0Config;
  const originalUcsra = cpu.writeHooks[UCSRA];
  cpu.writeHooks[UCSRA] = (value, oldValue, address, mask) => {
    const readOnlyFlags = cpu.data[UCSRA] & (UCSRA_RXC | UCSRA_UDRE);
    const result = originalUcsra(value, oldValue, address, mask);
    cpu.data[UCSRA] |= readOnlyFlags;
    return result;
  };
  const originalUcsrb = cpu.writeHooks[UCSRB];
  cpu.writeHooks[UCSRB] = (value, oldValue, address, mask) => {
    const rxPending = cpu.data[UCSRA] & UCSRA_RXC;
    const result = originalUcsrb(value, oldValue, address, mask);
    if (rxPending && (value & UCSRB_RXEN)) {
      cpu.setInterruptFlag(usart.RXC); // bekleyen bayt kesmesini geri koy
    }
    return result;
  };
}

// Bilgisayardan gelen baytları Arduino'ya seri hızında (her bayt bir karakter süresi) verir.
// Tampon doluysa ya da Arduino okumayı açmadıysa bayt kuyrukta bekler, atılmaz.
function feedRx() {
  const { usart } = machine;
  if (rxQueue.length > 0 && !usart.rxBusy && usart.rxEnable) {
    usart.writeByte(rxQueue.shift());
  }
}

function flushTx() {
  if (txBuffer.length === 0) return;
  if (serialClient) serialClient.write(Buffer.from(txBuffer));
  txBuffer = [];
}

// Benzetimi gerçek zamana bağlar: geçen gerçek süre kadar işlemci çevrimi işletir.
function step() {
  const m = machine;
  const targetCycles = Math.floor(((performance.now() - m.startWallMs) * CLOCK_HZ) / 1000);
  const limit = Math.min(targetCycles, m.cpu.cycles + MAX_CYCLES_PER_STEP);
  while (m.cpu.cycles < limit) {
    avrInstruction(m.cpu);
    m.cpu.tick();
  }
  feedRx();
  flushTx();
  setImmediate(step);
}

function isHigh(port, bit) {
  return port.pinState(bit) === PinState.High ? 1 : 0;
}

// analogWrite değeri: pin zamanlayıcıya bağlıysa karşılaştırma yazmacı (OCR), değilse
// (analogWrite 0 ve 255 pini düz LOW/HIGH yapar) pinin dijital durumu 0 / 255.
function pwmValue(timerConfig, channel, port, bit, m = machine) {
  const tccra = m.cpu.data[timerConfig.TCCRA];
  const connected = channel === 'A' ? tccra & TCCRA_COMA1 : tccra & TCCRA_COMB1;
  if (connected) return m.cpu.data[channel === 'A' ? timerConfig.OCRA : timerConfig.OCRB];
  return isHigh(port, bit) ? 255 : 0;
}

function pinSnapshot() {
  const m = machine;
  return {
    d4: isHigh(m.portD, 4),
    d5_pwm: pwmValue(timer0Config, 'B', m.portD, 5),   // OC0B
    d6_pwm: pwmValue(timer0Config, 'A', m.portD, 6),   // OC0A
    d9_pwm: pwmValue(timer1Config, 'A', m.portB, 1),   // OC1A (Arduino 8 bit kullanır)
    d10_pwm: pwmValue(timer1Config, 'B', m.portB, 2),  // OC1B
    d11_pwm: pwmValue(timer2Config, 'A', m.portB, 3),  // OC2A
    d12: isHigh(m.portB, 4),
    d13: isHigh(m.portB, LED_BIT),
    millis_sim: Math.floor(m.cpu.cycles / (CLOCK_HZ / 1000)),
  };
}

// Senaryo ayarı: {"a0_volt": 0.25}, {"mesafe_cm": 50, "yanki": false} … → {"tamam": true}.
function applySensorSettings(message) {
  for (const [key, value] of Object.entries(message)) {
    if (!(key in sensors)) throw new Error(`bilinmeyen istek: ${key}`);
    if (key === 'led_isik') {
      if (value !== null) {
        const ok = typeof value === 'object'
          && ['karanlik_volt', 'aydinlik_volt'].every((k) => typeof value[k] === 'number' && value[k] >= 0 && value[k] <= MAX_VOLT)
          && typeof value.tau_ms === 'number' && value.tau_ms > 0;
        if (!ok) throw new Error('led_isik null ya da {karanlik_volt, aydinlik_volt (0–5 V), tau_ms > 0} olmalı');
      }
    } else if (key === 'yanki') {
      if (typeof value !== 'boolean') throw new Error('yanki true/false olmalı');
    } else if (key === 'mesafe_cm' || key === 'mesafe_sicrama_cm') {
      if (!(typeof value === 'number' && value > 0)) throw new Error(`${key} pozitif sayı olmalı`);
    } else if (!(typeof value === 'number' && value >= 0 && value <= MAX_VOLT)) {
      throw new Error(`${key} 0–${MAX_VOLT} V arasında olmalı`);
    }
  }
  Object.assign(sensors, message);
  if ('led_isik' in message) machine.ldrVolt = null;   // model yeniden karanlıktan başlar
  applyAnalogInputs(machine);
  return { tamam: true };
}

// Kontrol isteği: {"sorgu": "pinler"} → pin durumu; sensör ayarı → {"tamam": true};
// geçersiz istek → {"hata": ...}.
function handleControl(message) {
  if (message.sorgu === 'pinler') return pinSnapshot();
  return applySensorSettings(message);
}

const serialServer = net.createServer((socket) => {
  if (serialClient) serialClient.destroy();
  serialClient = socket;
  socket.setNoDelay(true);
  rxQueue = [];
  txBuffer = [];
  machine = createMachine();
  socket.on('data', (data) => { rxQueue.push(...data); feedRx(); });
  socket.on('close', () => { if (serialClient === socket) serialClient = null; });
  socket.on('error', () => {});
});

const controlServer = net.createServer((socket) => {
  socket.setNoDelay(true);
  let pending = '';
  socket.on('data', (data) => {
    pending += data.toString('utf8');
    let newline;
    while ((newline = pending.indexOf('\n')) >= 0) {
      const line = pending.slice(0, newline).trim();
      pending = pending.slice(newline + 1);
      if (!line) continue;
      let reply;
      try {
        reply = handleControl(JSON.parse(line));
      } catch (err) {
        reply = { hata: String(err.message) };
      }
      socket.write(JSON.stringify(reply) + '\n');
    }
  });
  socket.on('error', () => {});
});

function listen(server, port) {
  return new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(port, '127.0.0.1', () => resolve(server.address().port));
  });
}

machine = createMachine();
const serialPort = await listen(serialServer, args.seri);
const controlPort = await listen(controlServer, args.kontrol);
console.log(`HAZIR seri=${serialPort} kontrol=${controlPort}`);
// Başlatan program kapanınca (standart girdi kapanır) köprü de kapanır.
process.stdin.on('end', () => process.exit(0));
process.stdin.resume();
setImmediate(step);
