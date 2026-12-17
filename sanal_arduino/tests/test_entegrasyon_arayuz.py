"""Entegrasyon (G16 sanal yarısı, Faz 7 adım 7-11): bilgisayar programı gerçek Arduino koduna karşı.

Faz 4b senaryo testleri (pc/tests/test_senaryolar.py) ve Faz 6 mod/hız testleri
(pc/tests/test_ui_otomatik.py, pc/tests/test_hiz.py) sahte Arduino ile yazılmıştı; burada aynı
kabuller derlenmiş Arduino kodunu çalıştıran sanal Uno ile sınanır. Sensör değerleri köprünün
kontrol portundan verilir (sahte Arduino'nun senaryoları yerine).

Sanal kartta karşılığı olmayan sahte senaryolar ("bozuk", "onaysiz", "kopma") burada yok: bunlar
bilgisayar programının hatalı karta tepkisini sınar, Arduino kodunun davranışını değil.
"""
from __future__ import annotations

import time
from collections.abc import Iterator

import numpy as np
import pytest
from firmware_yardimci import reset_sensors

from panel.alarms import AlarmState
from panel.ui.main_window import MainWindow

CONNECT_MS = 5000
TEMP_35_VOLT = 0.35            # LM35: 10 mV/°C → 35 °C


@pytest.fixture
def win(qtbot) -> Iterator[MainWindow]:
    window = MainWindow()
    qtbot.addWidget(window)
    yield window
    window.close()
    assert window.worker_stopped()


@pytest.fixture
def board(firmware):
    """Modül boyunca tek sanal kart; her test varsayılan sensör değerleriyle başlar.

    Program porta her bağlandığında kart baştan başlar (gerçek Uno gibi), mod ve kurallar sıfırlanır.
    """
    reset_sensors(firmware)
    yield firmware
    reset_sensors(firmware)


def _connect(qtbot, win: MainWindow, board) -> None:
    win.connect_to(board.serial_url)
    qtbot.waitUntil(lambda: win.status_text() == "Bağlı", timeout=CONNECT_MS)
    qtbot.waitUntil(lambda: win.state.last is not None, timeout=CONNECT_MS)
    qtbot.waitUntil(lambda: not win.tracker.pending(), timeout=CONNECT_MS)   # bağlanınca giden THR'ler


def test_hello_and_rules_acknowledged_on_connect(qtbot, win: MainWindow, board) -> None:
    """Bağlanınca kart "hazırım" der, programın gönderdiği iki THR onaylanır (onaysız sayacı 0)."""
    _connect(qtbot, win, board)
    win.refresh()
    assert win.errors.counter_text("unacked") == "0"
    assert win.state.last.mode == "M"


def test_command_changes_actuator(qtbot, win: MainWindow, board) -> None:
    """KMT-01, KMT-02, GOS-04: komut → kart uygular → onay ve $D ile ekranda; otomatikte ret 6."""
    _connect(qtbot, win, board)
    win.commands.led_slider.setValue(200)
    qtbot.waitUntil(lambda: win.commands.result_text() == "LED 200 uygulandı", timeout=1000)
    qtbot.waitUntil(lambda: win.actuators.led_text() == "200 / 255", timeout=1000)
    assert board.query_pins()["d6_pwm"] == 200
    win.commands.auto_button.click()
    qtbot.waitUntil(lambda: win.actuators.mode_text() == "Otomatik", timeout=1000)
    win.send_command("FAN", 255)
    qtbot.waitUntil(lambda: "Otomatik moddayken elle komut verilemez" in win.commands.result_text(),
                    timeout=1000)


def test_threshold_alarm_within_1_s(qtbot, win: MainWindow, board) -> None:
    """ESK-03: sıcaklık ekran eşiğini aşınca alarm 1 sn içinde görünür."""
    _connect(qtbot, win, board)
    win.thresholds.set_texts("temp", "", "30")
    win.thresholds.apply_button.click()
    board.send_control({"a0_volt": TEMP_35_VOLT})
    qtbot.waitUntil(lambda: win.alarm_state("temp") is AlarmState.HIGH, timeout=3000)
    rows = win.state.samples()
    first_over = rows[np.nanargmax(rows[:, 1] > 30.0), 0]          # eşiği ilk aşan örneğin varış anı
    assert win.alarm_started_at("temp") - first_over < 1.0
    assert win.gauges["temp"].in_alarm()


def test_distance_fault_shown_others_keep_flowing(qtbot, win: MainWindow, board) -> None:
    """HAT-01, ARD-07: yankı gelmezse yalnız mesafe hatalı; sıcaklık ve ışık akar; olay listede.
    Yankı dönünce hata kalkar."""
    _connect(qtbot, win, board)
    board.send_control({"yanki": False})
    qtbot.waitUntil(lambda: win.gauges["dist"].has_error(), timeout=2000)
    seq_before = win.state.last.seq
    qtbot.waitUntil(lambda: win.state.last.seq >= seq_before + 3, timeout=1000)
    win.refresh()
    assert not win.gauges["temp"].has_error() and not win.gauges["light"].has_error()
    assert win.gauges["temp"].value_text() != "—"
    assert any("Mesafe sensörü cevap vermiyor" in e for e in win.event_log.entries())
    board.send_control({"yanki": True})
    qtbot.waitUntil(lambda: (win.refresh(), not win.gauges["dist"].has_error())[1], timeout=2000)


def test_auto_rule_turns_fan_on(qtbot, win: MainWindow, board) -> None:
    """ESK-05, KMT-04: kural sıcaklığın (25 °C) altına çekilip otomatiğe geçilince fanı kart açar."""
    win.auto_rules.set_texts("T", "20", "18")
    win.auto_rules.apply_button.click()
    _connect(qtbot, win, board)
    win.commands.auto_button.click()
    qtbot.waitUntil(lambda: win.state.last.mode == "A" and win.state.last.fan == 255, timeout=3000)
    qtbot.waitUntil(lambda: not win.commands.fan_slider.isEnabled(), timeout=1000)
    assert win.commands.fan_slider.value() == 255
    assert board.query_pins()["d5_pwm"] == 255


def test_rate_change_within_5_percent(qtbot, win: MainWindow, board) -> None:
    """KMT-05, ARD-03: arayüzde seçilen hız ölçülen mesaj hızına ±%5 içinde yansır."""
    _connect(qtbot, win, board)
    win.commands.choose_rate(50)
    qtbot.waitUntil(lambda: win.commands.result_text() == "RATE 50 uygulandı", timeout=1000)
    qtbot.wait(300)
    t0 = time.perf_counter()
    qtbot.wait(2000)
    t1 = time.perf_counter()
    measured = win.data_rate.count_between(t0, t1) / (t1 - t0)
    assert abs(measured - 50) <= 50 * 0.05


def test_heartbeat_keeps_board_out_of_failsafe(qtbot, win: MainWindow, board) -> None:
    """ARD-06 ile ILT-03 birlikte: bağlıyken programın kalp atışı (saniyede bir ping) kartı güvenli
    duruma sokmaz; LED açık kalır."""
    _connect(qtbot, win, board)
    win.commands.led_slider.setValue(100)
    qtbot.waitUntil(lambda: win.commands.result_text() == "LED 100 uygulandı", timeout=1000)
    qtbot.wait(4500)                                   # güvenli durum süresi 3 sn
    win.refresh()
    assert win.errors.failsafe_text() == "kapalı"
    assert win.state.last.led == 100
    assert not any("güvenli" in e.lower() for e in win.event_log.entries())
