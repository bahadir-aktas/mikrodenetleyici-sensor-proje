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
