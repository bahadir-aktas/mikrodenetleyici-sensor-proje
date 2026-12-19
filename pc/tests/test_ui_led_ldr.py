"""Faz 9A M4: Ölçümler sekmesinde LED → LDR gecikme ölçümü (G63 / OLC-06)."""
import pytest

from panel.led_ldr import OFF_SETTLE_S, RATE_HZ
from panel.protocol import DataMsg
from panel.reader import CLOSED, CONNECTED
from panel.ui.main_window import MainWindow

from .test_ui_komut import SpyWorker


def _data(seq: int, light: int = 30, mode: str = "M") -> DataMsg:
    return DataMsg(seq, seq * 10, 24.0, light, 87.4, 0, 0, mode, 0)


def _connected(win: MainWindow) -> SpyWorker:
    spy = SpyWorker()
    win._worker = spy
    win.on_status(CONNECTED)
    spy.sent.clear()
    return spy


def _led_cmds(spy: SpyWorker) -> list[tuple]:
    return [c for c in spy.sent if c[0] in ("LED", "RATE")]


def test_button_and_row_exist(win: MainWindow) -> None:
    assert win.measure_panel.ldr_button.text() == "LED → LDR ölç"
    assert win.measure_panel.text("led_ldr") == "—"


def test_not_connected(win: MainWindow) -> None:
    win.measure_panel.ldr_button.click()
    assert "Bağlı değil" in win.measure_panel.text("led_ldr")


def test_refused_in_auto_mode(win: MainWindow) -> None:
    spy = _connected(win)
    win.on_data(_data(1, mode="A"), 1.0)
    win.measure_panel.ldr_button.click()
    assert "Manuel" in win.measure_panel.text("led_ldr")
    assert _led_cmds(spy) == []
    win._worker = None


def test_run_sets_rate_measures_and_restores(win: MainWindow) -> None:
    spy = _connected(win)
    clock = [1.0]
    win._ldr_clock = lambda: clock[0]
    win.on_data(_data(1), 1.0)
    win.start_led_ldr_measurement(trials=2, now=1.0)
    assert _led_cmds(spy) == [("RATE", RATE_HZ), ("LED", 0)]
    assert not win.measure_panel.ldr_button.isEnabled()
    t, seq = 1.0, 1
    for _ in range(2):
        while ("LED", 255) not in spy.sent[-1:]:
            t += 0.01
            seq += 1
            clock[0] = t
            win.on_data(_data(seq), t)
            win.refresh(now=t)
        t += 0.03
        seq += 1
        win.on_data(_data(seq, light=80), t)
    win.refresh(now=t)
    assert win.led_ldr.done and win.led_ldr.ok and len(win.led_ldr.samples) == 2
    assert spy.sent[-1] == ("RATE", 20)                  # seçili hıza dönüldü
    assert "ortanca" in win.measure_panel.text("led_ldr")
    assert win.measure_panel.ldr_button.isEnabled()
    assert any("LED → LDR" in e for e in win.event_log.entries())
    win._worker = None


def test_disconnect_cancels(win: MainWindow) -> None:
    spy = _connected(win)
    win.on_data(_data(1), 1.0)
    win.start_led_ldr_measurement(trials=2, now=1.0)
    win.on_status(CLOSED)
    win.refresh(now=1.0 + OFF_SETTLE_S)
    assert win.led_ldr.done and not win.led_ldr.ok
    assert "kesildi" in win.measure_panel.text("led_ldr")
    assert win.measure_panel.ldr_button.isEnabled()


def test_samples_in_measurement_csv(win: MainWindow, tmp_path) -> None:
    spy = _connected(win)
    clock = [1.0]
    win._ldr_clock = lambda: clock[0]
    win.on_data(_data(1), 1.0)
    win.start_led_ldr_measurement(trials=1, now=1.0)
    t, seq = 1.0, 1
    while ("LED", 255) not in spy.sent[-1:]:
        t += 0.01
        seq += 1
        clock[0] = t
        win.on_data(_data(seq), t)
        win.refresh(now=t)
    win.on_data(_data(seq + 1, light=80), t + 0.025)
    path = tmp_path / "olcum.csv"
    win.save_measurements(str(path))
    text = path.read_text(encoding="utf-8-sig")
    assert "led_ldr_ms" in text
    assert win.led_ldr.samples == [pytest.approx(25.0)]
    win._worker = None
