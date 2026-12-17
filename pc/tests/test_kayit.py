"""Dosyaya yazılanlar (Qt'siz): Türkçe Excel uyumlu CSV, veri kaydı (G42 / KAY-01), ayar dosyası
(G41 / ESK-07)."""
import json
import math

import pytest

from panel.alarms import Threshold
from panel.csvio import DELIMITER, ENCODING, format_number, parse_number
from panel.measure import read_csv, write_csv
from panel.protocol import DataMsg
from panel.recorder import DATA_COLUMNS, DataRecorder, read_data_csv
from panel.settings import load_settings, save_settings


# --- Türkçe Excel uyumu (Faz 5 ertelenen iş 10) ------------------------------------------------
def test_excel_format_constants() -> None:
    """Türkçe Excel: BOM'lu UTF-8 (ı, ş, ° doğru görünür), ';' ayırıcı, ondalık virgül."""
    assert ENCODING == "utf-8-sig"
    assert DELIMITER == ";"


def test_number_format_round_trip() -> None:
    for value in (0.0, 5.25, 19965.7089378, -3.5, 1e-05, 30):
        text = format_number(value)
        assert "." not in text
        assert parse_number(text) == value
    assert format_number(None) == ""
    assert parse_number("") is None
    assert math.isnan(parse_number(format_number(math.nan)))


def test_measurement_csv_is_excel_friendly(tmp_path) -> None:
    path = tmp_path / "olcum.csv"
    write_csv(path, {"rtt": [(0.0, 5.25)]}, {"kaynak": "sahte"})
    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")                    # BOM
    text = raw.decode("utf-8-sig")
    assert "olcum;zaman_s;deger" in text
    assert "rtt;0,0;5,25" in text


def test_empty_series_survive_round_trip(tmp_path) -> None:
    """Ertelenen iş 10: hiç örneği olmayan dizi geri okununca kaybolmuyordu."""
    path = tmp_path / "olcum.csv"
    series = {"rtt_ms": [], "fps": [(1.0, 30.0)]}
    write_csv(path, series, {"not": "boş dizi"})
    conditions, back = read_csv(path)
    assert back == series
    assert conditions == {"not": "boş dizi"}


# --- Veri kaydı (KAY-01) ------------------------------------------------------------------------
def _msg(seq: int, temp: float | None = 23.5, err: int = 0) -> DataMsg:
    return DataMsg(seq, seq * 50, temp, 61, 87.4, 0, 255, "A", err)


def test_recorder_writes_rows_in_batches(tmp_path) -> None:
    path = tmp_path / "veri.csv"
    rec = DataRecorder(path)
    for seq in range(5):
        rec.add(_msg(seq), t_arrival=100.0 + seq * 0.05)
    assert rec.count == 5
    assert read_data_csv(path) == []                 # toplu yazım: flush'tan önce dosyada yok
    rec.flush()
    rows = read_data_csv(path)
    assert [r["sira"] for r in rows] == [0, 1, 2, 3, 4]
    rec.add(_msg(5, temp=None, err=1), t_arrival=100.25)
    rec.close()
    rows = read_data_csv(path)
    assert len(rows) == 6
    assert rows[0]["zaman_s"] == 0.0 and abs(rows[5]["zaman_s"] - 0.25) < 1e-9
    assert rows[5]["sicaklik_c"] is None and rows[5]["hata"] == 1
    assert rows[0]["sicaklik_c"] == 23.5 and rows[0]["fan"] == 255 and rows[0]["mod"] == "A"
    assert set(rows[0]) == set(DATA_COLUMNS)


def test_recorder_file_is_excel_friendly(tmp_path) -> None:
    path = tmp_path / "veri.csv"
    rec = DataRecorder(path)
    rec.add(_msg(7), t_arrival=1.0)
    rec.close()
    text = path.read_bytes().decode("utf-8")
    assert text.startswith("﻿")
    header, row = text.lstrip("﻿").splitlines()[:2]
    assert header == ";".join(DATA_COLUMNS)
    assert ";23,5;" in row


def test_recorder_close_is_idempotent(tmp_path) -> None:
    rec = DataRecorder(tmp_path / "veri.csv")
    rec.close()
    rec.close()
    rec.add(_msg(1), t_arrival=1.0)                   # kapandıktan sonra gelen satır yok sayılır
    assert rec.count == 0


# --- Ayar dosyası (ESK-07) ----------------------------------------------------------------------
class _FailingWriter:
    def writerows(self, rows) -> None:
        raise OSError("disk dolu")


def test_failed_flush_keeps_pending_rows(tmp_path) -> None:
    """İnceleme bulgusu 5: yazılamayan satırlar silinmez (sonra yeniden denenebilir)."""
    rec = DataRecorder(tmp_path / "veri.csv")
    rec.add(_msg(1), 1.0)
    good_writer, rec._writer = rec._writer, _FailingWriter()
    with pytest.raises(OSError):
        rec.flush()
    rec._writer = good_writer
    rec.close()
    assert [row["sira"] for row in read_data_csv(tmp_path / "veri.csv")] == [1]


def test_close_releases_file_even_if_write_fails(tmp_path) -> None:
    rec = DataRecorder(tmp_path / "veri.csv")
    rec.add(_msg(1), 1.0)
    rec._writer = _FailingWriter()
    with pytest.raises(OSError):
        rec.close()
    assert rec.closed


def test_abort_closes_without_raising(tmp_path) -> None:
    rec = DataRecorder(tmp_path / "veri.csv")
    rec.add(_msg(1), 1.0)
    rec._writer = _FailingWriter()
    rec.abort()
    assert rec.closed


def test_settings_round_trip(tmp_path) -> None:
    path = tmp_path / "ayarlar.json"
    alarms = {"temp": Threshold(18.0, 30.5), "light": Threshold(None, 80.0), "dist": Threshold()}
    rules = {"T": (26.5, 25.0), "L": (15, 35)}
    save_settings(path, alarms, rules)
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["surum"] == 1
    loaded, error = load_settings(path)
    assert error is None
    assert loaded == (alarms, rules)


def test_missing_settings_file_is_not_an_error(tmp_path) -> None:
    assert load_settings(tmp_path / "yok.json") == (None, None)


def test_broken_settings_file_reports_error(tmp_path) -> None:
    path = tmp_path / "ayarlar.json"
    path.write_text("{bozuk", encoding="utf-8")
    loaded, error = load_settings(path)
    assert loaded is None and "okunamadı" in error
    path.write_text(json.dumps({"surum": 1, "alarm_esikleri": "yanlış"}), encoding="utf-8")
    loaded, error = load_settings(path)
    assert loaded is None and "okunamadı" in error


def test_save_settings_replaces_file_atomically(tmp_path) -> None:
    """Yazım yarıda kalırsa eski dosya bozulmasın: geçici dosyaya yazılıp yerine konur."""
    path = tmp_path / "ayarlar.json"
    save_settings(path, {"temp": Threshold()}, {"T": (30.0, 28.0)})
    save_settings(path, {"temp": Threshold(None, 31.0)}, {"T": (30.0, 28.0)})
    assert [p.name for p in tmp_path.iterdir()] == ["ayarlar.json"]
    assert load_settings(path)[0][0]["temp"] == Threshold(None, 31.0)
