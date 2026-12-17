"""Pencere üzerinde ölçümler, sahte Arduino ile (OLC-02, OLC-03, MIM-01; hız hedefleri).

Hedefler docs/baglam-paketi.md bölüm 2: komut onayı ≤ 100 ms, değişiklik ekrana ≤ 100 ms'de
yansır, ekran ≥ 25 FPS, olay döngüsü gecikmesi ≤ 50 ms. Sayılar sahte Arduino ile, geçicidir;
gerçek kart ölçümleri Faz 9'da.
"""
from __future__ import annotations

import time

import pytest

from panel.measure import read_csv, summarize
from panel.ui.main_window import MainWindow

CONNECT_MS = 3000
TARGET_MS = 100.0


RULE_COMMANDS = 2          # bağlanınca giden otomatik kural komutları (THR T, THR L; G38)


def _connect(qtbot, win: MainWindow, url: str) -> None:
    """Bağlanır ve bağlanınca giden kural komutlarının onayını bekler (gecikme ölçümüne girerler)."""
    win.connect_to(url)
    qtbot.waitUntil(lambda: win.status_text() == "Bağlı", timeout=CONNECT_MS)
    qtbot.waitUntil(lambda: win.state.last is not None, timeout=CONNECT_MS)
    qtbot.waitUntil(lambda: len(win.command_latency.values()) == RULE_COMMANDS, timeout=CONNECT_MS)


def test_command_latency_within_target(qtbot, win: MainWindow, start_fake) -> None:
    """5-3 (OLC-02): gönderim → onay süreleri kaydedilir; ortanca ve %95 ≤ 100 ms."""
    _connect(qtbot, win, start_fake("normal").url)
    for i in range(50):
        level = 100 + i
        win.send_command("LED", level)
        qtbot.waitUntil(lambda lv=level: win.commands.result_text() == f"LED {lv} uygulandı",
                        timeout=1000)
    stats = summarize(win.command_latency.values())
    assert stats.n == RULE_COMMANDS + 50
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
    assert len(series["komut_ms"]) == RULE_COMMANDS + 1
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
        # Bağlanınca kural (THR) gönderimi "Bağlı" sinyalinin içinden, aynı iş parçacığında olur:
        # gönderim kilidi tutulurken bildirilirse kendini kilitler (M1'de bulunan hata).
        qtbot.waitUntil(lambda: win.commands.result_text() == "THR L 20 30 uygulandı", timeout=2000)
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


# --- İnceleme düzeltmeleri (2026-12-17 15:20) --------------------------------------------------
def test_command_latency_uses_arrival_time(win: MainWindow) -> None:
    """Bulgu 4: komut gecikmesi onayın porttan geldiği anla hesaplanır (ana döngü işleme anı değil)."""
    from panel.protocol import AckMsg

    class Spy:
        def send_command(self, name, *values):
            return 1
    win._worker = Spy()
    win.send_command("LED", 5)
    sent_at = win.tracker.pending()[0].sent_at
    win.on_ack(AckMsg(1, True, None), sent_at + 0.012)
    assert win.command_latency.values() == [pytest.approx(12.0)]
    win._worker = None


def test_disconnect_stops_ping_measurement(qtbot, win: MainWindow, start_fake) -> None:
    """Bulgu 7 + C1: bağlantı kesilince ölçüm durur, düğme açılır, ölçer okuyucudan ayrılır."""
    from panel.protocol import PingReply
    _connect(qtbot, win, start_fake("normal").url)
    worker = win._worker
    win.ping_count = 100000
    win.measure_panel.measure_button.click()
    qtbot.wait(100)
    meter = win.ping_meter
    win.disconnect()
    assert not meter.running()
    assert win.measure_panel.measure_button.isEnabled()
    assert "yarıda" in win.measure_panel.text("rtt")
    before = len(meter.rtts_ms)
    meter._outstanding[424242] = time.perf_counter()
    worker.ping_reply.emit(PingReply(424242, 0), time.perf_counter())
    assert len(meter.rtts_ms) == before                   # artık bağlı değil


def test_finished_measurement_detaches_from_worker(qtbot, win: MainWindow, start_fake) -> None:
    """C1: biten ölçer okuyucunun ping cevaplarını artık almaz."""
    from panel.protocol import PingReply
    _connect(qtbot, win, start_fake("normal").url)
    win.ping_count = 5
    win.measure_panel.measure_button.click()
    qtbot.waitUntil(lambda: win.measure_panel.measure_button.isEnabled(), timeout=3000)
    meter = win.ping_meter
    meter._outstanding[424242] = time.perf_counter()
    win._worker.ping_reply.emit(PingReply(424242, 0), time.perf_counter())
    assert len(meter.rtts_ms) == 5


def test_save_measurements_records_ping_method(qtbot, win: MainWindow, tmp_path) -> None:
    win.save_measurements(tmp_path / "o.csv")
    conditions, _ = read_csv(tmp_path / "o.csv")
    assert conditions["ping_yontemi"].startswith("dur-bekle")


def test_command_sent_time_taken_before_writing(win: MainWindow) -> None:
    """Komutun gönderim anı yazmadan önce: hızlı onayda gecikme eksi çıkmaz."""
    calls = []

    class Spy:
        def send_command(self, name, *values):
            calls.append(time.perf_counter())
            return 1
    win._worker = Spy()
    win.send_command("LED", 5)
    assert win.tracker.pending()[0].sent_at <= calls[0]
    win._worker = None
