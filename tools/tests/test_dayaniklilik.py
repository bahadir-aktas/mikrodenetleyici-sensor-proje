"""Dayanıklılık (G44 yarısı / GOS-05, TST-03): uzun çalışmada bellek, ekran hızı, kopma.

Test kısa sürer (birkaç sn); asıl 30 dk çalıştırma elle: tools/dayaniklilik.py.
"""
import pytest
from dayaniklilik import COLUMNS, memory_slope_mb_per_min, process_memory_mb, run_endurance

from panel import csvio


def test_process_memory_is_positive() -> None:
    assert process_memory_mb() > 10.0          # Python + Qt en az bu kadar


def test_slope_of_flat_and_growing_series() -> None:
    flat = [(t * 60.0, 100.0) for t in range(10)]                    # (sn, MB)
    growing = [(t * 60.0, 100.0 + 2.0 * t) for t in range(10)]       # dakikada 2 MB
    assert memory_slope_mb_per_min(flat) == pytest.approx(0.0)
    assert memory_slope_mb_per_min(growing) == pytest.approx(2.0)
    assert memory_slope_mb_per_min(growing[:1]) is None              # tek örnekle eğim yok


def test_unknown_rate_rejected_before_starting(tmp_path) -> None:
    """İnceleme bulgusu 6: listede olmayan hız, pencere ve sahte Arduino açılmadan reddedilir."""
    with pytest.raises(ValueError, match="10, 20, 50, 100"):
        run_endurance(seconds=1.0, rate_hz=30, out_dir=tmp_path)
    assert not (tmp_path / "dayaniklilik.csv").exists()


def test_short_run_writes_samples_and_summary(qtbot, tmp_path) -> None:
    result = run_endurance(seconds=6.0, sample_s=1.0, rate_hz=20, out_dir=tmp_path)
    rows, summary = result["rows"], result["summary"]
    assert len(rows) >= 5
    assert summary["kopma"] == 0 and summary["bagli_kaldi"] is True
    assert summary["fps_min"] >= 25                                   # MIM-02 hedefi korunuyor
    assert summary["kayip_mesaj"] == 0
    assert summary["kayit_satiri"] >= 0.9 * 20 * 6                    # veri kaydı açıktı
    text = (tmp_path / "dayaniklilik.csv").read_text(encoding=csvio.ENCODING)
    lines = [ln for ln in text.splitlines() if not ln.startswith("#")]
    assert lines[0] == ";".join(COLUMNS)
    assert len(lines) == 1 + len(rows)
    assert "# sonuç:" in text
