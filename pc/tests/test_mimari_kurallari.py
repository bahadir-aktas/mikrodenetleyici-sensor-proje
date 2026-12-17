"""Mimari kuralları (MIM-01, MIM-03; baglam-paketi bölüm 6 bilgisayar maddeleri)."""
import ast
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QElapsedTimer, Qt, QTimer

from panel.reader import CONNECTED, SerialWorker, start_worker, stop_worker

from .okuyucu_yardimci import FakeArduino, Recorder

PANEL_DIR = Path(__file__).resolve().parents[1] / "panel"
CORE_FILES = ("reader.py", "connection.py", "state.py", "protocol.py", "alarms.py", "commands.py",
              "measure.py", "blocking_reader.py")
FORBIDDEN = ("PySide6.QtWidgets", "PySide6.QtGui", "pyqtgraph")


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
            names.update(f"{node.module}.{a.name}" for a in node.names)
    return names


def test_core_modules_do_not_touch_ui() -> None:
    """Çekirdek dosyalar arayüz kütüphanesi içe aktarmaz (işçi ekrana dokunamaz)."""
    for name in CORE_FILES:
        imported = _imports(PANEL_DIR / name)
        bad = [m for m in imported if m.startswith(FORBIDDEN)]
        assert not bad, f"{name}: {bad}"


def test_import_check_is_not_vacuous() -> None:
    """Denetim gerçekten içe aktarmaları görüyor."""
    assert "PySide6.QtCore" in _imports(PANEL_DIR / "reader.py")
    assert "serial" in _imports(PANEL_DIR / "connection.py")


def test_worker_runs_in_own_thread_and_slots_run_in_main(qtbot) -> None:
    """İşçi kendi iş parçacığında; sinyaller ana iş parçacığındaki yuvaya kuyrukla gelir."""
    device = FakeArduino(port=0, hello_delay_s=0.1)
    device.start()
    worker = SerialWorker(device.url)
    rec = Recorder()
    rec.connect_to(worker)
    main = QCoreApplication.instance().thread()
    thread = start_worker(worker)
    try:
        assert worker.thread() is thread and thread is not main
        qtbot.waitUntil(lambda: len(rec.data) >= 5, timeout=3000)
        assert worker.run_thread is not None and worker.run_thread is not main
        assert rec.slot_threads == {main}
    finally:
        assert stop_worker(worker, thread)
        device.stop()


def test_slow_reader_does_not_block_event_loop(qtbot) -> None:
    """MIM-01: okuyucu bilerek yavaşlatılınca ana olay döngüsü yine ≤ 50 ms gecikir."""
    device = FakeArduino(port=0, hello_delay_s=0.1, rate_hz=100.0)
    device.start()
    worker = SerialWorker(device.url, slow_reader_ms=30)
    rec = Recorder()
    rec.connect_to(worker)
    thread = start_worker(worker)
    try:
        qtbot.waitUntil(lambda: CONNECTED in rec.statuses, timeout=3000)
        ticks: list[int] = []
        clock = QElapsedTimer()
        clock.start()
        timer = QTimer()
        timer.setTimerType(Qt.TimerType.PreciseTimer)
        timer.timeout.connect(lambda: ticks.append(clock.elapsed()))
        timer.start(10)
        qtbot.wait(1500)
        timer.stop()
        assert len(ticks) > 50
        # Zamanlayıcı 10 ms'de bir çalışmalı; iki tur arası en çok 10 + 50 ms
        worst_delay = max(b - a for a, b in zip(ticks, ticks[1:])) - 10
        assert worst_delay <= 50, f"en büyük gecikme {worst_delay} ms"
        assert len(rec.data) > 0
        assert worker.state == CONNECTED
    finally:
        assert stop_worker(worker, thread)
        device.stop()
