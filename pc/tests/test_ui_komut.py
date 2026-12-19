"""Komut paneli: gönderim, onay/ret/zaman aşımı gösterimi (KMT-01, KMT-02, KMT-03, KMT-04)."""
import time

from panel.protocol import AckMsg, DataMsg
from panel.reader import CLOSED
from panel.ui.main_window import MainWindow
from panel.ui.panels import SLIDER_HOLD_S


class SpyWorker:
    """Gerçek okuyucu yerine: gönderilen komutları kaydeder, numara verir."""

    def __init__(self) -> None:
        self.sent: list[tuple] = []

    def send_command(self, name: str, *values) -> int:
        self.sent.append((name, *values))
        return len(self.sent)


def _with_spy(win: MainWindow) -> SpyWorker:
    spy = SpyWorker()
    win._worker = spy                 # bağlı pencere gibi davranır (yalnız komut yolu)
    return spy


def test_not_connected_message(win: MainWindow) -> None:
    win.commands.led_on_button.click()
    assert win.commands.result_text() == "Bağlı değil: komut gönderilemedi"
    assert win.tracker.pending() == []


def test_buttons_and_sliders_send_commands(win: MainWindow) -> None:
    spy = _with_spy(win)
    win.commands.led_on_button.click()
    win.commands.led_off_button.click()
    win.commands.fan_slider.setValue(180)
    win.commands.fan_on_button.click()
    win.commands.auto_button.click()
    win.commands.manual_button.click()
    assert spy.sent == [("LED", 255), ("LED", 0), ("FAN", 180), ("FAN", 255),
                        ("MODE", "A"), ("MODE", "M")]
    assert [p.cmd_id for p in win.tracker.pending()] == [1, 2, 3, 4, 5, 6]
    win._worker = None


class FakeClock:
    """Kaydırıcı seyreltmesi için elle ilerletilen saat."""

    def __init__(self) -> None:
        self.t = 100.0

    def __call__(self) -> float:
        return self.t


def _drag_clock(win: MainWindow) -> FakeClock:
    clock = FakeClock()
    win.commands._clock = clock
    return clock


def test_slider_drag_sends_live_and_final_on_release(qtbot, win: MainWindow) -> None:
    """Faz 9A M5: sürüklerken komut gider (ilk değer hemen); bırakınca son değer kesin gider."""
    spy = _with_spy(win)
    clock = _drag_clock(win)
    slider = win.commands.led_slider
    slider.setSliderDown(True)
    slider.setValue(10)
    assert spy.sent == [("LED", 10)]          # ilk değer beklemeden
    clock.t += 0.03
    slider.setValue(50)                        # 100 ms dolmadı: bekletilir
    assert spy.sent == [("LED", 10)]
    slider.setSliderDown(False)                # bırakınca son değer
    assert spy.sent == [("LED", 10), ("LED", 50)]
    win._worker = None


def test_slider_drag_rate_limited(qtbot, win: MainWindow) -> None:
    """1 sn boyunca her 10 ms'de bir değişen sürükleme en çok ~10 komut üretir."""
    spy = _with_spy(win)
    clock = _drag_clock(win)
    slider = win.commands.fan_slider
    slider.setSliderDown(True)
    for value in range(1, 101):
        clock.t += 0.01
        slider.setValue(value)
    assert 9 <= len(spy.sent) <= 11
    slider.setSliderDown(False)
    assert spy.sent[-1] == ("FAN", 100)
    win._worker = None


def test_slider_drag_trailing_value_sent_after_pause(qtbot, win: MainWindow) -> None:
    """Hızlı iki değişiklikten sonra el durursa bekletilen son değer 100 ms içinde gider."""
    spy = _with_spy(win)
    slider = win.commands.led_slider
    slider.setSliderDown(True)
    slider.setValue(30)
    slider.setValue(80)                         # gerçek saatte hemen ardından: bekletilir
    assert spy.sent == [("LED", 30)]
    qtbot.waitUntil(lambda: spy.sent == [("LED", 30), ("LED", 80)], timeout=1000)
    slider.setSliderDown(False)
    assert spy.sent[-1] == ("LED", 80)
    win._worker = None


def test_slider_not_reverted_while_dragged_without_connection(win: MainWindow) -> None:
    """Bağlantı yokken sürükleme: kaydırıcı elin altından kaçmaz; bırakınca gerçek değere döner."""
    slider = win.commands.led_slider
    slider.setSliderDown(True)
    slider.setValue(140)
    assert slider.value() == 140
    slider.setSliderDown(False)
    assert slider.value() == 0
    assert win.commands.result_text() == "Bağlı değil: komut gönderilemedi"


def test_ok_ack_shown(win: MainWindow) -> None:
    _with_spy(win)
    win.commands.led_slider.setValue(200)
    win.on_ack(AckMsg(1, True))
    assert win.commands.result_text() == "LED 200 uygulandı"
    assert win.commands.result_ok() is True
    win._worker = None


def test_auto_mode_refusal_shown(win: MainWindow) -> None:
    """Ret 6 → "Otomatik moddayken elle komut verilemez"."""
    _with_spy(win)
    win.commands.fan_on_button.click()
    win.on_ack(AckMsg(1, False, 6))
    assert win.commands.result_text() == "FAN 255 uygulanmadı: Otomatik moddayken elle komut verilemez"
    assert win.commands.result_ok() is False
    assert any("Otomatik moddayken" in e for e in win.event_log.entries())
    win._worker = None


def test_timeout_warning_and_counter(win: MainWindow) -> None:
    """KMT-03: 500 ms'de onay yoksa uyarı; onaysız komut sayacı artar (HAT-02)."""
    _with_spy(win)
    win.commands.led_on_button.click()
    sent_at = win.tracker.pending()[0].sent_at
    win.refresh(now=sent_at + 0.3)
    assert win.tracker.unacked == 0
    win.refresh(now=sent_at + 0.6)
    assert win.commands.result_text() == "LED 255 uygulanamadı: Arduino 500 ms içinde onay vermedi"
    assert win.tracker.unacked == 1
    assert win.errors.counter_text("unacked") == "1"
    win._worker = None


def test_pending_cleared_on_disconnect(win: MainWindow) -> None:
    _with_spy(win)
    win.commands.led_on_button.click()
    win._worker = None
    win._show_status(CLOSED)
    assert win.tracker.pending() == []


# --- Kaydırıcı gerçek durumu izler (kullanıcı kararı 2026-12-17 14:37) ------------------------


def _actual(led: int, fan: int, seq: int = 1) -> DataMsg:
    return DataMsg(seq, seq * 50, 23.5, 61, 40.0, led, fan, "A", 0)


def test_slider_follows_actual_state(win: MainWindow) -> None:
    spy = _with_spy(win)
    win.on_data(_actual(led=0, fan=120), 10.0)
    win.refresh(now=10.01)
    assert win.commands.led_slider.value() == 0
    assert win.commands.fan_slider.value() == 120
    assert win.commands._fan_value.text() == "120"
    assert spy.sent == []                       # eşitleme komut göndermez


def test_slider_not_overwritten_while_command_pending(win: MainWindow) -> None:
    _with_spy(win)
    win.commands.led_on_button.click()          # LED 255 gönderildi, onay bekleniyor
    win.on_data(_actual(led=0, fan=0), 10.0)    # kart henüz uygulamadı
    win.refresh(now=time_after_hold())
    assert win.commands.led_slider.value() == 255
    assert win.commands.fan_slider.value() == 0  # bekleyen komutu olmayan eşitlenir


def test_slider_held_shortly_after_ack(win: MainWindow) -> None:
    """Onay geldi ama yeni veri henüz eski değeri taşıyor: kaydırıcı geri zıplamaz."""
    _with_spy(win)
    win.commands.led_on_button.click()
    win.on_ack(AckMsg(1, True, None))
    win.on_data(_actual(led=0, fan=0), 10.0)
    win.refresh(now=time.perf_counter())
    assert win.commands.led_slider.value() == 255
    win.refresh(now=time.perf_counter() + SLIDER_HOLD_S + 0.01)
    assert win.commands.led_slider.value() == 0   # süre doldu: gerçek durum kazanır


def test_slider_not_moved_while_dragged(win: MainWindow) -> None:
    _with_spy(win)
    win.commands.fan_slider.setSliderDown(True)
    win.commands.fan_slider.setValue(90)
    win.on_data(_actual(led=0, fan=200), 10.0)
    win.refresh(now=time_after_hold())
    assert win.commands.fan_slider.value() == 90
    win.commands.fan_slider.setSliderDown(False)


def time_after_hold() -> float:
    return time.perf_counter() + SLIDER_HOLD_S + 0.01
