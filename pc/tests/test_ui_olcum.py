"""Pencere üzerinde ölçümler, sahte Arduino ile (OLC-02, OLC-03, MIM-01; hız hedefleri).

Hedefler docs/baglam-paketi.md bölüm 2: komut onayı ≤ 100 ms, değişiklik ekrana ≤ 100 ms'de
yansır, ekran ≥ 25 FPS, olay döngüsü gecikmesi ≤ 50 ms. Sayılar sahte Arduino ile, geçicidir;
gerçek kart ölçümleri Faz 9'da.
"""
from __future__ import annotations

import time

from panel.measure import read_csv, summarize
from panel.ui.main_window import MainWindow

CONNECT_MS = 3000
TARGET_MS = 100.0


def _connect(qtbot, win: MainWindow, url: str) -> None:
    win.connect_to(url)
    qtbot.waitUntil(lambda: win.status_text() == "Bağlı", timeout=CONNECT_MS)
    qtbot.waitUntil(lambda: win.state.last is not None, timeout=CONNECT_MS)


def test_command_latency_within_target(qtbot, win: MainWindow, start_fake) -> None:
    """5-3 (OLC-02): gönderim → onay süreleri kaydedilir; ortanca ve %95 ≤ 100 ms."""
    _connect(qtbot, win, start_fake("normal").url)
    for i in range(50):
        level = 100 + i
        win.send_command("LED", level)
        qtbot.waitUntil(lambda lv=level: win.commands.result_text() == f"LED {lv} uygulandı",
                        timeout=1000)
    stats = summarize(win.command_latency.values())
    assert stats.n == 50
    assert stats.median <= TARGET_MS and stats.p95 <= TARGET_MS


def test_change_reaches_screen_within_target(qtbot, win: MainWindow, start_fake) -> None:
    """5-3b: sahte Arduino değeri değiştirdiği an → değer ekranda çizildiği an; %95 ≤ 100 ms."""
    device = start_fake("normal")
    _connect(qtbot, win, device.url)
    delays: list[float] = []
    pending: dict[str, float] = {}

    def on_redraw(now: float) -> None:
        last = win.state.last
        if pending and last is not None and last.temp == pending["value"]:
            delays.append((now - pending.pop("t")) * 1000.0)
            pending.clear()

    win.redrawn.connect(on_redraw)
    for i in range(200):
        value = 50.0 + (i % 2)                      # her seferinde farklı değer
        pending.update(value=value, t=device.set_temp(value))
        qtbot.waitUntil(lambda: not pending, timeout=1000)
        assert win.gauges["temp"].value_text().startswith(f"{value:.1f}")
    stats = summarize(delays)
    assert stats.n == 200
    assert stats.p95 <= TARGET_MS


def _run_for(qtbot, seconds: float) -> None:
    qtbot.wait(int(seconds * 1000))


def test_fps_at_20_hz(qtbot, win: MainWindow, start_fake) -> None:
    """5-4 (OLC-03, MIM-02): 20 Hz veride ekran ≥ 25 FPS; turlar arası süre kaydı tutulur."""
    _connect(qtbot, win, start_fake("normal", rate_hz=20).url)
    _run_for(qtbot, 3.0)
    assert win.frames.fps(time.perf_counter()) >= 25
    stats = summarize(win.frames.intervals.values())
    assert stats.n >= 75 and stats.median <= 40.0


def test_event_loop_responsive_with_slow_reader(qtbot, start_fake) -> None:
    """5-4 (MIM-01): okuyucu bilerek yavaşlatılsa da olay döngüsü gecikmesi ≤ 50 ms, FPS ≥ 25."""
    win = MainWindow(reader_options={"slow_reader_ms": 40.0})
    qtbot.addWidget(win)
    try:
        _connect(qtbot, win, start_fake("normal", rate_hz=20).url)
        win.loop_lag.log.clear()
        _run_for(qtbot, 3.0)
        lag = summarize(win.loop_lag.log.values())
        assert lag.n >= 100
        assert lag.max <= 50.0
        assert win.frames.fps(time.perf_counter()) >= 25
    finally:
        win.close()
        assert win.worker_stopped()


# --- 5-5 Ölçüm paneli + CSV (OLC-04) -----------------------------------------------------------
def test_panel_shows_live_fps_and_loop_lag(qtbot, win: MainWindow) -> None:
    qtbot.waitUntil(lambda: "FPS" in win.measure_panel.text("screen"), timeout=2000)
    assert "ms" in win.measure_panel.text("loop")


def test_measure_without_connection(win: MainWindow) -> None:
    win.measure_panel.measure_button.click()
    assert win.measure_panel.text("rtt") == "Bağlı değil: ölçüm yapılamadı"


def test_measure_button_runs_ping_measurement(qtbot, win: MainWindow, start_fake) -> None:
    _connect(qtbot, win, start_fake("normal").url)
    win.ping_count = 50
    win.measure_panel.measure_button.click()
    assert not win.measure_panel.measure_button.isEnabled()
    qtbot.waitUntil(lambda: win.measure_panel.measure_button.isEnabled(), timeout=5000)
    assert "n=50" in win.measure_panel.text("rtt")
    assert "ortanca" in win.measure_panel.text("rtt")


def test_save_measurements_csv_round_trip(qtbot, win: MainWindow, start_fake, tmp_path) -> None:
    device = start_fake("normal")
    _connect(qtbot, win, device.url)
    win.ping_count = 20
    win.measure_panel.measure_button.click()
    qtbot.waitUntil(lambda: win.measure_panel.measure_button.isEnabled(), timeout=5000)
    win.send_command("LED", 10)
    qtbot.waitUntil(lambda: win.commands.result_text() == "LED 10 uygulandı", timeout=1000)
    qtbot.wait(600)                               # ekran turları birikmesi için (≈18 tur)
    path = tmp_path / "olcum.csv"
    win.save_measurements(path)
    conditions, series = read_csv(path)
    assert conditions["port"] == device.url
    assert "geçici" in conditions["not"]
    assert len(series["rtt_ms"]) == 20
    assert len(series["komut_ms"]) == 1
    assert len(series["cizim_arasi_ms"]) > 10
    assert len(series["olay_dongusu_ms"]) > 10


# --- 5-6 Bloke eden mod (OLC-07; bilerek yanlış tasarım, yalnız karşılaştırma için) -------------
def test_blocking_mode_works_but_reads_in_main_thread(qtbot, start_fake) -> None:
    from PySide6.QtCore import QThread
    win = MainWindow(reader_mode="bloke")
    qtbot.addWidget(win)
    try:
        _connect(qtbot, win, start_fake("normal").url)
        assert win._worker.thread() is QThread.currentThread()     # okuma ana iş parçacığında
        win.send_command("LED", 30)
        qtbot.waitUntil(lambda: win.commands.result_text() == "LED 30 uygulandı", timeout=2000)
        win.disconnect()
        assert win.status_text() == "Kapalı"
        assert win.worker_stopped()
    finally:
        win.close()
        assert win.worker_stopped()


def test_unknown_reader_mode_rejected() -> None:
    import pytest
    with pytest.raises(ValueError):
        MainWindow(reader_mode="yok")
