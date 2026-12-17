"""Arduino kodunda yasak kalıplar (baglam-paketi bölüm 6, faz-7 adım 7-10).

Kod metni taranır; yorumlar ve metin sabitleri ("...") çıkarılarak yalnız kodun kendisine bakılır.
Önce denetleyicinin kendisi bilinen kötü örneklerle sınanır, sonra gerçek kod taranır.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

SKETCH_DIR = Path(__file__).resolve().parents[2] / "arduino" / "sensor_panel"
SOURCE_SUFFIXES = {".ino", ".h", ".cpp"}

# (desen, açıklama). delay her yerde yasak: zamanlama millis() ile (kod bunu setup'ta da gerektirmiyor).
FORBIDDEN = [
    (re.compile(r"\bdelay\s*\("), "delay( kullanılmış (beklerken Arduino başka iş yapamaz; millis() kullan)"),
    (re.compile(r"\bString\b"), "String kullanılmış (2 KB bellek parçalanır; char dizisi kullan)"),
    (re.compile(r"\btone\s*\("), "tone( kullanılmış (Timer2'yi alır, D11 PWM'i bozar)"),
    (re.compile(r"\.(readString|readStringUntil|readBytesUntil|parseInt|parseFloat|find)\s*\("),
     "bekleyen seri okuma kullanılmış (satır parça parça okunmalı)"),
]
PULSE_IN = re.compile(r"\bpulseIn(?:Long)?\s*\(([^;]*)\)\s*;")


def strip_comments_and_strings(source: str) -> str:
    """Yorumları ve metin/karakter sabitlerini boşlukla değiştirir (satır sayısı korunur)."""
    pattern = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'', re.DOTALL)
    return pattern.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), source)


def count_top_level_args(arg_text: str) -> int:
    """'a, f(b, c), d' → 3 (iç parantezdeki virgüller sayılmaz)."""
    depth, count = 0, 1
    for ch in arg_text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == "," and depth == 0:
            count += 1
    return count


def find_violations(source: str) -> list[str]:
    """Kaynak metindeki yasak kalıpları 'satır: açıklama' biçiminde döndürür."""
    code = strip_comments_and_strings(source)
    problems = []
    for pattern, message in FORBIDDEN:
        for match in pattern.finditer(code):
            line = code.count("\n", 0, match.start()) + 1
            problems.append(f"{line}: {message}")
    for match in PULSE_IN.finditer(code):
        if count_top_level_args(match.group(1)) < 3:
            line = code.count("\n", 0, match.start()) + 1
            problems.append(f"{line}: pulseIn zaman aşımsız (3. değer 25000 µs olmalı)")
    return problems


@pytest.mark.parametrize("bad", [
    "void loop() { delay(10); }",
    "String s = \"x\";",
    "void f() { tone(12, 440); }",
    "void f() { Serial.readStringUntil('\\n'); }",
    "long d = pulseIn(8, HIGH);",
    "long d = pulseInLong(8, HIGH);",
])
def test_checker_catches_bad_code(bad: str) -> None:
    """Denetleyici bilinen kötü örnekleri yakalar (yoksa gerçek kod taraması anlamsız olur)."""
    assert find_violations(bad)


@pytest.mark.parametrize("good", [
    "long d = pulseIn(ECHO_PIN, HIGH, ECHO_TIMEOUT_US);",
    "long d = pulseIn(pinFor(1, 2), HIGH, 25000UL);",
    "delayMicroseconds(10);",
    "// delay( yorumda serbest\nint x = 1;",
    "Serial.print(F(\"String delay( metinde\"));",
])
def test_checker_allows_good_code(good: str) -> None:
    """Yorum, metin sabiti, delayMicroseconds ve zaman aşımlı pulseIn yasak sayılmaz."""
    assert find_violations(good) == []


def sketch_files() -> list[Path]:
    """Arduino kod klasöründeki kaynak dosyalar."""
    return sorted(p for p in SKETCH_DIR.iterdir() if p.suffix in SOURCE_SUFFIXES)


def test_sketch_has_modules() -> None:
    """Kod faz-7 bölüm 5'teki modüllere bölünmüş."""
    names = {p.name for p in sketch_files()}
    expected = {"sensor_panel.ino", "config.h", "protocol.h", "protocol.cpp", "commands.h", "commands.cpp",
                "sensors.h", "sensors.cpp", "actuators.h", "actuators.cpp"}
    assert expected <= names, expected - names


def test_sketch_has_no_forbidden_patterns() -> None:
    """Gerçek Arduino kodunda yasak kalıp yok."""
    problems = []
    for path in sketch_files():
        problems += [f"{path.name}:{p}" for p in find_violations(path.read_text(encoding="utf-8"))]
    assert problems == []
