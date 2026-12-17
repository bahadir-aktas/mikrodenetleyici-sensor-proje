"""Ortak sözleşme testi, sahte Arduino ile (G16'nın sahte yarısı)."""
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from .sozlesme import run_contract

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "sahte_arduino"))
from sahte_arduino import FakeArduino  # noqa: E402


@pytest.fixture
def fake_url() -> Iterator[str]:
    """Varsayılan ayarlı (1,5 sn açılış, 20 Hz) sahte Arduino adresi."""
    device = FakeArduino(port=0)
    device.start()
    yield device.url
    device.stop()


def test_contract_passes_with_fake(fake_url: str) -> None:
    """Sahte Arduino sözleşmenin tamamını sağlar."""
    result = run_contract(fake_url)
    assert result.ok, result.problems
    assert result.data_count == 100 and result.pings_answered == 10
    assert 19.0 <= result.rate_hz <= 21.0


def test_contract_with_few_messages() -> None:
    """10'dan az veriyle de çalışır: ping sayısı veri sayısını geçmez."""
    device = FakeArduino(port=0, hello_delay_s=0.1)
    device.start()
    try:
        result = run_contract(device.url, n=5)
    finally:
        device.stop()
    assert result.ok, result.problems
    assert result.pings_sent == 5 and result.pings_answered == 5


def test_contract_detects_wrong_rate() -> None:
    """Sözleşme yanlış hızı yakalar (testin boş geçmediğinin kanıtı)."""
    device = FakeArduino(port=0, hello_delay_s=0.1, rate_hz=15.0)
    device.start()
    try:
        result = run_contract(device.url, n=30)
    finally:
        device.stop()
    assert not result.ok
    assert any("hız" in p for p in result.problems)


def test_contract_detects_missing_hello() -> None:
    """3 sn içinde $H gelmezse sözleşme başarısız."""
    device = FakeArduino(port=0, hello_delay_s=4.0)
    device.start()
    try:
        result = run_contract(device.url, n=10)
    finally:
        device.stop()
    assert not result.ok
    assert any("$H" in p for p in result.problems)
