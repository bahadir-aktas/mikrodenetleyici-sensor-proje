"""Faz 9A M4: sanal karttaki LED → LDR ışık modeli (köprü `led_isik`) gerçek Arduino koduyla.

Model: LDR (A1) LED'e (D6) bakıyor; A1 gerilimi LED parlaklığına göre karanlık → aydınlık
arasında tau_ms zaman sabitiyle değişir. Işık yüzdesi = gerilim / 5 V (sensors.cpp).
"""
from __future__ import annotations

import pytest

from firmware_yardimci import data_of, read_messages, reset_sensors
from sanal import VirtualArduino, VirtualArduinoError
from test_firmware_mod_hiz import start

MODEL = {"karanlik_volt": 1.5, "aydinlik_volt": 4.0, "tau_ms": 20}     # %30 → %80


@pytest.fixture
def arduino(firmware: VirtualArduino):
    reset_sensors(firmware)
    yield firmware
    reset_sensors(firmware)


def test_light_follows_led_with_lag(arduino: VirtualArduino) -> None:
    arduino.send_control({"led_isik": MODEL})
    port, s = start(arduino)
    with port:
        dark = s.settle(0.3).light
        s.ok("LED,255")
        bright = s.settle(0.3).light
        s.ok("LED,0")
        back = s.settle(0.3).light
    assert 28 <= dark <= 32, dark
    assert 78 <= bright <= 82, bright
    assert 28 <= back <= 32, back


def test_rise_is_gradual_not_instant(arduino: VirtualArduino) -> None:
    """tau 200 ms ile ilk 50 ms'de ışık yolun ancak bir kısmını almış olmalı (model gerçekten gecikmeli)."""
    arduino.send_control({"led_isik": {**MODEL, "tau_ms": 200}, })
    port, s = start(arduino)
    with port:
        s.settle(0.3)
        s.ok("LED,255")
        early = data_of(read_messages(port, 0.05))
    assert early, "veri gelmedi"
    assert max(d.light for d in early) < 60, [d.light for d in early]


def test_model_off_restores_fixed_voltage(arduino: VirtualArduino) -> None:
    arduino.send_control({"led_isik": MODEL})
    arduino.send_control({"led_isik": None, "a1_volt": 2.5})
    port, s = start(arduino)
    with port:
        s.ok("LED,255")
        assert 48 <= s.settle(0.3).light <= 52


@pytest.mark.parametrize("bad", [
    {"led_isik": {"karanlik_volt": 1.0, "aydinlik_volt": 6.0, "tau_ms": 20}},
    {"led_isik": {"karanlik_volt": 1.0, "aydinlik_volt": 4.0, "tau_ms": 0}},
    {"led_isik": "acik"},
])
def test_invalid_model_rejected(arduino: VirtualArduino, bad: dict) -> None:
    with pytest.raises(VirtualArduinoError):
        arduino.send_control(bad)
