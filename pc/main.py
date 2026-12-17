"""Bilgisayar programını başlatır.

Kullanım (depo kökünden):
    .venv\\Scripts\\python pc/main.py
    .venv\\Scripts\\python pc/main.py --port socket://127.0.0.1:7777   (açılınca bağlanır)
"""
from __future__ import annotations

import argparse
import sys

from PySide6.QtWidgets import QApplication

from panel.ui.main_window import MainWindow


def build_arg_parser() -> argparse.ArgumentParser:
    """Komut satırı seçenekleri."""
    parser = argparse.ArgumentParser(description="Sensör izleme ve kontrol paneli")
    parser.add_argument("--port", help="Açılışta bağlanılacak port (COM3, socket://127.0.0.1:7777 …)")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Pencereyi açar; --port verildiyse hemen bağlanır."""
    args = build_arg_parser().parse_args(argv)
    app = QApplication.instance() or QApplication(sys.argv[:1])
    window = MainWindow()
    window.show()
    if args.port:
        window.connection.set_port(args.port)
        window.connect_to(args.port)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
