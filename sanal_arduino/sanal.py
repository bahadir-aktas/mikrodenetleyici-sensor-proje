"""Sanal Arduino'yu Python'dan yönetir: derle → köprüyü başlat → bağlan → kapat.

Kullanım:
    with VirtualArduino(Path("arduino/sensor_panel")) as arduino:
        port = serial.serial_for_url(arduino.serial_url, baudrate=115200, timeout=1)
        print(arduino.query_pins())
"""
from __future__ import annotations

import json
import queue
import re
import shutil
import socket
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

SANAL_DIR = Path(__file__).resolve().parent
REPO_ROOT = SANAL_DIR.parent
BRIDGE_SCRIPT = SANAL_DIR / "kopru.mjs"
sys.path.insert(0, str(REPO_ROOT / "tools"))

from derle import compile_sketch  # noqa: E402

READY_TIMEOUT_S = 15.0
CONTROL_TIMEOUT_S = 5.0
STOP_TIMEOUT_S = 5.0
READY_PATTERN = re.compile(r"HAZIR seri=(\d+) kontrol=(\d+)")


class VirtualArduinoError(RuntimeError):
    """Köprü başlatılamadı ya da kontrol isteği başarısız oldu."""


class VirtualArduino:
    """Bir Arduino kodunu derleyip sanal Uno'da çalıştırır."""

    def __init__(self, sketch_dir: Path, build_dir: Path | None = None,
                 serial_port: int = 0, control_port: int = 0) -> None:
        self.sketch_dir = Path(sketch_dir)
        self.build_dir = build_dir
        self._requested_ports = (serial_port, control_port)
        self.serial_port: int | None = None
        self.control_port: int | None = None
        self._process: subprocess.Popen[str] | None = None
        self._stdout_lines: queue.Queue[str] = queue.Queue()
        self._stderr_lines: list[str] = []
        self._control: socket.socket | None = None
        self._control_reader = None

    @property
    def serial_url(self) -> str:
        """pySerial'ın serial_for_url ile açacağı adres.

        localhost değil 127.0.0.1: köprü yalnız IPv4'te dinler, Windows'ta localhost önce IPv6
        dener ve bağlantı gecikir (kararlar.md 2026-12-17 11:56).
        """
        return f"socket://127.0.0.1:{self.serial_port}"

    def start(self) -> None:
        """Kodu derler, köprüyü başlatır ve kontrol portuna bağlanır."""
        hex_path = compile_sketch(self.sketch_dir, self.build_dir).hex_path
        node = shutil.which("node")
        if node is None:
            raise VirtualArduinoError("node bulunamadı (Node.js kurulu olmalı)")
        command = [node, str(BRIDGE_SCRIPT), "--hex", str(hex_path),
                   "--seri", str(self._requested_ports[0]), "--kontrol", str(self._requested_ports[1])]
        self._process = subprocess.Popen(
            command, cwd=SANAL_DIR, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, encoding="utf-8",
        )
        threading.Thread(target=self._drain, args=(self._process.stdout, self._stdout_lines.put), daemon=True).start()
        threading.Thread(target=self._drain, args=(self._process.stderr, self._stderr_lines.append), daemon=True).start()
        self._wait_ready()
        try:
            self._control = socket.create_connection(("127.0.0.1", self.control_port), timeout=CONTROL_TIMEOUT_S)
        except OSError as exc:
            self.close()  # köprü arkada açık kalmasın
            raise VirtualArduinoError(f"Köprünün kontrol portuna bağlanılamadı: {exc}") from exc
        self._control_reader = self._control.makefile("r", encoding="utf-8")

    def _wait_ready(self) -> None:
        try:
            line = self._stdout_lines.get(timeout=READY_TIMEOUT_S)
        except queue.Empty:
            self.close()
            raise VirtualArduinoError(f"Köprü hazır olmadı:\n{''.join(self._stderr_lines)}") from None
        match = READY_PATTERN.search(line)
        if not match:
            self.close()
            raise VirtualArduinoError(f"Beklenmeyen köprü çıktısı: {line!r}\n{''.join(self._stderr_lines)}")
        self.serial_port, self.control_port = int(match.group(1)), int(match.group(2))

    @staticmethod
    def _drain(stream, sink) -> None:
        for line in stream:
            sink(line)

    def send_control(self, message: dict[str, Any]) -> dict[str, Any]:
        """Kontrol portuna bir istek yollar, cevabını döndürür."""
        if self._control is None or self._control_reader is None:
            raise VirtualArduinoError("Köprü başlatılmadı")
        try:
            self._control.sendall((json.dumps(message) + "\n").encode("utf-8"))
            line = self._control_reader.readline()
        except OSError as exc:
            raise VirtualArduinoError(f"Köprüyle bağlantı koptu: {exc}") from exc
        if not line:
            raise VirtualArduinoError("Köprü cevap vermeden kapandı")
        reply = json.loads(line)
        if "hata" in reply:
            raise VirtualArduinoError(reply["hata"])
        return reply

    def query_pins(self) -> dict[str, Any]:
        """Pin durumlarını ve benzetim saatini (millis_sim) sorar."""
        return self.send_control({"sorgu": "pinler"})

    def close(self) -> None:
        """Kontrol bağlantısını ve köprüyü kapatır."""
        if self._control_reader is not None:
            self._control_reader.close()
            self._control_reader = None
        if self._control is not None:
            self._control.close()
            self._control = None
        if self._process is not None:
            if self._process.stdin:
                self._process.stdin.close()
            try:
                self._process.wait(timeout=STOP_TIMEOUT_S)
            except subprocess.TimeoutExpired:
                self._process.kill()
                self._process.wait()
            self._process = None

    def __enter__(self) -> "VirtualArduino":
        self.start()
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()
