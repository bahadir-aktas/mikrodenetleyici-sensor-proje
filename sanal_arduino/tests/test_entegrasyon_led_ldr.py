"""Faz 9A M4: LED → LDR ölçümü uçtan uca, gerçek Arduino koduyla (sanal Uno + köprünün ışık modeli).

Sanaldaki sayı modelin sayısıdır (LDR tau 20 ms varsayımı); raporda yalnız gerçek kart ölçümü kullanılır
(Faz 9). Bu test ölçüm zincirinin çalıştığını ve sonucun makul aralıkta olduğunu gösterir.
"""
from __future__ import annotations

import time

from test_entegrasyon_arayuz import _connect, board, win  # noqa: F401  (fikstürler)

from panel.ui.main_window import MainWindow

MODEL = {"karanlik_volt": 1.5, "aydinlik_volt": 4.0, "tau_ms": 20}
TRIALS = 5


def test_led_ldr_measurement_on_virtual_board(qtbot, win: MainWindow, board) -> None:  # noqa: F811
    board.send_control({"led_isik": MODEL})
    _connect(qtbot, win, board)
    win.start_led_ldr_measurement(trials=TRIALS)
    qtbot.waitUntil(lambda: win.led_ldr.done, timeout=TRIALS * 2000 + 3000)
    meter = win.led_ldr
    assert meter.ok, meter.result_text()
    assert len(meter.samples) == TRIALS
    # Beklenen: komut + uygulama ~1-3 ms, model eşiği ~2 ms, örnekleme ≤10 ms, 100 Hz bekleyişi ≤10 ms
    assert all(2.0 <= ms <= 80.0 for ms in meter.samples), meter.samples
    assert "ortanca" in win.measure_panel.text("led_ldr")
    qtbot.wait(2500)                                      # ölçüm sonrası seçili hıza (20 Hz) dönüldü
    rate = win.data_rate.rate(time.perf_counter())
    assert 18.0 <= rate <= 22.0, rate


def test_led_ldr_reports_when_ldr_does_not_see_led(qtbot, win: MainWindow, board) -> None:  # noqa: F811
    """Model kapalı (LDR LED'i görmüyor): 3 başarısız denemeden sonra anlaşılır neden."""
    _connect(qtbot, win, board)
    win.start_led_ldr_measurement(trials=TRIALS)
    qtbot.waitUntil(lambda: win.led_ldr.done, timeout=8000)
    assert not win.led_ldr.ok
    assert "LDR LED'e bakıyor mu" in win.measure_panel.text("led_ldr")
