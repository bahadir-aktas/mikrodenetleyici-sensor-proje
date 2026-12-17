"""commands.py: bekleyen komut takibi, onay/ret eşlemesi, 500 ms zaman aşımı (KMT-02, KMT-03)."""
import pytest

from panel.commands import ACK_TIMEOUT_S, REASON_TEXTS, CommandTracker
from panel.protocol import REASONS, AckMsg


def test_timeout_is_500_ms() -> None:
    """Protokol bölüm 6: bilgisayarın onay bekleme süresi 500 ms."""
    assert ACK_TIMEOUT_S == 0.5


def test_every_reason_has_turkish_text() -> None:
    assert set(REASON_TEXTS) == set(REASONS)
    assert REASON_TEXTS[6] == "Otomatik moddayken elle komut verilemez"


def test_ok_ack_matches_pending_command() -> None:
    tracker = CommandTracker()
    tracker.sent(7, "LED", (255,), t=10.0)
    assert [p.cmd_id for p in tracker.pending()] == [7]
    result = tracker.on_ack(AckMsg(7, True), t=10.03)
    assert result is not None
    assert result.ok and not result.timed_out
    assert result.name == "LED" and result.values == (255,)
    assert result.latency_s == pytest.approx(0.03)
    assert result.message == "LED 255 uygulandı"
    assert tracker.pending() == []


def test_err_ack_gives_turkish_reason() -> None:
    tracker = CommandTracker()
    tracker.sent(8, "LED", (128,), t=0.0)
    result = tracker.on_ack(AckMsg(8, False, 6), t=0.01)
    assert result is not None and not result.ok
    assert result.reason == 6
    assert result.message == "LED 128 uygulanmadı: Otomatik moddayken elle komut verilemez"


def test_unknown_reason_still_readable() -> None:
    tracker = CommandTracker()
    tracker.sent(1, "FAN", (10,), t=0.0)
    result = tracker.on_ack(AckMsg(1, False, 99), t=0.0)
    assert result is not None and "ret kodu 99" in result.message


def test_timeout_after_500_ms() -> None:
    tracker = CommandTracker()
    tracker.sent(3, "FAN", (180,), t=1.0)
    assert tracker.expire(now=1.49) == []
    expired = tracker.expire(now=1.5)
    assert len(expired) == 1
    result = expired[0]
    assert result.timed_out and not result.ok
    assert result.message == "FAN 180 uygulanamadı: Arduino 500 ms içinde onay vermedi"
    assert tracker.unacked == 1
    assert tracker.pending() == []


def test_late_ack_after_timeout_is_ignored() -> None:
    tracker = CommandTracker()
    tracker.sent(3, "FAN", (180,), t=0.0)
    tracker.expire(now=1.0)
    assert tracker.on_ack(AckMsg(3, True), t=1.1) is None
    assert tracker.unacked == 1


def test_ack_for_unknown_id_is_ignored() -> None:
    """Numarası okunamayan bozuk komutun cevabı ($A,0,ERR,3) eşleşmez."""
    tracker = CommandTracker()
    tracker.sent(5, "LED", (1,), t=0.0)
    assert tracker.on_ack(AckMsg(0, False, 3), t=0.0) is None
    assert [p.cmd_id for p in tracker.pending()] == [5]


def test_several_pending_matched_independently() -> None:
    tracker = CommandTracker()
    tracker.sent(1, "LED", (1,), t=0.0)
    tracker.sent(2, "FAN", (2,), t=0.1)
    tracker.sent(3, "MODE", ("A",), t=0.2)
    assert tracker.on_ack(AckMsg(2, True), t=0.15).name == "FAN"
    expired = tracker.expire(now=0.55)
    assert [r.cmd_id for r in expired] == [1]
    assert [p.cmd_id for p in tracker.pending()] == [3]


def test_reused_id_after_wraparound_replaces_old_entry() -> None:
    """65535'ten sonra numara 1'e döner; eski bekleyen aynı numarayı tutuyorsa yenisi geçer."""
    tracker = CommandTracker()
    tracker.sent(1, "LED", (1,), t=0.0)
    tracker.sent(1, "FAN", (9,), t=0.1)
    assert tracker.on_ack(AckMsg(1, True), t=0.2).name == "FAN"


def test_message_for_thr_and_mode() -> None:
    tracker = CommandTracker()
    tracker.sent(4, "THR", ("T", 30.0, 28.0), t=0.0)
    assert tracker.on_ack(AckMsg(4, True), t=0.0).message == "THR T 30.0 28.0 uygulandı"
    tracker.sent(5, "MODE", ("A",), t=0.0)
    assert tracker.on_ack(AckMsg(5, True), t=0.0).message == "MODE A uygulandı"


def test_clear_drops_pending_without_counting() -> None:
    """Bağlantı kesilince bekleyenler silinir; onaysız sayılmaz (kopma ayrı sayaç)."""
    tracker = CommandTracker()
    tracker.sent(1, "LED", (1,), t=0.0)
    tracker.clear()
    assert tracker.pending() == []
    assert tracker.expire(now=10.0) == []
    assert tracker.unacked == 0


# --- Ek birim testleri (G45): zaman aşımı sınırı ve bekleyen liste ---------------------------
def test_expire_boundary_exactly_500_ms() -> None:
    """499 ms'de beklemede, tam 500 ms'de onaysız sayılır."""
    tracker = CommandTracker()
    tracker.sent(1, "LED", (1,), t=0.0)
    assert tracker.expire(0.499) == []
    assert [r.cmd_id for r in tracker.expire(0.5)] == [1]
    assert tracker.unacked == 1


def test_pending_lists_in_send_order_and_shrinks_on_ack() -> None:
    tracker = CommandTracker()
    tracker.sent(3, "LED", (1,), t=0.0)
    tracker.sent(4, "FAN", (100,), t=0.01)
    assert [p.cmd_id for p in tracker.pending()] == [3, 4]
    tracker.on_ack(AckMsg(3, True), t=0.02)
    assert [p.cmd_id for p in tracker.pending()] == [4]


def test_ack_latency_is_arrival_minus_send() -> None:
    tracker = CommandTracker()
    tracker.sent(9, "FAN", (200,), t=1.000)
    assert tracker.on_ack(AckMsg(9, True), t=1.012).latency_s == pytest.approx(0.012)


def test_rejected_ack_is_not_counted_as_unacked() -> None:
    tracker = CommandTracker()
    tracker.sent(5, "LED", (1,), t=0.0)
    tracker.on_ack(AckMsg(5, False, 2), t=0.01)
    assert tracker.expire(1.0) == [] and tracker.unacked == 0


# --- Otomatik kural değerleri (THR; KMT-04, ESK-05) ------------------------------------------
from panel.commands import RULE_DEFAULTS, parse_rule  # noqa: E402


def test_rule_defaults_match_protocol_startup() -> None:
    """Protokol bölüm 7: Arduino açılınca T 30,0/28,0 °C, L %20/%30."""
    assert RULE_DEFAULTS == {"T": (30.0, 28.0), "L": (20, 30)}


@pytest.mark.parametrize("kind, on, off, expected", [
    ("T", "30", "28", (30.0, 28.0)),
    ("T", "30,5", " 28.25 ", (30.5, 28.2)),      # 1 haneye yuvarlanır (protokol yazımı)
    ("L", "20", "30", (20, 30)),
    ("L", "0", "100", (0, 100)),
])
def test_valid_rules(kind: str, on: str, off: str, expected: tuple) -> None:
    assert parse_rule(kind, on, off) == (expected, [])


@pytest.mark.parametrize("kind, on, off, message", [
    ("T", "28", "30", "açma değeri kapamadan büyük olmalı"),
    ("T", "30", "30.04", "açma değeri kapamadan büyük olmalı"),   # yuvarlanınca eşit
    ("T", "120", "28", "2–110 °C"),
    ("T", "abc", "28", "sayı olmalı"),
    ("T", "", "28", "boş bırakılamaz"),
    ("L", "30", "20", "açma değeri kapamadan küçük olmalı"),
    ("L", "20.5", "30", "tam sayı olmalı"),
    ("L", "20", "101", "0–100 %"),
])
def test_invalid_rules(kind: str, on: str, off: str, message: str) -> None:
    values, errors = parse_rule(kind, on, off)
    assert values is None
    assert any(message in e for e in errors), errors
