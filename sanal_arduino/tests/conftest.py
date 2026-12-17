"""Sanal Arduino testleri: sanal_arduino klasörünü içe aktarma yoluna ekler, ortak yardımcılar."""
import sys
from pathlib import Path

import pytest

SANAL_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SANAL_DIR))

from sanal import VirtualArduino  # noqa: E402

EXAMPLES = SANAL_DIR / "ornekler"


@pytest.fixture
def run_example(tmp_path: Path):
    """Örnek programı derleyip sanal Arduino'da başlatır; test bitince kapatır."""
    started: list[VirtualArduino] = []

    def _run(name: str) -> VirtualArduino:
        arduino = VirtualArduino(EXAMPLES / name, build_dir=tmp_path / name)
        arduino.start()
        started.append(arduino)
        return arduino

    yield _run
    for arduino in started:
        arduino.close()
