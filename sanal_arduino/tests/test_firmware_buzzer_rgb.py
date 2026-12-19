"""Faz 9A M2: buzzer (BUZ) ve RGB durum LED'i gerçek Arduino kodunda (sanal Uno; G64 / B6, protokol 5.2).

Pinler docs/baglam-paketi.md bölüm 3: RGB kırmızı D9, yeşil D10, mavi D11 (ortak katot: değer pinde
aynen), buzzer D12 (aktif buzzer, digitalWrite). İkisi de bilgisayarın göstergesidir: her modda
kabul edilir, güvenli durumda (her modda) ve açılışta kapalıdır.
Ret kodları ve kabul davranışı sahte Arduino ile ortak testlerde: sahte_arduino/tests/test_sahte_v2.py.
"""
from __future__ import annotations

import pytest

from firmware_yardimci import read_messages, reset_sensors, timed_events
from sanal import VirtualArduino
from test_firmware_mod_hiz import FAILSAFE_S, start

FAILSAFE_EVENT = 20


@pytest.fixture
def arduino(firmware: VirtualArduino) -> VirtualArduino:
    reset_sensors(firmware)
    return firmware


def rgb_pins(arduino: VirtualArduino) -> tuple[int, int, int]:
    pins = arduino.query_pins()
    return pins["d9_pwm"], pins["d10_pwm"], pins["d11_pwm"]


def test_outputs_off_at_boot(arduino: VirtualArduino) -> None:
    port, _ = start(arduino)
    with port:
        assert rgb_pins(arduino) == (0, 0, 0)
        assert arduino.query_pins()["d12"] == 0


def test_rgb_sets_three_pwm_pins(arduino: VirtualArduino) -> None:
    port, s = start(arduino)
    with port:
        s.ok("RGB,10,20,30")
        assert rgb_pins(arduino) == (10, 20, 30)
        s.ok("RGB,255,0,0")
        assert rgb_pins(arduino) == (255, 0, 0)


def test_buzzer_on_off(arduino: VirtualArduino) -> None:
    port, s = start(arduino)
    with port:
        s.ok("BUZ,1")
        assert arduino.query_pins()["d12"] == 1
        s.ok("BUZ,0")
        assert arduino.query_pins()["d12"] == 0


def test_rgb_and_buzzer_allowed_in_auto_mode(arduino: VirtualArduino) -> None:
    port, s = start(arduino)
    with port:
        s.ok("MODE,A")
        s.ok("RGB,0,0,255")
        s.ok("BUZ,1")
        assert rgb_pins(arduino) == (0, 0, 255)
        assert arduino.query_pins()["d12"] == 1


@pytest.mark.parametrize("mode", ["M", "A"])
def test_failsafe_turns_rgb_and_buzzer_off(arduino: VirtualArduino, mode: str) -> None:
    """Bilgisayar sustu: gösterge eskidi, her modda kapanır."""
    port, s = start(arduino)
    with port:
        s.ok(f"MODE,{mode}")
        s.ok("RGB,0,255,0")
        s.ok("BUZ,1")
        events = timed_events(port, FAILSAFE_S + 0.6, include_failsafe=True)
        read_messages(port, 0.1)
        assert [code for _, code in events] == [FAILSAFE_EVENT]
        assert rgb_pins(arduino) == (0, 0, 0)
        assert arduino.query_pins()["d12"] == 0
