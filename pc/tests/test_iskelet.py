"""Geliştirme ortamının iskelet testi: paketler ve proje paketi bulunuyor mu."""
import importlib
import os

import pytest


@pytest.mark.parametrize("name", ["PySide6", "pyqtgraph", "serial", "numpy", "pytestqt"])
def test_third_party_packages_import(name: str) -> None:
    """Gerekli dış paketler içe aktarılabilmeli."""
    importlib.import_module(name)


def test_panel_package_found() -> None:
    """Proje paketi (pc/panel) ve arayüz alt paketi bulunmalı."""
    importlib.import_module("panel")
    importlib.import_module("panel.ui")


def test_qt_runs_offscreen() -> None:
    """Testler ekran açmadan (offscreen) çalışmalı."""
    assert os.environ.get("QT_QPA_PLATFORM") == "offscreen"
