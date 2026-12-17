"""Faz 7 M1: gerçek Arduino kodu (arduino/sensor_panel) sanal Uno'da: iskelet, $H, $D, ping.

Kod her test modülünde bir kez derlenir; seri porta her yeni bağlanışta sanal kart baştan başlar
(gerçek kartta port açılınca reset). Ölçütler: faz-7-arduino.md adım 7-1 ve 7-10.
"""
from __future__ import annotations

import sys
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
import serial

from sanal import VirtualArduino

REPO = Path(__file__).resolve().parents[2]
SKETCH_DIR = REPO / "arduino" / "sensor_panel"
sys.path.insert(0, str(REPO / "pc" / "tests"))
sys.path.insert(0, str(REPO / "tools"))

from derle import compile_sketch  # noqa: E402
from panel.protocol import DataMsg, HelloMsg, PingReply, ProtocolError, build_ping, encode, parse_line  # noqa: E402
from sozlesme import run_contract  # noqa: E402

BAUD = 115200
READ_TIMEOUT_S = 0.5
HELLO_TIMEOUT_S = 3.0
FIRMWARE_VERSION = "0.1.0"
UNO_RAM_BYTES = 2048
RAM_LIMIT = 0.75                  # 7-10: RAM < %75
RATE_WINDOW_S = 60.0              # 7-1: 60 sn'de 1200 ± %2
RATE_HZ = 20
RATE_TOLERANCE = 0.02


@pytest.fixture(scope="module")
def arduino(tmp_path_factory: pytest.TempPathFactory) -> Iterator[VirtualArduino]:
    """Ana Arduino kodu sanal Uno'da (modül boyunca tek köprü)."""
    device = VirtualArduino(SKETCH_DIR, build_dir=tmp_path_factory.mktemp("sensor_panel"))
    device.start()
    yield device
    device.close()


def open_port(device: VirtualArduino) -> serial.SerialBase:
    """Sanal kartın seri portu (gerçek kartla aynı pySerial yolu)."""
    return serial.serial_for_url(device.serial_url, baudrate=BAUD, timeout=READ_TIMEOUT_S)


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


def test_firmware_compiles_clean_and_small(tmp_path: Path) -> None:
    """7-10: derleme uyarısız, RAM %75'in altında."""
    result = compile_sketch(SKETCH_DIR, tmp_path)
    print(f"Flash {result.flash_bytes} bayt, RAM {result.ram_bytes} bayt (%{100 * result.ram_bytes / UNO_RAM_BYTES:.0f})")
    assert result.warnings == ""
    assert result.ram_bytes < UNO_RAM_BYTES * RAM_LIMIT


def test_hello_is_first_message(arduino: VirtualArduino) -> None:
    """Açılışta ilk mesaj $H,1,0.1.0 (protokol 5.1), 3 sn içinde."""
    with open_port(arduino) as port:
        started = time.perf_counter()
        messages = read_messages(port, 1.0)
    assert messages, "hiç satır gelmedi"
    line, first = messages[0]
    assert isinstance(first, HelloMsg), line
    assert (first.proto, first.fw) == (1, FIRMWARE_VERSION)
    assert time.perf_counter() - started < HELLO_TIMEOUT_S


def test_data_lines_are_canonical(arduino: VirtualArduino) -> None:
    """$D satırları biçimce protokolle birebir aynı; açılış ayarları (bölüm 7) ve ardışık sıra no."""
    with open_port(arduino) as port:
        messages = read_messages(port, 1.5)
    data = [(line, msg) for line, msg in messages if isinstance(msg, DataMsg)]
    assert not [m for m in messages if isinstance(m[1], ProtocolError)]
    assert len(data) >= 20
    for line, msg in data:
        assert encode(msg) == line          # ondalık hane, boşluk, büyük harf onaltılık kod aynı
        assert (msg.led, msg.fan, msg.mode) == (0, 0, "M")
    seqs = [msg.seq for _, msg in data]
    assert seqs[0] == 0
    assert seqs == list(range(seqs[0], seqs[0] + len(seqs)))
    millis = [msg.millis for _, msg in data]
    assert millis == sorted(millis)


def test_default_sensor_values(arduino: VirtualArduino) -> None:
    """Köprü varsayılanları (0,25 V, 2,5 V, 100 cm) $D'ye doğru çevrilir: 25,0 °C ±0,5, %50 ±1, 100,0 cm ±1.

    Her mesaja bakılır: mesafe ölçümü seri gönderimle çakıştığında da doğru kalmalı (pulseIn döngü
    sayarak ölçtüğü için kesmelerle %4'e kadar kısa ölçüyordu; Faz 7 M1)."""
    arduino.send_control({"a0_volt": 0.25, "a1_volt": 2.5, "mesafe_cm": 100, "yanki": True})
    with open_port(arduino) as port:
        messages = read_messages(port, 2.0)
    data = [msg for _, msg in messages if isinstance(msg, DataMsg)]
    assert len(data) >= 20
    for msg in data:
        assert msg.temp is not None and abs(msg.temp - 25.0) <= 0.5, msg
        assert msg.light is not None and abs(msg.light - 50) <= 1, msg
        assert msg.dist is not None and abs(msg.dist - 100.0) <= 1.0, msg
        assert msg.err_mask == 0, msg


def test_ping_reply_uses_same_clock(arduino: VirtualArduino) -> None:
    """$P cevabı aynı numarayla gelir; millis değeri $D'lerin saatiyle aynı (veri yaşı, OLC-05)."""
    with open_port(arduino) as port:
        read_messages(port, 0.5)
        port.write((build_ping(42) + "\n").encode("ascii"))
        messages = read_messages(port, 0.5)
    replies = [msg for _, msg in messages if isinstance(msg, PingReply)]
    assert [r.ping_id for r in replies] == [42]
    data_millis = [msg.millis for _, msg in messages if isinstance(msg, DataMsg)]
    assert data_millis, "ping sonrası veri gelmedi"
    nearest = min(abs(m - replies[0].millis) for m in data_millis)
    assert nearest <= 60                    # en yakın $D en çok bir gönderim aralığı (50 ms) uzakta


def test_contract_passes(arduino: VirtualArduino) -> None:
    """Ortak sözleşme testi (G16 sanal yarısı): $H, 100 $D hatasız, sıra ardışık, 10 ping, 20 ± 1 Hz."""
    result = run_contract(arduino.serial_url)
    print(f"hız {result.rate_hz:.2f} Hz, en uzun ping {result.max_rtt_ms:.1f} ms")
    assert result.ok, result.problems


def test_rate_over_60_seconds(arduino: VirtualArduino) -> None:
    """7-1: 60 sn'de 1200 ± %2 veri mesajı, kayıpsız (mesafe ölçümü açıkken)."""
    with open_port(arduino) as port:
        read_messages(port, 0.5)            # açılışı ve $H'yi geç
        messages = read_messages(port, RATE_WINDOW_S)
    seqs = [msg.seq for _, msg in messages if isinstance(msg, DataMsg)]
    expected = RATE_WINDOW_S * RATE_HZ
    print(f"{RATE_WINDOW_S:.0f} sn'de {len(seqs)} veri mesajı (beklenen {expected:.0f})")
    assert abs(len(seqs) - expected) <= expected * RATE_TOLERANCE
    assert seqs == list(range(seqs[0], seqs[0] + len(seqs)))
