"""Sahte Arduino v1: protokolü konuşan TCP sunucusu (kartsız geliştirme için).

Bilgisayar programı buna gerçek kart gibi bağlanır: socket://127.0.0.1:7777
Kullanım (depo kökünden):
    .venv\\Scripts\\python sahte_arduino/sahte_arduino.py --port 7777 [--gecikme 5]

v1: "hazırım", saniyede 20 veri (yavaş değişen değerler), ping cevabı, bozuk gelen
satır sayacı, bağlantı yenilenince yeniden başlama. Komutlar (LED, FAN, MODE ...)
ve senaryolar v2'de (Faz 4b) eklenir; v1 komutları yalnız denetler, cevap vermez.
"""
from __future__ import annotations

import argparse
import math
import random
import socket
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pc"))

from panel.protocol import (  # noqa: E402
    MAX_LINE_TO_ARDUINO,
    MODE_MANUAL,
    PROTOCOL_VERSION,
    DataMsg,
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
BAUD = 115200
BYTES_PER_S = BAUD / 10        # 8N1: bayt başına 10 bit -> 11 520 bayt/sn
SEQ_MODULO = 65536
SOCKET_POLL_S = 0.1            # durdurma isteğini fark etme sıklığı
MAX_SLEEP_S = 0.05             # uzun beklemeler parça parça (durdurma için)

# Yavaş değişen değerler: (orta, genlik, periyot sn, gürültü)
TEMP_WAVE = (24.5, 1.2, 60.0, 0.05)    # ≈23,3–25,7 °C
LIGHT_WAVE = (60.0, 4.0, 45.0, 0.5)    # ≈55–65 %
DIST_WAVE = (85.0, 4.0, 30.0, 0.2)     # ≈80,8–89,2 cm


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
    ) -> None:
        self.host = host
        self.port = port
        self.hello_delay_s = hello_delay_s
        self.rate_hz = rate_hz
        self.latency_ms = latency_ms
        self.jitter_ms = jitter_ms
        self.bad_lines = 0                  # bozuk gelen satır sayısı
        self._rng = random.Random(seed)
        self._stop = threading.Event()
        self._server: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._send_lock = threading.Lock()
        self._wire_free_at = 0.0           # seri hattın boşalacağı an (115200 baud)
        self._boot = 0.0                    # sanal kartın açıldığı an (millis için)

    # --- Yaşam döngüsü ------------------------------------------------------------
    def start(self) -> None:
        """Sunucuyu açar ve arka planda bağlantı beklemeye başlar."""
        self._server = socket.create_server((self.host, self.port))
        self._server.settimeout(SOCKET_POLL_S)
        self.port = self._server.getsockname()[1]
        self._thread = threading.Thread(target=self._serve, name="sahte-arduino", daemon=True)
        self._thread.start()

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

    # --- İç işleyiş ---------------------------------------------------------------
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
        """Tek bağlantı: hazırım, veri döngüsü, gelen satırları okuyan iş parçacığı."""
        conn.settimeout(SOCKET_POLL_S)
        self._boot = time.perf_counter()
        self._wire_free_at = 0.0
        closed = threading.Event()
        ready = threading.Event()
        reader = threading.Thread(target=self._read_loop, args=(conn, closed, ready),
                                  name="sahte-arduino-okuma", daemon=True)
        reader.start()
        try:
            if not self._sleep_until(self._boot + self.hello_delay_s, closed):
                return
            self._send(conn, encode(HelloMsg(PROTOCOL_VERSION, FIRMWARE_VERSION)))
            ready.set()
            self._data_loop(conn, closed)
        except OSError:
            pass
        finally:
            closed.set()
            reader.join(timeout=1.0)

    def _data_loop(self, conn: socket.socket, closed: threading.Event) -> None:
        """Veri mesajları: next += period ile kaymayan zamanlama."""
        period = 1.0 / self.rate_hz
        seq = 0
        next_at = time.perf_counter()
        while self._sleep_until(next_at, closed):
            self._send(conn, encode(self._make_data(seq)))
            seq = (seq + 1) % SEQ_MODULO
            next_at += period

    def _read_loop(self, conn: socket.socket, closed: threading.Event, ready: threading.Event) -> None:
        """Gelen satırları okur; ping'i cevaplar, bozukları sayar."""
        buffer = b""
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
                self._handle_line(conn, raw.decode("ascii", errors="replace"))
        closed.set()

    def _handle_line(self, conn: socket.socket, line: str) -> None:
        """Bir gelen satırı işler."""
        try:
            msg = parse_line(line, max_len=MAX_LINE_TO_ARDUINO)
        except ProtocolError:
            self.bad_lines += 1
            return
        if isinstance(msg, PingRequest):
            try:
                self._send(conn, encode(PingReply(msg.ping_id, self._millis())))
            except OSError:
                pass

    def _send(self, conn: socket.socket, line: str) -> None:
        """Satırı gecikme seçeneği ve 115200 baud hız sınırıyla gönderir."""
        data = (line + "\n").encode("ascii")
        delay = self.latency_ms + self._rng.uniform(0.0, self.jitter_ms)
        if delay > 0:
            time.sleep(delay / 1000.0)
        with self._send_lock:
            wait = self._wire_free_at - time.perf_counter()
            if wait > 0:
                time.sleep(wait)
            conn.sendall(data)
            self._wire_free_at = time.perf_counter() + len(data) / BYTES_PER_S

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

    def _make_data(self, seq: int) -> DataMsg:
        """Şu anki ölçüm değerleriyle veri mesajı (v1: manuel, LED/fan kapalı)."""
        t = time.perf_counter() - self._boot
        return DataMsg(
            seq=seq,
            millis=self._millis(),
            temp=round(self._wave(TEMP_WAVE, t), 1),
            light=round(self._wave(LIGHT_WAVE, t)),
            dist=round(self._wave(DIST_WAVE, t), 1),
            led=0,
            fan=0,
            mode=MODE_MANUAL,
            err_mask=0,
        )


# --- Komut satırı -----------------------------------------------------------------
def build_arg_parser() -> argparse.ArgumentParser:
    """Komut satırı seçenekleri."""
    parser = argparse.ArgumentParser(description="Sahte Arduino (protokol v1, TCP sunucusu)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="TCP portu (varsayılan 7777)")
    parser.add_argument("--gecikme", type=float, default=0.0, help="her gönderime eklenen gecikme, ms")
    parser.add_argument("--titreme", type=float, default=0.0, help="gecikmeye eklenen rastgele 0..ms")
    parser.add_argument("--hiz", type=float, default=DEFAULT_RATE_HZ, help="saniyede veri mesajı")
    return parser


def main() -> None:
    """Sahte Arduino'yu Ctrl+C'ye kadar çalıştırır."""
    args = build_arg_parser().parse_args()
    device = FakeArduino(port=args.port, rate_hz=args.hiz, latency_ms=args.gecikme, jitter_ms=args.titreme)
    device.start()
    print(f"Sahte Arduino hazır: {device.url}  (durdurmak için Ctrl+C)", flush=True)
    try:
        while True:
            time.sleep(1.0)
    except KeyboardInterrupt:
        print(f"Durduruluyor. Bozuk gelen satır: {device.bad_lines}")
    finally:
        device.stop()


if __name__ == "__main__":
    main()
