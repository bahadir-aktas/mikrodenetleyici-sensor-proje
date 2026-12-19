"""Sahte Arduino v2: protokolün Arduino tarafını konuşan TCP sunucusu (kartsız geliştirme için).

Bilgisayar programı buna gerçek kart gibi bağlanır: socket://127.0.0.1:7777
Kullanım (depo kökünden):
    .venv\\Scripts\\python sahte_arduino/sahte_arduino.py --port 7777 [--senaryo esik] [--gecikme 5]

v1: "hazırım", veri mesajları (yavaş değişen değerler), ping cevabı, gelen satır sayaçları,
bağlantı yenilenince yeniden başlama.
v2 (Faz 4b): komutlar ve onaylar (LED, FAN, MODE, THR, RATE; Faz 9A: RGB, BUZ), ret
kodları 1–6, otomatik kural, güvenli durum ($E,20/21), sensör olayları ($E,10/11/12/19) ve
senaryolar (--senaryo). Buradaki davranış Faz 7'deki gerçek Arduino kodunun tanımıdır
(protokol bölüm 5–8; testler sahte_arduino/tests/test_sahte_v2.py).
"""
from __future__ import annotations

import argparse
import math
import queue
import random
import re
import socket
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pc"))

from panel.protocol import (  # noqa: E402
    CMD_ID_MAX,
    CMD_ID_MIN,
    ERR_DIST,
    ERR_LIGHT,
    ERR_TEMP,
    EVENT_NAMES,
    LIGHT_MAX,
    MAX_LINE_TO_ARDUINO,
    MODE_AUTO,
    MODE_MANUAL,
    MODES,
    PROTOCOL_VERSION,
    PWM_MAX,
    REASON_AUTO_MODE,
    REASON_BAD_CHECKSUM,
    REASON_BAD_VALUE,
    REASON_OUT_OF_RANGE,
    REASON_TOO_LONG,
    REASON_UNKNOWN_COMMAND,
    AckMsg,
    CommandMsg,
    DataMsg,
    ErrorKind,
    EventMsg,
    HelloMsg,
    PingReply,
    PingRequest,
    ProtocolError,
    encode,
    parse_line,
)

# --- Sabitler ---------------------------------------------------------------------
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 7777
FIRMWARE_VERSION = "0.1.0"
HELLO_DELAY_S = 1.5            # port açılınca kartın yeniden başlama süresi
DEFAULT_RATE_HZ = 20.0         # protokol bölüm 7 başlangıç değeri
RATE_MIN, RATE_MAX = 1, 100
BAUD = 115200
BYTES_PER_S = BAUD / 10        # 8N1: bayt başına 10 bit -> 11 520 bayt/sn
SEQ_MODULO = 65536
SOCKET_POLL_S = 0.1            # durdurma isteğini fark etme sıklığı
MAX_SLEEP_S = 0.05             # uzun beklemeler parça parça (durdurma için)
MAX_INPUT_BUFFER = 256         # satır sonu gelmeyen girdi en çok bu kadar birikir
FAILSAFE_S = 3.0               # bu kadar süre geçerli mesaj gelmezse güvenli durum
FULL = PWM_MAX                 # otomatik kural açınca tam güç

# Otomatik kural başlangıç değerleri (protokol bölüm 7): (açma, kapama)
THR_TEMP_DEFAULT = (30.0, 28.0)
THR_LIGHT_DEFAULT = (20, 30)
THR_TEMP_MIN, THR_TEMP_MAX = 2.0, 110.0

# Yavaş değişen değerler: (orta, genlik, periyot sn, gürültü)
TEMP_WAVE = (24.5, 1.2, 60.0, 0.05)    # ≈23,3–25,7 °C
LIGHT_WAVE = (60.0, 4.0, 45.0, 0.5)    # ≈55–65 %
DIST_WAVE = (85.0, 4.0, 30.0, 0.2)     # ≈80,8–89,2 cm

# Senaryolar
SCENARIOS = ("normal", "esik", "sensor_hatasi", "bozuk", "onaysiz", "kopma")
ESIK_TARGET_C = 35.0           # "esik": sıcaklık buraya yavaşça çıkar

# Hata maskesi biti → olay kodu (protokol 5.1)
FAIL_EVENTS = {ERR_TEMP: 10, ERR_LIGHT: 11, ERR_DIST: 12}
EVENT_SENSOR_OK = 19
EVENT_FAILSAFE_ON = 20
EVENT_FAILSAFE_OFF = 21

_INT_RE = re.compile(r"[0-9]+")
_FLOAT_RE = re.compile(r"[0-9]+(\.[0-9]+)?")
_CMD_ID_RE = re.compile(r"\$C,([0-9]{1,5})(?=[,*]|$)")


@dataclass
class _Board:
    """Kartın o anki durumu; her bağlantıda (yeniden başlama) baştan kurulur."""

    rate_hz: float
    mode: str = MODE_MANUAL
    led: int = 0
    fan: int = 0
    thr_temp: tuple[float, float] = THR_TEMP_DEFAULT
    thr_light: tuple[int, int] = THR_LIGHT_DEFAULT
    temp: float | None = None       # son ölçüm (otomatik kural için)
    light: int | None = None
    err_mask: int = 0
    failsafe: bool = False
    rgb: tuple[int, int, int] = (0, 0, 0)     # durum LED'i (veri mesajında yok)
    buzzer: int = 0
    last_rx: float = 0.0            # son geçerli gelen mesajın anı

    def apply_rule(self) -> None:
        """Otomatik kural: açma sınırının ötesinde aç, kapama sınırının ötesinde kapat, arada koru."""
        if self.temp is not None:
            on, off = self.thr_temp
            if self.temp >= on:
                self.fan = FULL
            elif self.temp <= off:
                self.fan = 0
        if self.light is not None:
            on, off = self.thr_light
            if self.light <= on:
                self.led = FULL
            elif self.light >= off:
                self.led = 0


class FakeArduino:
    """Tek istemcili sahte Arduino. start() arka planda çalıştırır, stop() durdurur."""

    def __init__(
        self,
        host: str = DEFAULT_HOST,
        port: int = DEFAULT_PORT,
        hello_delay_s: float = HELLO_DELAY_S,
        rate_hz: float = DEFAULT_RATE_HZ,
        latency_ms: float = 0.0,
        jitter_ms: float = 0.0,
        seed: int | None = None,
        hello_proto: int = PROTOCOL_VERSION,
        scenario: str = "normal",
        ramp_s: float = 20.0,           # esik: 35 °C'ye çıkış süresi
        fault_after_s: float = 5.0,     # sensor_hatasi: her döngüde bu kadar sağlam ...
        fault_len_s: float = 5.0,       # ... sonra bu kadar yankı yok
        corrupt_every: int = 20,        # bozuk: her N. veri satırının doğrulama kodu yanlış
        cut_after_s: float = 10.0,      # kopma: "hazırım"dan bu kadar sonra bağlantıyı keser
    ) -> None:
        if scenario not in SCENARIOS:
            raise ValueError(f"Bilinmeyen senaryo: {scenario!r} (seçenekler: {', '.join(SCENARIOS)})")
        self.host = host
        self.port = port
        self.hello_delay_s = hello_delay_s
        self.rate_hz = rate_hz
        self.latency_ms = latency_ms
        self.jitter_ms = jitter_ms
        self.hello_proto = hello_proto      # uyumsuz sürüm denemesi için değiştirilebilir
        self.scenario = scenario
        self.ramp_s = ramp_s
        self.fault_after_s = fault_after_s
        self.fault_len_s = fault_len_s
        self.corrupt_every = corrupt_every
        self.cut_after_s = cut_after_s
        self.bad_lines = 0                  # bozuk gelen satır sayısı
        self.good_lines = 0                 # sağlam gelen satır sayısı
        self.pings_received = 0             # gelen ping (kalp atışı) sayısı
        self.commands_received = 0          # gelen sağlam komut sayısı
        self._rng = random.Random(seed)
        self._stop = threading.Event()
        self._server: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._send_lock = threading.Lock()
        self._board_lock = threading.Lock()  # okuma (komut) ve veri iş parçacıkları paylaşır
        self._board = _Board(rate_hz=rate_hz)
        self._outbox: queue.Queue[tuple[float, bytes]] = queue.Queue()  # (teslim anı, bayt)
        self._last_due = 0.0                # son satırın teslim anı (sıra bozulmasın)
        self._boot = 0.0                    # sanal kartın açıldığı an (millis için)
        self._temp_override: float | None = None   # ölçüm için sabitlenen sıcaklık (set_temp)

    # --- Yaşam döngüsü ------------------------------------------------------------
    def start(self) -> None:
        """Sunucuyu açar ve arka planda bağlantı beklemeye başlar."""
        self._server = socket.create_server((self.host, self.port))
        self._server.settimeout(SOCKET_POLL_S)
        self.port = self._server.getsockname()[1]
        self._thread = threading.Thread(target=self._serve, name="sahte-arduino", daemon=True)
        self._thread.start()

    def outputs(self) -> dict:
        """RGB ve buzzer durumu (veri mesajında yok; testler ve elle deneme için)."""
        with self._board_lock:
            return {"rgb": self._board.rgb, "buzzer": self._board.buzzer}

    def stop(self) -> None:
        """Sunucuyu ve açık bağlantıyı kapatır."""
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        if self._server is not None:
            self._server.close()

    @property
    def url(self) -> str:
        """Bilgisayar programının bağlanacağı adres."""
        return f"socket://{self.host}:{self.port}"

    # --- Oturum -------------------------------------------------------------------
    def _serve(self) -> None:
        """Bağlantı bekler; her yeni bağlantı kartın yeniden başlaması gibidir."""
        assert self._server is not None
        while not self._stop.is_set():
            try:
                conn, _ = self._server.accept()
            except (TimeoutError, socket.timeout):
                continue
            except OSError:
                return
            with conn:
                self._run_session(conn)

    def _run_session(self, conn: socket.socket) -> None:
        """Tek bağlantı: hazırım, veri döngüsü; okuma ve gönderme ayrı iş parçacıklarında."""
        conn.settimeout(SOCKET_POLL_S)
        self._boot = time.perf_counter()
        self._last_due = 0.0
        self._outbox = queue.Queue()
        with self._board_lock:
            self._board = _Board(rate_hz=self.rate_hz)      # açılış ayarları (protokol 7)
        closed = threading.Event()
        ready = threading.Event()
        workers = [
            threading.Thread(target=self._read_loop, args=(conn, closed, ready),
                             name="sahte-arduino-okuma", daemon=True),
            threading.Thread(target=self._send_loop, args=(conn, closed),
                             name="sahte-arduino-gonderme", daemon=True),
        ]
        for worker in workers:
            worker.start()
        try:
            if self._sleep_until(self._boot + self.hello_delay_s, closed):
                with self._board_lock:
                    self._board.last_rx = time.perf_counter()
                self._send(encode(HelloMsg(self.hello_proto, FIRMWARE_VERSION)))
                ready.set()
                self._data_loop(closed)
        finally:
            closed.set()
            for worker in workers:
                worker.join(timeout=1.0)

    # --- Veri gönderimi -----------------------------------------------------------
    def _data_loop(self, closed: threading.Event) -> None:
        """Veri mesajları: next += period ile kaymayan zamanlama; olaylar veriden önce."""
        hello_at = time.perf_counter()
        seq = 0
        sent = 0
        next_at = hello_at
        while self._sleep_until(next_at, closed):
            now = time.perf_counter()
            if self.scenario == "kopma" and now - hello_at >= self.cut_after_s:
                return                                   # oturum kapanır: bağlantı kesilir
            data, period = self._tick(seq, now)            # olayları kendisi gönderir
            line = encode(data)
            sent += 1
            if self.scenario == "bozuk" and sent % self.corrupt_every == 0:
                line = _corrupt(line)
            self._send(line)
            seq = (seq + 1) % SEQ_MODULO
            next_at += period

    def _tick(self, seq: int, now: float) -> tuple[DataMsg, float]:
        """Bir ölçüm turu: sensörler, hata olayları, güvenli durum, otomatik kural.

        Olaylar kart kilidi tutulurken kuyruğa konur: gelen satırı işleyen iş parçacığının
        $E,21'iyle yarışsa da $E,20/21 bilgisayara durum değişimleriyle aynı sırada ulaşır.
        """
        temp, light, dist = self._measure(now - self._boot)
        mask = (ERR_TEMP if temp is None else 0) | (ERR_LIGHT if light is None else 0) \
            | (ERR_DIST if dist is None else 0)
        events: list[EventMsg] = []
        with self._board_lock:
            b = self._board
            for bit, code in FAIL_EVENTS.items():
                if mask & bit and not b.err_mask & bit:
                    events.append(_event(code))
                elif b.err_mask & bit and not mask & bit:
                    events.append(_event(EVENT_SENSOR_OK))
            b.err_mask = mask
            b.temp, b.light = temp, light
            if not b.failsafe and now - b.last_rx >= FAILSAFE_S:
                b.failsafe = True
                events.append(_event(EVENT_FAILSAFE_ON))
                b.rgb, b.buzzer = (0, 0, 0), 0       # göstergeler her modda kapanır
                if b.mode == MODE_MANUAL:
                    b.led = b.fan = 0
            if b.mode == MODE_AUTO:
                b.apply_rule()
            data = DataMsg(seq=seq, millis=self._millis(), temp=temp, light=light, dist=dist,
                           led=b.led, fan=b.fan, mode=b.mode, err_mask=mask)
            period = 1.0 / b.rate_hz
            for event in events:
                self._send(encode(event))
        return data, period

    def _measure(self, t: float) -> tuple[float | None, int | None, float | None]:
        """Senaryoya göre sensör değerleri; ölçülemeyen None."""
        if self.scenario == "esik":
            base = TEMP_WAVE[0]
            temp = base + (ESIK_TARGET_C - base) * min(1.0, t / self.ramp_s)
            temp += self._rng.uniform(-TEMP_WAVE[3], TEMP_WAVE[3])
        else:
            temp = self._wave(TEMP_WAVE, t)
        if self._temp_override is not None:
            temp = self._temp_override
        dist: float | None = round(self._wave(DIST_WAVE, t), 1)
        if self.scenario == "sensor_hatasi":
            cycle = self.fault_after_s + self.fault_len_s
            if t % cycle >= self.fault_after_s:
                dist = None                              # yankı gelmedi
        return round(temp, 1), round(self._wave(LIGHT_WAVE, t)), dist

    def set_temp(self, value: float) -> float:
        """Sıcaklığı sonraki veriden itibaren sabitler; değişim anını döndürür (perf_counter).

        Yalnız aynı işlemde çalışan ölçümler için (Faz 5: değişiklik ekrana kaç ms'de yansır).
        """
        self._temp_override = value
        return time.perf_counter()

    # --- Gelen satırlar -----------------------------------------------------------
    def _read_loop(self, conn: socket.socket, closed: threading.Event, ready: threading.Event) -> None:
        """Gelen satırları okur ve işler."""
        buffer = b""
        discarding = False                   # sınırı aşan satırın sonu bekleniyor
        while not closed.is_set() and not self._stop.is_set():
            try:
                chunk = conn.recv(256)
            except (TimeoutError, socket.timeout):
                continue
            except OSError:
                break
            if not chunk:
                break
            if not ready.is_set():
                continue                     # kart açılırken gelen baytlar kaybolur
            buffer += chunk
            while b"\n" in buffer:
                raw, buffer = buffer.split(b"\n", 1)
                if discarding:
                    discarding = False
                    self.bad_lines += 1      # sınırı aşan satır: bir bozuk satır
                    continue
                self._handle_line(raw.decode("ascii", errors="replace"))
            if len(buffer) > MAX_INPUT_BUFFER:
                buffer = b""                 # gerçek kartın tamponu gibi: birikmez
                discarding = True
        closed.set()

    def _handle_line(self, line: str) -> None:
        """Bir gelen satırı işler: bozuksa sayar (komutsa ret kodu), sağlamsa uygular."""
        try:
            msg = parse_line(line, max_len=MAX_LINE_TO_ARDUINO)
        except ProtocolError as exc:
            self.bad_lines += 1
            text = line.rstrip("\r\n")
            text = text[text.rfind("$"):] if "$" in text else text
            if text.startswith("$C"):
                reason = {ErrorKind.TOO_LONG: REASON_TOO_LONG,
                          ErrorKind.BAD_CHECKSUM: REASON_BAD_CHECKSUM,
                          ErrorKind.NO_STAR: REASON_BAD_CHECKSUM}.get(exc.kind, REASON_BAD_VALUE)
                self._ack(_readable_cmd_id(text), reason)
            return
        self.good_lines += 1
        if not isinstance(msg, (CommandMsg, PingRequest)):
            return       # bilgisayardan $H, $D, iki değerli $P beklenmez: işlenmez, "canlı" sayılmaz (gerçek kod gibi)
        with self._board_lock:
            self._board.last_rx = time.perf_counter()
            if self._board.failsafe:
                self._board.failsafe = False         # LED/fan kapalı kalır (protokol 5.1)
                self._send(encode(_event(EVENT_FAILSAFE_OFF)))   # kilit içinde: sıra korunur
        if isinstance(msg, CommandMsg):
            self.commands_received += 1
            self._ack(msg.cmd_id, self._apply(msg))
        elif isinstance(msg, PingRequest):
            self.pings_received += 1
            self._send(encode(PingReply(msg.ping_id, self._millis())))

    def _ack(self, cmd_id: int, reason: int | None) -> None:
        """Onay ya da ret gönderir ("onaysiz" senaryosunda hiçbir komuta cevap yok)."""
        if self.scenario == "onaysiz":
            return
        self._send(encode(AckMsg(cmd_id, reason is None, reason)))

    def _apply(self, cmd: CommandMsg) -> int | None:
        """Komutu uygular; başarılıysa None, değilse ret kodu (önce değer, sonra mod denetimi)."""
        if self.scenario == "onaysiz":
            return None                              # komut yolda kayboldu: uygulanmaz
        name, values = cmd.name, cmd.values
        if name in ("LED", "FAN"):
            if len(values) != 1 or not _INT_RE.fullmatch(values[0]):
                return REASON_BAD_VALUE
            level = int(values[0])
            if level > PWM_MAX:
                return REASON_OUT_OF_RANGE
            with self._board_lock:
                if self._board.mode == MODE_AUTO:
                    return REASON_AUTO_MODE
                if name == "LED":
                    self._board.led = level
                else:
                    self._board.fan = level
            return None
        if name == "MODE":
            if len(values) != 1 or values[0] not in MODES:
                return REASON_BAD_VALUE
            with self._board_lock:
                self._board.mode = values[0]
                if values[0] == MODE_AUTO:
                    self._board.apply_rule()         # kural hemen uygulanır
            return None
        if name == "THR":
            return self._apply_thr(values)
        if name == "RATE":
            if len(values) != 1 or not _INT_RE.fullmatch(values[0]):
                return REASON_BAD_VALUE
            rate = int(values[0])
            if not RATE_MIN <= rate <= RATE_MAX:
                return REASON_OUT_OF_RANGE
            with self._board_lock:
                self._board.rate_hz = float(rate)
            return None
        if name == "RGB":                              # bilgisayarın göstergesi: her modda
            if len(values) != 3 or not all(_INT_RE.fullmatch(v) for v in values):
                return REASON_BAD_VALUE
            rgb = tuple(int(v) for v in values)
            if max(rgb) > PWM_MAX:
                return REASON_OUT_OF_RANGE
            with self._board_lock:
                self._board.rgb = rgb
            return None
        if name == "BUZ":
            if len(values) != 1 or not _INT_RE.fullmatch(values[0]):
                return REASON_BAD_VALUE
            if int(values[0]) > 1:
                return REASON_OUT_OF_RANGE
            with self._board_lock:
                self._board.buzzer = int(values[0])
            return None
        return REASON_UNKNOWN_COMMAND

    def _apply_thr(self, values: tuple[str, ...]) -> int | None:
        """THR,T,açma,kapama (sıcaklık; açma > kapama) ya da THR,L,açma,kapama (ışık; açma < kapama)."""
        if len(values) != 3 or values[0] not in ("T", "L"):
            return REASON_BAD_VALUE
        kind, on_text, off_text = values
        if kind == "T":
            if not (_FLOAT_RE.fullmatch(on_text) and _FLOAT_RE.fullmatch(off_text)):
                return REASON_BAD_VALUE
            on, off = _thousandths(on_text), _thousandths(off_text)
            if not (THR_TEMP_MIN <= off < on <= THR_TEMP_MAX):
                return REASON_OUT_OF_RANGE
            with self._board_lock:
                self._board.thr_temp = (on, off)
                if self._board.mode == MODE_AUTO:
                    self._board.apply_rule()
            return None
        if not (_INT_RE.fullmatch(on_text) and _INT_RE.fullmatch(off_text)):
            return REASON_BAD_VALUE
        on_l, off_l = int(on_text), int(off_text)
        if not (0 <= on_l < off_l <= LIGHT_MAX):
            return REASON_OUT_OF_RANGE
        with self._board_lock:
            self._board.thr_light = (on_l, off_l)
            if self._board.mode == MODE_AUTO:
                self._board.apply_rule()
        return None

    # --- Gönderim -----------------------------------------------------------------
    def _send(self, line: str) -> None:
        """Satırı gönderim kuyruğuna koyar; teslim anı = şimdi + gecikme (sıra korunur).

        Gecikme yalnız teslimi öteler, gönderim hızını düşürmez.
        """
        with self._send_lock:
            delay_s = (self.latency_ms + self._rng.uniform(0.0, self.jitter_ms)) / 1000.0
            due = max(time.perf_counter() + delay_s, self._last_due)
            self._last_due = due
            self._outbox.put((due, (line + "\n").encode("ascii")))

    def _send_loop(self, conn: socket.socket, closed: threading.Event) -> None:
        """Kuyruktaki satırları teslim anında, 115200 baud hız sınırıyla yollar."""
        wire_free_at = 0.0                   # seri hattın boşalacağı an
        while not closed.is_set():
            try:
                due, data = self._outbox.get(timeout=SOCKET_POLL_S)
            except queue.Empty:
                continue
            if not self._sleep_until(max(due, wire_free_at), closed):
                return
            try:
                conn.sendall(data)
            except OSError:
                closed.set()
                return
            wire_free_at = time.perf_counter() + len(data) / BYTES_PER_S

    def _sleep_until(self, target: float, closed: threading.Event) -> bool:
        """target anına kadar bekler; bağlantı kapanır ya da durdurulursa False."""
        while True:
            if closed.is_set() or self._stop.is_set():
                return False
            remaining = target - time.perf_counter()
            if remaining <= 0:
                return True
            time.sleep(min(remaining, MAX_SLEEP_S))

    def _millis(self) -> int:
        """Sanal kartın açılışından beri geçen ms."""
        return int((time.perf_counter() - self._boot) * 1000)

    def _wave(self, wave: tuple[float, float, float, float], t: float) -> float:
        """Yavaş sinüs + küçük gürültü."""
        center, amplitude, period_s, noise = wave
        return center + amplitude * math.sin(2 * math.pi * t / period_s) + self._rng.uniform(-noise, noise)


def _event(code: int) -> EventMsg:
    return EventMsg(code, EVENT_NAMES[code])


def _thousandths(text: str) -> float:
    """'30.0001' → 30.0: binde bire kadar okunur, sonrası atılır (Arduino kodundaki parseMilli ile
    aynı; '30.0001' ile '30.0' eşit sayılır). Biçim _FLOAT_RE ile önceden denetlenmiş olmalı."""
    whole, _, fraction = text.partition(".")
    return (int(whole) * 1000 + int(fraction[:3].ljust(3, "0"))) / 1000


def _readable_cmd_id(text: str) -> int:
    """Bozuk komut satırından okunabilen numara; okunamazsa 0 (protokol ret kodu 3)."""
    match = _CMD_ID_RE.match(text)
    if match is None:
        return 0
    cmd_id = int(match.group(1))
    return cmd_id if CMD_ID_MIN <= cmd_id <= CMD_ID_MAX else 0


def _corrupt(line: str) -> str:
    """Doğrulama kodunu bozar ("bozuk" senaryosu: yolda bozulmuş satır)."""
    body, code = line.rsplit("*", 1)
    return f"{body}*{int(code, 16) ^ 0x5A:02X}"


# --- Komut satırı -----------------------------------------------------------------
def build_arg_parser() -> argparse.ArgumentParser:
    """Komut satırı seçenekleri."""
    parser = argparse.ArgumentParser(description="Sahte Arduino (protokol v1, TCP sunucusu)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="TCP portu (varsayılan 7777)")
    parser.add_argument("--gecikme", type=float, default=0.0, help="her gönderime eklenen gecikme, ms")
    parser.add_argument("--titreme", type=float, default=0.0, help="gecikmeye eklenen rastgele 0..ms")
    parser.add_argument("--hiz", type=float, default=DEFAULT_RATE_HZ, help="saniyede veri mesajı")
    parser.add_argument("--senaryo", choices=SCENARIOS, default="normal",
                        help="normal | esik (sıcaklık 35 °C'ye çıkar) | sensor_hatasi (mesafe 5 sn'de bir "
                             "kesilir) | bozuk (her 20 satırdan biri bozuk) | onaysiz (komutlara cevap yok) "
                             "| kopma (10 sn sonra bağlantıyı keser)")
    return parser


def main() -> None:
    """Sahte Arduino'yu Ctrl+C'ye kadar çalıştırır."""
    args = build_arg_parser().parse_args()
    device = FakeArduino(port=args.port, rate_hz=args.hiz, latency_ms=args.gecikme,
                         jitter_ms=args.titreme, scenario=args.senaryo)
    device.start()
    print(f"Sahte Arduino hazır: {device.url}  senaryo: {args.senaryo}  (durdurmak için Ctrl+C)", flush=True)
    try:
        while True:
            time.sleep(1.0)
    except KeyboardInterrupt:
        print(f"Durduruluyor. Bozuk gelen satır: {device.bad_lines}")
    finally:
        device.stop()


if __name__ == "__main__":
    main()
