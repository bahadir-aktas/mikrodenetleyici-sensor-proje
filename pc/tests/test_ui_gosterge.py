"""Faz 9A M3: pencerede ses seçeneği, alarm buzzer'ı ve RGB durum rengi (G64 / B6).

Gösterge komutları komut panelinin sonuç yazısını kirletmez; yalnız sorun olursa olay listesine düşer.
"""
from panel.alarms import ALARM_HOLD_S
from panel.indicators import GREEN, RED
from panel.protocol import AckMsg, DataMsg, EventMsg, HelloMsg
from panel.reader import CLOSED, CONNECTED
from panel.ui.main_window import MainWindow
from .test_ui_komut import SpyWorker


def _data(seq: int, temp: float = 24.0, mode: str = "M") -> DataMsg:
    return DataMsg(seq, seq * 50, temp, 61, 87.4, 0, 0, mode, 0)


def _connected(win: MainWindow) -> SpyWorker:
    spy = SpyWorker()
    win._worker = spy
    win.on_status(CONNECTED)
    spy.sent.clear()                     # bağlanınca giden kurallar bu testin konusu değil
    return spy


def _indicator_cmds(spy: SpyWorker) -> list[tuple]:
    return [c for c in spy.sent if c[0] in ("RGB", "BUZ")]


def _alarm_on_temp(win: MainWindow, t: float = 10.0) -> None:
    win.thresholds.set_texts("temp", "", "30")
    win.thresholds.apply_button.click()
    win.on_data(_data(1, 35.0), t)
    win.refresh(now=t)
    win.refresh(now=t + ALARM_HOLD_S)


def test_sound_option_starts_off(win: MainWindow) -> None:
    assert not win.commands.sound_enabled()


def test_green_sent_once_when_connected_with_data(win: MainWindow) -> None:
    spy = _connected(win)
    win.on_data(_data(1), 5.0)
    win.refresh(now=5.0)
    win.refresh(now=5.1)
    assert _indicator_cmds(spy) == [("RGB", *GREEN)]
    win._worker = None


def test_nothing_sent_when_not_connected(win: MainWindow) -> None:
    spy = SpyWorker()
    win._worker = spy
    win.on_data(_data(1), 5.0)
    win.refresh(now=5.0)
    assert _indicator_cmds(spy) == []
    win._worker = None


def test_alarm_red_and_buzzer_follows_sound_and_ack(win: MainWindow) -> None:
    spy = _connected(win)
    _alarm_on_temp(win)
    assert ("RGB", *RED) in _indicator_cmds(spy)
    assert ("BUZ", 1) not in spy.sent                    # ses kapalı
    win.commands.sound_checkbox.setChecked(True)
    win.on_data(_data(2, 35.0), 10.6)
    win.refresh(now=10.6)
    assert spy.sent[-1] == ("BUZ", 1)
    win.gauges["temp"].ack_button.click()                # "Alarmı onayla" buzzer'ı da susturur
    win.on_data(_data(3, 35.0), 10.7)
    win.refresh(now=10.7)
    assert spy.sent[-1] == ("BUZ", 0)
    win._worker = None


def test_indicator_commands_do_not_touch_command_result_text(win: MainWindow) -> None:
    spy = _connected(win)
    win.commands.show_result("", None)
    win.on_data(_data(1), 5.0)
    win.refresh(now=5.0)
    assert win.commands.result_text() == ""
    win.on_ack(AckMsg(len(spy.sent), True), 5.01)
    assert win.commands.result_text() == ""
    win._worker = None


def test_old_firmware_without_rgb_logged_once(win: MainWindow) -> None:
    spy = _connected(win)
    win.on_data(_data(1), 5.0)
    win.refresh(now=5.0)
    win.on_ack(AckMsg(len(spy.sent), False, 1), 5.01)
    notes = [e for e in win.event_log.entries() if "RGB" in e]
    assert len(notes) == 1
    win.on_data(_data(2, mode="A"), 5.1)
    win.refresh(now=5.1)
    assert _indicator_cmds(spy) == [("RGB", *GREEN)]     # bir daha gönderilmedi
    win._worker = None


def test_board_restart_and_failsafe_resend_color(win: MainWindow) -> None:
    spy = _connected(win)
    win.on_data(_data(1), 5.0)
    win.refresh(now=5.0)
    win.on_event(EventMsg(20, "FAILSAFE_ON"))            # kart göstergeleri kapattı
    win.refresh(now=5.1)
    win.on_hello(HelloMsg(1, "0.1.0"))                    # kart yeniden başladı
    win.refresh(now=5.2)
    assert _indicator_cmds(spy) == [("RGB", *GREEN)] * 3
    win._worker = None


def test_closed_resets_so_next_connection_sends_again(win: MainWindow) -> None:
    spy = _connected(win)
    win.on_data(_data(1), 5.0)
    win.refresh(now=5.0)
    win.on_status(CLOSED)
    win._worker = spy
    win.on_status(CONNECTED)
    win.on_data(_data(2), 6.0)
    win.refresh(now=6.0)
    assert _indicator_cmds(spy) == [("RGB", *GREEN)] * 2
    win._worker = None


def test_indicator_commands_not_in_latency_or_unacked_counter(win: MainWindow) -> None:
    """Göstergeler arka plan trafiği (ping gibi): komut gecikmesi (OLC-02) ve onaysız sayacı
    (HAT-02) kullanıcının komutlarını ölçer."""
    spy = _connected(win)
    win.on_data(_data(1), 5.0)
    win.refresh(now=5.0)
    win.on_ack(AckMsg(len(spy.sent), True), 5.01)
    assert win.command_latency.items() == []
    win.on_data(_data(2, mode="A"), 5.1)
    win.refresh(now=5.1)                                  # mavi gider, onay gelmez
    win.on_data(_data(3, mode="A"), 6.0)
    win.refresh(now=6.0)
    assert win.tracker.unacked == 0
    win._worker = None
