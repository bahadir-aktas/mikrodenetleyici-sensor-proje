"""connection.py testleri: port listesi, port açma, Türkçe hata mesajları, kilitli yazma (BAG-01, BAG-04, BAG-05, MIM-04)."""
import sys
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest
import serial

from panel import connection
from panel.connection import (
    BUSY_MESSAGE,
    PortOpenError,
    PortWriteError,
    SafeWriter,
    describe_open_error,
    list_ports,
    open_port,
)

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "sahte_arduino"))
from sahte_arduino import FakeArduino  # noqa: E402

# pyserial'in Windows'ta verdiği gerçek metinler (COM99 ve socket denemesiyle görüldü, 2026-12-17)
WIN_BUSY = serial.SerialException(
    "could not open port 'COM3': PermissionError(13, 'Access is denied.', None, 5)")
WIN_NOT_FOUND = serial.SerialException(
    "could not open port 'COM99': FileNotFoundError(2, 'The system cannot find the file specified.', None, 2)")
SOCKET_REFUSED = serial.SerialException(
    "Could not open port socket://127.0.0.1:1: [WinError 10061] No connection could be made "
    "because the target machine actively refused it")


@pytest.fixture
def fake() -> Iterator[FakeArduino]:
    device = FakeArduino(port=0, hello_delay_s=0.1)
    device.start()
    yield device
    device.stop()


# --- Port listesi ------------------------------------------------------------------------
def test_list_ports_sorted_with_description(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_ports = [SimpleNamespace(device="COM5", description="USB-SERIAL CH340 (COM5)"),
                  SimpleNamespace(device="COM3", description="Arduino Uno (COM3)")]
    monkeypatch.setattr(connection.list_ports_mod, "comports", lambda: fake_ports)
    assert list_ports() == [("COM3", "Arduino Uno (COM3)"), ("COM5", "USB-SERIAL CH340 (COM5)")]


def test_list_ports_real_call_returns_list() -> None:
    """Gerçek çağrı çökmez (kart takılı olmayabilir; liste boş olabilir)."""
    assert isinstance(list_ports(), list)


# --- Hata mesajları (BAG-05) ---------------------------------------------------------------
def test_busy_port_message() -> None:
    assert describe_open_error(WIN_BUSY, "COM3") == BUSY_MESSAGE
    assert "Serial Monitor" in BUSY_MESSAGE


def test_busy_port_message_turkish_windows() -> None:
    """Türkçe Windows'ta metin yerelleşir; PermissionError adı yine görünür."""
    exc = serial.SerialException("could not open port 'COM3': PermissionError(13, 'Erişim engellendi.', None, 5)")
    assert describe_open_error(exc, "COM3") == BUSY_MESSAGE


def test_not_found_message() -> None:
    msg = describe_open_error(WIN_NOT_FOUND, "COM99")
    assert "COM99" in msg and "bulunamadı" in msg


def test_socket_refused_message() -> None:
    msg = describe_open_error(SOCKET_REFUSED, "socket://127.0.0.1:1")
    assert "Bağlanılamadı" in msg and "socket://127.0.0.1:1" in msg


def test_invalid_url_message() -> None:
    msg = describe_open_error(ValueError("invalid URL, protocol 'foo' not known"), "foo://x")
    assert "Geçersiz port adı" in msg


def test_unknown_error_message_keeps_detail() -> None:
    msg = describe_open_error(serial.SerialException("tuhaf bir şey"), "COM7")
    assert "COM7" in msg and "tuhaf bir şey" in msg


# --- Port açma (BAG-04) ---------------------------------------------------------------------
def test_open_port_socket_url(fake: FakeArduino) -> None:
    port = open_port(fake.url)
    try:
        assert port.is_open
        assert port.baudrate == 115200
        assert port.timeout == connection.READ_TIMEOUT_S
    finally:
        port.close()


def test_open_port_empty_url() -> None:
    with pytest.raises(PortOpenError, match="Port seçilmedi"):
        open_port("  ")


def test_open_port_missing_com_raises_turkish() -> None:
    with pytest.raises(PortOpenError, match="bulunamadı"):
        open_port("COM199")


def test_open_port_invalid_scheme_raises_turkish() -> None:
    with pytest.raises(PortOpenError, match="Geçersiz port adı"):
        open_port("foo://x")


def test_open_port_busy_via_exception_mimic(monkeypatch: pytest.MonkeyPatch) -> None:
    """Gerçek 'port meşgul' Faz 9'da; burada pyserial istisnası taklit edilir."""
    def raise_busy(*args: object, **kwargs: object) -> None:
        raise WIN_BUSY
    monkeypatch.setattr(connection.serial, "serial_for_url", raise_busy)
    with pytest.raises(PortOpenError) as info:
        open_port("COM3")
    assert str(info.value) == BUSY_MESSAGE


# --- Kilitli yazma (MIM-04) ---------------------------------------------------------------
class _SlowSerial:
    """Baytları tek tek, aralarda iş parçacığı değiştirerek yazan sahte port."""

    def __init__(self) -> None:
        self.out = bytearray()

    def write(self, data: bytes) -> int:
        for b in data:
            self.out.append(b)
            time.sleep(0)
        return len(data)


def _hammer(write, n_threads: int = 4, n_lines: int = 50) -> None:
    def worker(k: int) -> None:
        for i in range(n_lines):
            write(f"$X,{k},{i:04d}*00")
    threads = [threading.Thread(target=worker, args=(k,)) for k in range(n_threads)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()


def _intact(out: bytes) -> bool:
    return all(line.startswith("$X,") and len(line) == len("$X,0,0000*00")
               for line in out.decode().splitlines())


def test_safe_writer_keeps_lines_whole() -> None:
    port = _SlowSerial()
    writer = SafeWriter(port)
    _hammer(writer.write_line)
    lines = port.out.decode().splitlines()
    assert len(lines) == 200 and _intact(port.out)


def test_unlocked_writes_do_interleave() -> None:
    """Kilit olmasa satırlar karışır: yukarıdaki test boş geçmiyor."""
    port = _SlowSerial()
    _hammer(lambda line: port.write((line + "\n").encode()))
    assert not _intact(port.out)


def test_safe_writer_appends_newline_and_tracks_time() -> None:
    port = _SlowSerial()
    writer = SafeWriter(port)
    assert writer.last_write is None
    before = time.perf_counter()
    writer.write_line("$P,1*30")
    assert bytes(port.out) == b"$P,1*30\n"
    assert writer.last_write is not None and writer.last_write >= before


def test_safe_writer_rejects_embedded_newline_and_non_ascii() -> None:
    writer = SafeWriter(_SlowSerial())
    with pytest.raises(ValueError):
        writer.write_line("$P,1*30\n$P,2*33")
    with pytest.raises(ValueError):
        writer.write_line("$C,1,LED,ş*00")


def test_safe_writer_wraps_port_errors() -> None:
    class Broken:
        def write(self, data: bytes) -> int:
            raise serial.SerialException("write failed: [WinError 22]")
    with pytest.raises(PortWriteError, match="yazılamadı"):
        SafeWriter(Broken()).write_line("$P,1*30")
