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

from panel.protocol import DataMsg, EventMsg, ProtocolError, parse_line  # noqa: E402

BAUD = 115200
READ_TIMEOUT_S = 0.5
# Köprünün varsayılan sensör senaryosu: 25 °C, %50 ışık, 100 cm, yankı var.
DEFAULT_SENSORS = {"a0_volt": 0.25, "a1_volt": 2.5, "a2_volt": 2.5, "mesafe_cm": 100, "yanki": True}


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


def events_of(messages: list[tuple[str, object]]) -> list[int]:
    """Toplanan mesajlardan $E olay kodları, geliş sırasıyla."""
    return [msg.code for _, msg in messages if isinstance(msg, EventMsg)]


def timed_events(port: serial.SerialBase, seconds: float) -> list[tuple[float, int]]:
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
        if isinstance(msg, EventMsg):
            out.append((time.perf_counter() - start, msg.code))
    return out
