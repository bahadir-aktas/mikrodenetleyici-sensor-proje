"""Gerçek Arduino kodu (arduino/sensor_panel) testleri için ortak yardımcılar (Faz 7).

Fikstür `firmware` conftest.py'de; burada seri port açma, mesaj toplama ve sensör senaryosunu
varsayılana döndürme var.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import serial

REPO = Path(__file__).resolve().parents[2]
SKETCH_DIR = REPO / "arduino" / "sensor_panel"
sys.path.insert(0, str(REPO / "pc" / "tests"))
sys.path.insert(0, str(REPO / "tools"))

from panel.protocol import AckMsg, DataMsg, EventMsg, ProtocolError, checksum, parse_line  # noqa: E402

BAUD = 115200
READ_TIMEOUT_S = 0.5
# Köprünün varsayılan sensör senaryosu: 25 °C, %50 ışık, 100 cm, yankı var.
DEFAULT_SENSORS = {"a0_volt": 0.25, "a1_volt": 2.5, "a2_volt": 2.5, "mesafe_cm": 100, "yanki": True,
                   "led_isik": None}


def open_port(device) -> serial.SerialBase:
    """Sanal kartın seri portu (gerçek kartla aynı pySerial yolu); açılınca kart baştan başlar."""
    return serial.serial_for_url(device.serial_url, baudrate=BAUD, timeout=READ_TIMEOUT_S)


def reset_sensors(device) -> None:
    """Senaryo yeniden başlamada korunur; her test varsayılandan başlasın."""
    device.send_control(DEFAULT_SENSORS)


def read_messages(port: serial.SerialBase, seconds: float) -> list[tuple[str, object]]:
    """Belirtilen süre boyunca gelen satırları (ham satır, çözülmüş mesaj ya da hata) toplar."""
    out: list[tuple[str, object]] = []
    deadline = time.perf_counter() + seconds
    while time.perf_counter() < deadline:
        raw = port.readline()
        if not raw:
            continue
        line = raw.decode("ascii", errors="replace").strip()
        try:
            out.append((line, parse_line(line)))
        except ProtocolError as exc:
            out.append((line, exc))
    return out


def data_of(messages: list[tuple[str, object]]) -> list[DataMsg]:
    """Toplanan mesajlardan yalnız $D'ler."""
    return [msg for _, msg in messages if isinstance(msg, DataMsg)]


# Güvenli durum olayları (20, 21): bilgisayar 3 sn sessiz kalınca gelir; sensör testleri ping
# göndermediği için bunları varsayılan olarak saymaz (güvenli durum testleri include_failsafe=True).
FAILSAFE_EVENTS = (20, 21)


def events_of(messages: list[tuple[str, object]], include_failsafe: bool = False) -> list[int]:
    """Toplanan mesajlardan $E olay kodları, geliş sırasıyla."""
    return [msg.code for _, msg in messages
            if isinstance(msg, EventMsg) and (include_failsafe or msg.code not in FAILSAFE_EVENTS)]


def framed(body: str) -> str:
    """'C,5,FAN,1' → '$C,5,FAN,1*KOD' (doğrulama kodu doğru)."""
    return f"${body}*{checksum(body)}"


def send_raw(port: serial.SerialBase, text: str) -> None:
    """Satırı olduğu gibi gönderir (sonuna satır sonu eklenir)."""
    port.write((text + "\n").encode("ascii"))


def wait_ack(port: serial.SerialBase, timeout_s: float = 1.0) -> tuple[AckMsg | None, float]:
    """İlk $A'yı ve beklemeye başlayalı geçen süreyi (ms) döndürür; $D ve diğer satırlar atlanır."""
    start = time.perf_counter()
    while time.perf_counter() - start < timeout_s:
        raw = port.readline()
        if not raw:
            continue
        try:
            msg = parse_line(raw.decode("ascii", errors="replace"))
        except ProtocolError:
            continue
        if isinstance(msg, AckMsg):
            return msg, (time.perf_counter() - start) * 1000
    return None, (time.perf_counter() - start) * 1000


def command(port: serial.SerialBase, text: str) -> tuple[AckMsg | None, float]:
    """Satırı gönderip onayını bekler."""
    send_raw(port, text)
    return wait_ack(port)


def timed_events(port: serial.SerialBase, seconds: float,
                 include_failsafe: bool = False) -> list[tuple[float, int]]:
    """Süre boyunca gelen $E'leri (başlangıçtan geçen sn, olay kodu) olarak toplar."""
    start = time.perf_counter()
    out = []
    while time.perf_counter() - start < seconds:
        raw = port.readline()
        if not raw:
            continue
        try:
            msg = parse_line(raw.decode("ascii", errors="replace"))
        except ProtocolError:
            continue
        if isinstance(msg, EventMsg) and (include_failsafe or msg.code not in FAILSAFE_EVENTS):
            out.append((time.perf_counter() - start, msg.code))
    return out
