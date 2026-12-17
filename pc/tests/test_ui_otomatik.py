"""Otomatik mod ve kural değerleri (G38 / KMT-04, ESK-05).

- Kural değerleri (THR) panelden girilir; bağlanınca ve kart yeniden başlayınca Arduino'ya
  gönderilir. Ekran alarm eşikleri gönderilmez (protokol 5.2, B5).
- Otomatik modda LED ve fan elle değiştirilemez (düğmeler ve kaydırıcılar kapalı).
"""
from panel.protocol import DataMsg, HelloMsg
from panel.reader import CONNECTED, CONNECTING, LOST
from panel.ui.main_window import MainWindow

from .test_ui_komut import SpyWorker

DEFAULT_RULES = [("THR", "T", 30.0, 28.0), ("THR", "L", 20, 30)]


def _spy(win: MainWindow) -> SpyWorker:
    spy = SpyWorker()
    win._worker = spy
    return spy


def _data(mode: str, led: int = 0, fan: int = 0) -> DataMsg:
    return DataMsg(1, 50, 24.0, 60, 85.0, led, fan, mode, 0)


def _manual_controls(win: MainWindow) -> list:
    c = win.commands
    return [c.led_off_button, c.led_on_button, c.led_slider,
            c.fan_off_button, c.fan_on_button, c.fan_slider]


def test_panel_starts_with_protocol_defaults(win: MainWindow) -> None:
    assert win.auto_rules.values() == {"T": (30.0, 28.0), "L": (20, 30)}
    assert win.auto_rules.error_text() == ""


def test_rules_sent_when_connected(win: MainWindow) -> None:
    spy = _spy(win)
    win.on_status(CONNECTING)
    assert spy.sent == []
    win.on_status(CONNECTED)
    assert spy.sent == DEFAULT_RULES
    win.on_status(CONNECTED)                       # aynı durum tekrar gelirse yeniden gönderilmez
    assert spy.sent == DEFAULT_RULES
    win._worker = None


def test_rules_sent_again_after_reconnect_and_board_restart(win: MainWindow) -> None:
    spy = _spy(win)
    win.on_hello(HelloMsg("0.2.0", 1))             # bağlanırken gelen "hazırım": henüz gönderilmez
    win.on_status(CONNECTED)
    win.on_status(LOST)
    win.on_status(CONNECTED)                       # koptu → yeniden bağlandı
    win.on_hello(HelloMsg("0.2.0", 1))             # bağlıyken kart yeniden başladı: kurallar sıfırlandı
    assert spy.sent == DEFAULT_RULES * 3
    win._worker = None


def test_alarm_thresholds_are_not_sent(win: MainWindow) -> None:
    """B5 / ESK-07: ekran alarm eşikleri yalnız bilgisayarda kalır."""
    spy = _spy(win)
    win.on_status(CONNECTED)
    spy.sent.clear()
    win.thresholds.set_texts("temp", "", "35")
    win.thresholds.apply_button.click()
    assert spy.sent == []
    win._worker = None


def test_apply_sends_new_rules_when_connected(win: MainWindow) -> None:
    spy = _spy(win)
    win.on_status(CONNECTED)
    spy.sent.clear()
    win.auto_rules.set_texts("T", "26,5", "25")
    win.auto_rules.apply_button.click()
    assert win.auto_rules.values()["T"] == (26.5, 25.0)
    assert spy.sent == [("THR", "T", 26.5, 25.0), ("THR", "L", 20, 30)]
    win._worker = None


def test_apply_when_not_connected_keeps_values_without_error(win: MainWindow) -> None:
    win.auto_rules.set_texts("L", "10", "40")
    win.auto_rules.apply_button.click()
    assert win.auto_rules.values()["L"] == (10, 40)
    assert win.commands.result_text() == ""        # "bağlı değil" uyarısı çıkmaz; bağlanınca gider


def test_invalid_rule_keeps_old_value_and_is_not_sent(win: MainWindow) -> None:
    spy = _spy(win)
    win.on_status(CONNECTED)
    spy.sent.clear()
    win.auto_rules.set_texts("T", "25", "28")      # açma < kapama: geçersiz
    win.auto_rules.apply_button.click()
    assert win.auto_rules.values()["T"] == (30.0, 28.0)
    assert "açma değeri kapamadan büyük olmalı" in win.auto_rules.error_text()
    assert spy.sent == [("THR", "L", 20, 30)]      # geçerli olan gider
    win._worker = None


def test_auto_mode_disables_manual_controls(win: MainWindow) -> None:
    """KMT-04: otomatikte eşik fanı yönetir; elle LED/fan komutu verilemez."""
    win.on_data(_data("A"), 1.0)
    win.refresh(now=1.0)
    assert not any(w.isEnabled() for w in _manual_controls(win))
    assert win.commands.auto_button.isChecked() and not win.commands.manual_button.isChecked()
    win.on_data(_data("M"), 1.1)
    win.refresh(now=1.1)
    assert all(w.isEnabled() for w in _manual_controls(win))
    assert win.commands.manual_button.isChecked() and not win.commands.auto_button.isChecked()


def test_end_to_end_auto_rule_turns_fan_on(qtbot, win: MainWindow, start_fake) -> None:
    """ESK-05 (sahte Arduino ile): kural sıcaklığın altına çekilip otomatiğe geçilince
    fanı Arduino açar; kaydırıcılar kapalı, gösterge fanı açık gösterir."""
    fake = start_fake()
    win.auto_rules.set_texts("T", "20", "18")      # sahte sıcaklık ≈23–26 °C → kural fanı açar
    win.auto_rules.apply_button.click()
    win.connect_to(fake.url)
    qtbot.waitUntil(lambda: win.state.last is not None, timeout=4000)
    win.commands.auto_button.click()
    qtbot.waitUntil(lambda: win.state.last.mode == "A" and win.state.last.fan == 255, timeout=3000)
    qtbot.waitUntil(lambda: not win.commands.fan_slider.isEnabled(), timeout=1000)
    assert win.commands.fan_slider.value() == 255
