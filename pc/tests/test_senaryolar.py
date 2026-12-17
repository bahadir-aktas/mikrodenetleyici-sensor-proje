"""Sahte Arduino senaryoları gerçek bağlantıyla: her senaryo arayüzde beklenen tepkiyi üretir (TST-01).

ESK-03, KMT-01..03, HAT-01, HAT-02, GOS-04 uçtan uca (okuyucu iş parçacığı + pencere).
"""
import numpy as np

from panel.alarms import AlarmState
from panel.ui.main_window import MainWindow

CONNECT_MS = 3000


def _connect(qtbot, win: MainWindow, url: str) -> None:
    win.connect_to(url)
    qtbot.waitUntil(lambda: win.status_text() == "Bağlı", timeout=CONNECT_MS)
    qtbot.waitUntil(lambda: win.state.last is not None, timeout=CONNECT_MS)


def test_normal_command_changes_actuator(qtbot, win: MainWindow, start_fake) -> None:
    """KMT-01, KMT-02, GOS-04: komut → Arduino uygular → onay ve $D ile ekranda görünür."""
    _connect(qtbot, win, start_fake("normal").url)
    win.commands.led_slider.setValue(200)
    qtbot.waitUntil(lambda: win.commands.result_text() == "LED 200 uygulandı", timeout=1000)
    qtbot.waitUntil(lambda: win.actuators.led_text() == "200 / 255", timeout=1000)
    win.commands.auto_button.click()
    qtbot.waitUntil(lambda: win.actuators.mode_text() == "Otomatik", timeout=1000)
    # Otomatikte elle düğmeler kapalıdır (KMT-04); Arduino'nun reddi doğrudan komutla denenir
    win.send_command("FAN", 255)
    qtbot.waitUntil(lambda: "Otomatik moddayken elle komut verilemez" in win.commands.result_text(),
                    timeout=1000)


def test_threshold_scenario_alarm_within_1_s(qtbot, win: MainWindow, start_fake) -> None:
    """ESK-03: sıcaklık eşiği aşınca alarm 1 sn içinde görünür."""
    _connect(qtbot, win, start_fake("esik", ramp_s=2.0).url)
    win.thresholds.set_texts("temp", "", "30")
    win.thresholds.apply_button.click()
    qtbot.waitUntil(lambda: win.alarm_state("temp") is AlarmState.HIGH, timeout=4000)
    rows = win.state.samples()
    temps = rows[:, 1]
    first_over = rows[np.nanargmax(temps > 30.0), 0]          # eşiği ilk aşan örneğin varış anı
    assert win.alarm_started_at("temp") - first_over < 1.0
    assert win.gauges["temp"].in_alarm()


def test_sensor_fault_scenario(qtbot, win: MainWindow, start_fake) -> None:
    """HAT-01: yalnız mesafe hata; sıcaklık ve ışık akmaya devam eder; olay listede."""
    _connect(qtbot, win, start_fake("sensor_hatasi", fault_after_s=0.3, fault_len_s=1.5).url)
    qtbot.waitUntil(lambda: win.gauges["dist"].has_error(), timeout=3000)
    seq_before = win.state.last.seq
    qtbot.waitUntil(lambda: win.state.last.seq >= seq_before + 3, timeout=1000)
    win.refresh()
    assert win.gauges["dist"].has_error()
    assert not win.gauges["temp"].has_error() and not win.gauges["light"].has_error()
    assert win.gauges["temp"].value_text() != "—"
    assert any("Mesafe sensörü cevap vermiyor" in e for e in win.event_log.entries())


def test_corrupt_scenario_counts_bad_messages(qtbot, win: MainWindow, start_fake) -> None:
    """HAT-02: her 20 satırdan biri bozuk → bozuk sayacı artar, ekranda aynı sayı."""
    _connect(qtbot, win, start_fake("bozuk", corrupt_every=20).url)
    qtbot.waitUntil(lambda: win.state.counters.get("bad", 0) >= 3, timeout=5000)
    counters = win.state.counters
    expected = counters["received"] // 19                    # 19 sağlam satıra 1 bozuk
    assert abs(counters["bad"] - expected) <= 1
    win.refresh()
    assert win.errors.counter_text("bad") == str(counters["bad"])


def test_no_ack_scenario_warns(qtbot, win: MainWindow, start_fake) -> None:
    """KMT-03: onay gelmezse 500 ms sonra uyarı, onaysız komut sayacı 1 artar.

    Bağlanınca giden iki otomatik kural komutu (THR) da bu senaryoda onaysız kalır.
    """
    _connect(qtbot, win, start_fake("onaysiz").url)
    qtbot.waitUntil(lambda: win.errors.counter_text("unacked") == "2", timeout=1500)
    win.commands.fan_on_button.click()
    qtbot.waitUntil(lambda: win.commands.result_text().startswith("FAN 255 uygulanamadı"), timeout=1500)
    assert win.errors.counter_text("unacked") == "3"


def test_disconnect_scenario_reconnects(qtbot, win: MainWindow, start_fake) -> None:
    """Kopma: durum "Koptu", kopma sayacı artar, program yeniden bağlanır."""
    _connect(qtbot, win, start_fake("kopma", cut_after_s=0.5).url)
    qtbot.waitUntil(lambda: win.status_text().startswith("Koptu"), timeout=4000)
    qtbot.waitUntil(lambda: win.status_text() == "Bağlı", timeout=5000)
    qtbot.waitUntil(lambda: win.state.counters.get("disconnects", 0) >= 1, timeout=2000)
    win.refresh()
    assert int(win.errors.counter_text("disconnects")) >= 1
    assert any("Bağlantı koptu" in e for e in win.event_log.entries())
