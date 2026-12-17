"""Arduino kodunu kartsız derler (arduino-cli) ve .hex dosyasının yolunu verir.

Kullanım (depo kökünde):
    .venv\\Scripts\\python tools\\derle.py arduino\\sensor_panel
Çıktı varsayılan olarak build/<kod adı>/ altına yazılır.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

FQBN_UNO = "arduino:avr:uno"
# winget kurulumunun varsayılan yeri; PATH yenilenmemiş oturumlar için yedek
DEFAULT_CLI_PATH = Path(r"C:\Program Files\Arduino CLI\arduino-cli.exe")
REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BUILD_ROOT = REPO_ROOT / "build"


class CompileError(RuntimeError):
    """Derleme başarısız oldu; mesaj derleyicinin hata çıktısını içerir."""


@dataclass(frozen=True)
class CompileResult:
    """Derleme sonucu: .hex yolu, bellek kullanımı (bayt) ve kodun kendi uyarıları (yoksa boş)."""

    hex_path: Path
    flash_bytes: int
    ram_bytes: int
    warnings: str = ""


def sketch_warnings(compiler_err: str) -> str:
    """Derleyici çıktısından uyarı satırlarını ayıklar; Arduino çekirdeğinin (hardware/) kendi uyarıları sayılmaz."""
    lines = []
    for line in compiler_err.splitlines():
        normalized = line.replace("\\", "/")
        if "warning:" in line and "/hardware/" not in normalized:
            lines.append(line.strip())
    return "\n".join(lines)


def find_cli() -> Path:
    """arduino-cli programını bulur (önce PATH, sonra varsayılan kurulum yeri)."""
    found = shutil.which("arduino-cli")
    if found:
        return Path(found)
    if DEFAULT_CLI_PATH.exists():
        return DEFAULT_CLI_PATH
    raise FileNotFoundError("arduino-cli bulunamadı (kurulum: winget install ArduinoSA.CLI)")


def compile_sketch(sketch_dir: Path, output_dir: Path | None = None) -> CompileResult:
    """Kodu Arduino Uno için derler; başarısızsa CompileError fırlatır."""
    sketch_dir = Path(sketch_dir).resolve()
    if output_dir is None:
        output_dir = DEFAULT_BUILD_ROOT / sketch_dir.name
    output_dir = Path(output_dir).resolve()
    command = [
        str(find_cli()), "compile",
        "--fqbn", FQBN_UNO,
        "--output-dir", str(output_dir),
        "--warnings", "all",
        "--format", "json",
        str(sketch_dir),
    ]
    completed = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
    try:
        report = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise CompileError(f"arduino-cli çıktısı okunamadı:\n{completed.stdout}\n{completed.stderr}") from exc
    if completed.returncode != 0 or not report.get("success"):
        raise CompileError(f"Derleme başarısız:\n{report.get('compiler_err', '')}{completed.stderr}")

    sizes = {s["name"]: s["size"] for s in report["builder_result"]["executable_sections_size"]}
    hex_path = output_dir / f"{sketch_dir.name}.ino.hex"
    if not hex_path.exists():
        raise CompileError(f".hex dosyası oluşmadı: {hex_path}")
    return CompileResult(hex_path=hex_path, flash_bytes=sizes["text"], ram_bytes=sizes["data"],
                         warnings=sketch_warnings(report.get("compiler_err", "")))


def main(argv: list[str] | None = None) -> int:
    """Komut satırı: derler, .hex yolunu ve bellek kullanımını yazar."""
    parser = argparse.ArgumentParser(description="Arduino kodunu kartsız derler (Uno).")
    parser.add_argument("sketch", type=Path, help="Kod klasörü (ör. arduino/sensor_panel)")
    parser.add_argument("--output-dir", type=Path, default=None, help="Çıktı klasörü (varsayılan build/<ad>)")
    args = parser.parse_args(argv)
    try:
        result = compile_sketch(args.sketch, args.output_dir)
    except CompileError as exc:
        print(exc, file=sys.stderr)
        return 1
    print(result.hex_path)
    print(f"Flash: {result.flash_bytes} bayt · RAM: {result.ram_bytes} bayt")
    if result.warnings:
        print(f"Uyarılar:\n{result.warnings}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
