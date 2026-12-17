"""tools/derle.py testleri: Arduino kodu kartsız derlenir, .hex ve bellek bilgisi döner."""
from pathlib import Path

import pytest

from derle import CompileError, compile_sketch

REPO = Path(__file__).resolve().parents[2]


def test_compiles_main_sketch(tmp_path: Path) -> None:
    """Ana Arduino kodu derlenmeli; .hex dosyası ve bellek kullanımı dönmeli."""
    result = compile_sketch(REPO / "arduino" / "sensor_panel", tmp_path)
    assert result.hex_path.exists()
    assert result.hex_path.suffix == ".hex"
    assert result.flash_bytes > 0
    assert result.ram_bytes > 0


def test_warnings_reported(tmp_path: Path) -> None:
    """Derleme tüm uyarılar açık yapılır; kodun kendi uyarısı sonuçta görünür (7-10)."""
    sketch = tmp_path / "uyarili"
    sketch.mkdir()
    (sketch / "uyarili.ino").write_text("void setup() { int unused_value = 3; }\nvoid loop() {}\n")
    result = compile_sketch(sketch, tmp_path / "out")
    assert "unused_value" in result.warnings


def test_clean_sketch_has_no_warnings(tmp_path: Path) -> None:
    """Uyarısız kodda uyarı metni boş (çekirdeğin kendi uyarıları sayılmaz)."""
    sketch = tmp_path / "temiz"
    sketch.mkdir()
    (sketch / "temiz.ino").write_text("void setup() {}\nvoid loop() {}\n")
    result = compile_sketch(sketch, tmp_path / "out")
    assert result.warnings == ""


def test_broken_sketch_raises(tmp_path: Path) -> None:
    """Derlenemeyen kod hata fırlatmalı, derleyici mesajı hatada görünmeli."""
    sketch = tmp_path / "bozuk"
    sketch.mkdir()
    (sketch / "bozuk.ino").write_text("void setup() { undefined_call(); }\nvoid loop() {}\n")
    with pytest.raises(CompileError, match="undefined_call"):
        compile_sketch(sketch, tmp_path / "out")
