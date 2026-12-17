"""Arayüz testleri için ortak fikstürler: pencere ve senaryolu sahte Arduino."""
from collections.abc import Callable, Iterator

import pytest

from panel.ui.main_window import MainWindow

from .okuyucu_yardimci import FakeArduino


@pytest.fixture
def win(qtbot) -> Iterator[MainWindow]:
    """Ana pencere; test sonunda kapatılır ve okuyucunun durduğu doğrulanır."""
    window = MainWindow()
    qtbot.addWidget(window)
    yield window
    window.close()
    assert window.worker_stopped()


@pytest.fixture
def start_fake() -> Iterator[Callable[..., FakeArduino]]:
    """Verilen senaryoyla hızlı açılan sahte Arduino başlatır (test sonunda durur)."""
    devices: list[FakeArduino] = []

    def _start(scenario: str = "normal", **kwargs) -> FakeArduino:
        device = FakeArduino(port=0, hello_delay_s=0.1, seed=1, scenario=scenario, **kwargs)
        device.start()
        devices.append(device)
        return device

    yield _start
    for device in devices:
        device.stop()
