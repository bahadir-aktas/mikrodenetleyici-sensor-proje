"""Ortak sözleşme testi, gerçek Arduino ile (G16'nın kart yarısı, Faz 9 adım 9-4).

Kart takılı değilken atlanır. Çalıştırmak için kartın portunu ARDUINO_PORT ortam
değişkeniyle verin (PowerShell): $env:ARDUINO_PORT = "COM5"; ardından
.venv\\Scripts\\python -m pytest pc\\tests\\test_sozlesme_kart.py -v
Kartta arduino/sensor_panel yüklü olmalı; port başka bir programda açık olmamalı.
"""
import os

import pytest

from .sozlesme import run_contract

PORT = os.environ.get("ARDUINO_PORT")

pytestmark = pytest.mark.skipif(not PORT, reason="ARDUINO_PORT verilmedi (gerçek kart takılı değil)")


def test_contract_passes_with_real_board() -> None:
    """Gerçek kart sözleşmenin tamamını sağlar: $H, 100 $D hatasız ve ardışık, 10 ping, 20 ± 1 Hz."""
    result = run_contract(PORT)
    assert result.ok, result.problems
    assert result.data_count == 100 and result.bad_count == 0 and result.lost_count == 0
    assert result.pings_answered == result.pings_sent == 10
    assert 19.0 <= result.rate_hz <= 21.0
