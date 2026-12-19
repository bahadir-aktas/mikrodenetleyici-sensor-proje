"""Faz 9A M4: LED → LDR fiziksel gecikme ölçümü (G63 / OLC-06).

Bir deneme: LED kapalıyken ışık oturur (taban = son örneklerin ortancası), LED 255 gönderilir,
ışık tabandan RISE_PCT puan yükselen ilk veri mesajının geliş anı ile gönderim anı arasındaki süre
kaydedilir, LED kapatılır. Onay beklenmez; ölçülen süre komut → LED → LDR → ADC → veri mesajı →
bilgisayar turunun tamamıdır.
"""
import pytest

from panel.led_ldr import OFF_SETTLE_S, RISE_PCT, TRIAL_TIMEOUT_S, LedLdrMeter


def _settle(meter: LedLdrMeter, t0: float, light: int = 30) -> float:
    """OFF_SETTLE_S boyunca 10 ms'de bir taban ışık verir; LED 255 isteğinin geldiği anı döndürür."""
    t = t0
    for _ in range(int(OFF_SETTLE_S / 0.01) + 50):
        t += 0.01
        assert meter.on_data(light, t) == []
        if meter.tick(t) == [("LED", 255)]:
            return t
    raise AssertionError("LED 255 istenmedi")


def test_start_turns_led_off_and_waits_for_settle() -> None:
    m = LedLdrMeter(trials=1)
    assert m.start(0.0) == [("LED", 0)]
    assert m.tick(OFF_SETTLE_S / 2) == []


def test_one_trial_measures_send_to_first_rise() -> None:
    m = LedLdrMeter(trials=1)
    m.start(0.0)
    t_on = _settle(m, 0.0)
    m.led_on_sent(t_on)
    assert m.on_data(30 + RISE_PCT - 1, t_on + 0.012) == []      # henüz eşiğin altında
    assert m.on_data(30 + RISE_PCT, t_on + 0.035) == [("LED", 0)]
    assert m.samples == [pytest.approx(35.0)]
    assert m.done and m.ok


def test_no_fire_without_enough_baseline_samples() -> None:
    m = LedLdrMeter(trials=1)
    m.start(0.0)
    assert m.tick(OFF_SETTLE_S + 1.0) == []                      # hiç veri yok: taban bilinmiyor


def test_missing_light_value_ignored() -> None:
    m = LedLdrMeter(trials=1)
    m.start(0.0)
    t_on = _settle(m, 0.0)
    m.led_on_sent(t_on)
    assert m.on_data(None, t_on + 0.01) == []
    assert not m.done


def test_full_run_and_summary_text() -> None:
    m = LedLdrMeter(trials=3)
    t = 0.0
    m.start(t)
    for _ in range(3):
        t = _settle(m, t)
        m.led_on_sent(t)
        t += 0.03
        assert m.on_data(80, t) == [("LED", 0)]
    assert m.done and m.ok and len(m.samples) == 3
    assert "ortanca" in m.result_text() and "n=3" in m.result_text()


def test_timeout_counts_failure_and_three_failures_abort() -> None:
    """Işık hiç değişmiyorsa (LDR LED'e bakmıyor) 3 denemeden sonra vazgeçer, nedenini söyler."""
    m = LedLdrMeter(trials=20)
    t = 0.0
    m.start(t)
    for attempt in range(3):
        t = _settle(m, t)
        m.led_on_sent(t)
        t += TRIAL_TIMEOUT_S + 0.01
        assert m.tick(t) == [("LED", 0)]
    assert m.done and not m.ok
    assert "LDR" in m.result_text() and "LED" in m.result_text()


def test_cancel_stops_and_turns_led_off() -> None:
    m = LedLdrMeter(trials=5)
    m.start(0.0)
    assert m.cancel("Bağlantı kesildi") == [("LED", 0)]
    assert m.done and not m.ok and "Bağlantı kesildi" in m.result_text()
    assert m.tick(5.0) == []
