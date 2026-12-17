"""Arduino'yu dinleyen işçi (G14, G27; BAG-02/03, MIM-01, MIM-03, ILT-05).

SerialWorker ayrı bir QThread'de çalışır: portu açar, "hazırım" ($H) bekler, zaman
aşımlı okuma döngüsüyle satırları çözer ve sonuçları yalnız sinyalle gönderir. Hiçbir
arayüz nesnesine dokunmaz. Kalp atışı için saniyede bir ping yollar; 2 sn geçerli mesaj
gelmezse ya da port hata verirse bağlantıyı koptu sayar ve 2 sn arayla yeniden dener.

Durum makinesi: KAPALI -> BAĞLANIYOR -> BAĞLI -> KOPTU -> BAĞLANIYOR ...
İlk bağlantı hiç kurulamazsa (port açılmaz ya da $H gelmez) hata verip KAPALI olur.
Kullanım: worker = SerialWorker(url); thread = start_worker(worker); ... stop_worker(worker, thread)
"""
from __future__ import annotations

import threading
import time

import serial
from PySide6.QtCore import QObject, Qt, QThread, Signal, Slot

from panel.connection import PortOpenError, PortWriteError, SafeWriter, open_port
from panel.protocol import (
    MAX_LINE_FROM_ARDUINO,
    PROTOCOL_VERSION,
    UINT32_MAX,
    AckMsg,
    DataMsg,
    ErrorKind,
    EventMsg,
    HelloMsg,
    PingReply,
    ProtocolError,
    build_command,
    build_ping,
    next_cmd_id,
    parse_line,
)
from panel.state import Counters

# --- Zaman sabitleri (docs/protokol.md bölüm 6) --------------------------------------------
HELLO_TIMEOUT_S = 3.0        # port açıldıktan sonra $H için en çok
LINK_LOST_S = 2.0            # bu kadar geçerli mesaj yoksa KOPTU
HEARTBEAT_S = 1.0            # BAĞLI iken en az bu sıklıkla ping ya da komut
MAX_PINGS_IN_FLIGHT = 64     # gönderim anı saklanan en çok ping (saat farkı tahmini, OLC-05)
RETRY_S = 2.0                # KOPTU'dan sonra yeniden deneme aralığı
COUNTERS_INTERVAL_S = 0.5    # sayaçların arayüze gönderilme sıklığı
MAX_PENDING_BYTES = 4 * MAX_LINE_FROM_ARDUINO   # satır sonu gelmeyen veri en çok bu kadar birikir

# --- Durumlar (arayüz bunları Türkçe metne çevirir) ---------------------------------------------
CLOSED = "KAPALI"
CONNECTING = "BAGLANIYOR"
CONNECTED = "BAGLI"
LOST = "KOPTU"

NO_HELLO_MESSAGE = ("Arduino yanıt vermiyor: 3 sn içinde \"hazırım\" mesajı gelmedi. "
                    "Doğru port mu, Arduino kodu yüklü mü?")


class _LineReader:
    """Zaman aşımlı okumadan tam satırlar çıkarır (yarım satır sonraki okumaya kalır)."""

    def __init__(self, port) -> None:
        self._port = port
        self._pending = b""

    def read_lines(self) -> tuple[list[bytes], float, bool]:
        """En çok okuma zaman aşımı kadar bekler. (satırlar, varış anı, taşma oldu mu)."""
        chunk = self._port.read(max(1, self._port.in_waiting))
        t_arrival = time.perf_counter()
        if not chunk:
            return [], t_arrival, False
        self._pending += chunk
        *lines, self._pending = self._pending.split(b"\n")
        overflow = len(self._pending) > MAX_PENDING_BYTES
        if overflow:
            self._pending = b""          # satır sonu gelmeyen çöp: at, bir bozuk say
        return lines, t_arrival, overflow


class SerialWorker(QObject):
    """Seri port dinleyicisi. Sinyaller iş parçacıkları arasında kuyrukla iletilir."""

    status = Signal(str)                  # CLOSED / CONNECTING / CONNECTED / LOST
    hello = Signal(object)                # HelloMsg
    data = Signal(object, float)          # DataMsg, varış anı (perf_counter)
    ack = Signal(object, float)           # AckMsg, varış anı (perf_counter; OLC-02)
    event = Signal(object)                # EventMsg
    ping_reply = Signal(object, float)    # PingReply, varış anı
    clock_sample = Signal(float, float, int)   # ping gönderim anı, cevap varış anı, millis (OLC-05)
    counters = Signal(dict)               # Counters.as_dict()
    error = Signal(str)                   # kullanıcıya gösterilecek Türkçe mesaj
    finished = Signal()

    def __init__(
        self,
        url: str,
        *,
        hello_timeout_s: float = HELLO_TIMEOUT_S,
        link_lost_s: float = LINK_LOST_S,
        heartbeat_s: float = HEARTBEAT_S,
        retry_s: float = RETRY_S,
        slow_reader_ms: float = 0.0,
    ) -> None:
        super().__init__()
        self.url = url
        self.hello_timeout_s = hello_timeout_s
        self.link_lost_s = link_lost_s
        self.heartbeat_s = heartbeat_s
        self.retry_s = retry_s
        self.slow_reader_ms = slow_reader_ms     # test modu: her satırda bilerek bekler (MIM-01)
        self.state = CLOSED
        self.run_thread: QThread | None = None   # run()'ın çalıştığı iş parçacığı (test için)
        self._stop = threading.Event()
        self._counters = Counters()
        self._writer: SafeWriter | None = None   # yalnız BAĞLI iken dolu
        self._send_lock = threading.Lock()       # komut numarası + yazma birlikte
        self._cmd_id = 0
        self._ping_id = 0
        self._ping_sent: dict[int, float] = {}   # yolda olan ping'lerin gönderim anı (OLC-05)
        self._counters_sent_at = 0.0

    # --- Diğer iş parçacıklarından çağrılabilir ------------------------------------------------
    def stop(self) -> None:
        """Okumayı durdurur; döngü en geç bir okuma zaman aşımında biter."""
        self._stop.set()

    def send_command(self, name: str, *values) -> int | None:
        """Komut gönderir, numarasını döndürür. BAĞLI değilse ya da yazılamazsa None."""
        with self._send_lock:
            writer = self._writer
            if writer is None or self.state != CONNECTED:
                return None
            cmd_id = next_cmd_id(self._cmd_id)
            try:
                writer.write_line(build_command(cmd_id, name, *values))
            except PortWriteError:
                return None                      # kopma okuma döngüsünde algılanır
            self._cmd_id = cmd_id
            return cmd_id

    def send_ping(self) -> tuple[int, float] | None:
        """Ping gönderir: (numara, gönderim anı). BAĞLI değilse ya da yazılamazsa None."""
        with self._send_lock:
            return self._send_ping_locked()

    def _send_ping_locked(self) -> tuple[int, float] | None:
        writer = self._writer
        if writer is None or self.state != CONNECTED:
            return None
        ping_id = self._ping_id + 1 if self._ping_id < UINT32_MAX else 0
        try:
            writer.write_line(build_ping(ping_id))
        except PortWriteError:
            return None
        self._ping_id = ping_id
        if len(self._ping_sent) >= MAX_PINGS_IN_FLIGHT:      # cevapsız kalanlar birikmesin
            self._ping_sent.pop(next(iter(self._ping_sent)))
        self._ping_sent[ping_id] = writer.last_write
        return ping_id, writer.last_write

    # --- İş parçacığında çalışan döngü ---------------------------------------------------------
    @Slot()
    def run(self) -> None:
        self.run_thread = QThread.currentThread()
        ever_connected = False
        try:
            while not self._stop.is_set():
                ever_connected = self._session(ever_connected) or ever_connected
                if self._stop.is_set() or not ever_connected:
                    break
                self._set_state(LOST)
                self._sleep(self.retry_s)
        finally:
            self._set_state(CLOSED)
            self.counters.emit(self._counters.as_dict())
            self.finished.emit()

    def _session(self, reconnecting: bool) -> bool:
        """Bir bağlantı denemesi. BAĞLI olunduysa True (sonra kopmuş ya da durdurulmuş)."""
        self._set_state(CONNECTING)
        try:
            port = open_port(self.url)
        except PortOpenError as exc:
            if not reconnecting:
                self.error.emit(str(exc))
            return False
        try:
            lines = _LineReader(port)
            if not self._wait_hello(lines):
                if not reconnecting and not self._stop.is_set():
                    self.error.emit(NO_HELLO_MESSAGE)
                return False
            with self._send_lock:
                self._writer = SafeWriter(port)
                self._set_state(CONNECTED)
            self._connected_loop(lines)
            if not self._stop.is_set():
                self._counters.disconnects += 1
            return True
        finally:
            with self._send_lock:
                self._writer = None
            port.close()

    def _wait_hello(self, lines: _LineReader) -> bool:
        """$H gelene kadar okur; öncesindeki her şey (kart açılış çöpü) atılır."""
        deadline = time.perf_counter() + self.hello_timeout_s
        while not self._stop.is_set() and time.perf_counter() < deadline:
            try:
                raw_lines, t_arrival, _ = lines.read_lines()
            except (serial.SerialException, OSError):
                return False
            for i, raw in enumerate(raw_lines):
                try:
                    msg = parse_line(raw.decode("ascii", errors="replace"))
                except ProtocolError:
                    continue
                if isinstance(msg, HelloMsg):
                    self._on_hello(msg)
                    for rest in raw_lines[i + 1:]:      # aynı okumada gelen sonraki satırlar
                        self._handle(rest, t_arrival)
                    return True
        return False

    def _connected_loop(self, lines: _LineReader) -> None:
        """BAĞLI: oku, çöz, sinyal gönder; kalp atışı ve kopma denetimi."""
        last_valid = time.perf_counter()
        while not self._stop.is_set():
            try:
                raw_lines, t_arrival, overflow = lines.read_lines()
            except (serial.SerialException, OSError):
                return                                   # kablo çekildi / bağlantı kapandı
            if overflow:
                self._counters.count_bad(ErrorKind.TOO_LONG)
            for raw in raw_lines:
                if self._handle(raw, t_arrival):
                    last_valid = t_arrival
                if self.slow_reader_ms:
                    time.sleep(self.slow_reader_ms / 1000.0)
            now = time.perf_counter()
            if now - last_valid > self.link_lost_s:
                return
            if not self._heartbeat(now):
                return
            if now - self._counters_sent_at >= COUNTERS_INTERVAL_S:
                self._emit_counters(now)

    def _handle(self, raw: bytes, t_arrival: float) -> bool:
        """Bir satırı çözüp ilgili sinyali gönderir. Geçerli bir Arduino mesajıysa True."""
        try:
            msg = parse_line(raw.decode("ascii", errors="replace"))
        except ProtocolError as exc:
            self._counters.count_bad(exc.kind)
            return False
        if isinstance(msg, DataMsg):
            self._counters.count_data(msg.seq)
            self.data.emit(msg, t_arrival)
        elif isinstance(msg, PingReply):
            self.ping_reply.emit(msg, t_arrival)
            with self._send_lock:
                t_send = self._ping_sent.pop(msg.ping_id, None)
            if t_send is not None:
                self.clock_sample.emit(t_send, t_arrival, msg.millis)
        elif isinstance(msg, AckMsg):
            self.ack.emit(msg, t_arrival)
        elif isinstance(msg, EventMsg):
            self.event.emit(msg)
        elif isinstance(msg, HelloMsg):
            self._on_hello(msg)                          # kart kendiliğinden yeniden başladı
        else:                                            # $C ya da sorusuz $P: Arduino göndermez
            self._counters.count_bad(ErrorKind.UNKNOWN_TYPE)
            return False
        return True

    def _on_hello(self, msg: HelloMsg) -> None:
        self._counters.new_session()
        self.hello.emit(msg)
        if msg.proto != PROTOCOL_VERSION:
            self.error.emit(f"Uyumsuz protokol: Arduino sürüm {msg.proto}, program sürüm "
                            f"{PROTOCOL_VERSION}. Arduino kodunu ya da programı güncelleyin.")

    def _heartbeat(self, now: float) -> bool:
        """Son yazmadan beri heartbeat_s geçtiyse ping yollar. Yazılamazsa False."""
        with self._send_lock:
            writer = self._writer
            if writer is None:
                return False
            if writer.last_write is not None and now - writer.last_write < self.heartbeat_s:
                return True
            return self._send_ping_locked() is not None

    def _emit_counters(self, now: float) -> None:
        self._counters_sent_at = now
        self.counters.emit(self._counters.as_dict())

    def _set_state(self, state: str) -> None:
        if state != self.state:
            self.state = state
            self.status.emit(state)
            self._emit_counters(time.perf_counter())

    def _sleep(self, seconds: float) -> None:
        """Durdurma isteğine hemen tepki veren bekleme."""
        self._stop.wait(seconds)


def start_worker(worker: SerialWorker) -> QThread:
    """İşçiyi yeni bir QThread'e taşıyıp başlatır (moveToThread unutulmasın diye tek yerde)."""
    thread = QThread()
    worker.moveToThread(thread)
    thread.started.connect(worker.run)
    # quit doğrudan çağrılır: ana iş parçacığı wait() ile beklerken de iş parçacığı biter
    worker.finished.connect(thread.quit, Qt.ConnectionType.DirectConnection)
    thread.start()
    return thread


def stop_worker(worker: SerialWorker, thread: QThread, timeout_ms: int = 5000) -> bool:
    """Durdurur ve bitmesini bekler. Süresinde bittiyse True."""
    worker.stop()
    return thread.wait(timeout_ms)
