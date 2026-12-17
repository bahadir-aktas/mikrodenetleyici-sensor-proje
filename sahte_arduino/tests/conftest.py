"""Sahte Arduino testleri için ortak ayarlar ve yardımcılar."""
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

SAHTE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SAHTE_DIR))

from sahte_arduino import FakeArduino  # noqa: E402


@pytest.fixture
def fake() -> Iterator[FakeArduino]:
    """Boş bir portta hızlı açılan sahte Arduino ("hazırım" 0,1 sn sonra)."""
    device = FakeArduino(port=0, hello_delay_s=0.1, seed=1)
    device.start()
    yield device
    device.stop()
