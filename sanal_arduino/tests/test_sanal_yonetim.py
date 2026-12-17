"""sanal.py yönetim testleri: adres biçimi, başlatma hatasında temizlik, köprü çökünce anlaşılır hata."""
from pathlib import Path

import pytest

import sanal
from sanal import VirtualArduino, VirtualArduinoError

EXAMPLES = Path(sanal.__file__).resolve().parent / "ornekler"


def test_serial_url_uses_ipv4_loopback() -> None:
    """Adres 127.0.0.1 olmalı: köprü yalnız IPv4'te dinler, localhost Windows'ta önce IPv6 dener."""
    arduino = VirtualArduino(EXAMPLES / "blink_seri")
    arduino.serial_port = 7778
    assert arduino.serial_url == "socket://127.0.0.1:7778"


def test_start_failure_stops_bridge(tmp_path, monkeypatch) -> None:
    """Kontrol portuna bağlanılamazsa köprü süreci arkada açık kalmamalı."""
    started = []
    real_popen = sanal.subprocess.Popen

    def recording_popen(*args, **kwargs):
        process = real_popen(*args, **kwargs)
        started.append(process)
        return process

    def refuse(*args, **kwargs):
        raise ConnectionRefusedError("deneme")

    monkeypatch.setattr(sanal.subprocess, "Popen", recording_popen)
    monkeypatch.setattr(sanal.socket, "create_connection", refuse)
    arduino = VirtualArduino(EXAMPLES / "blink_seri", build_dir=tmp_path)
    with pytest.raises(VirtualArduinoError):
        arduino.start()
    bridges = [p for p in started if str(sanal.BRIDGE_SCRIPT) in p.args]  # derleyici de Popen kullanır
    assert len(bridges) == 1
    assert bridges[0].poll() is not None  # köprü süreci bitmiş


def test_control_after_bridge_died_raises_clear_error(run_example) -> None:
    """Köprü çökünce kontrol isteği JSON hatası değil VirtualArduinoError vermeli."""
    arduino = run_example("blink_seri")
    arduino._process.kill()
    arduino._process.wait()
    with pytest.raises(VirtualArduinoError):
        arduino.query_pins()
