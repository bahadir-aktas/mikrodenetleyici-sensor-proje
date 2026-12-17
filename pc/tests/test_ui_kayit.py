"""Pencerede ayar dosyası (G41 / ESK-07, GOS-03), olay listesi (G42 / HAT-03), veri kaydı
(G42 / KAY-01) ve bağlantı yokken kaydırıcı (Faz 5 ertelenen iş 12)."""
import json
import time

from panel.alarms import Threshold
from panel.protocol import DataMsg
from panel.reader import CLOSED, CONNECTED
from panel.recorder import read_data_csv
from panel.ui.main_window import MainWindow

CONNECT_MS = 3000


def _window(qtbot, **kwargs) -> MainWindow:
    win = MainWindow(**kwargs)
    qtbot.addWidget(win)
    return win


def _data(seq: int = 1) -> DataMsg:
    return DataMsg(seq, seq * 50, 23.5, 61, 87.4, 0, 0, "M", 0)


# --- Ayar dosyası (ESK-07) ----------------------------------------------------------------------
def test_default_window_uses_no_settings_file(win: MainWindow) -> None:
    """Testler ve araçlar gerçek ayar dosyasına dokunmaz; program (main.py) yolu verir."""
    assert win.settings_path is None


def test_program_window_uses_settings_file(qtbot) -> None:
    """Program penceresi pc/ayarlar.json'u kullanır (yalnız okunur; bu test bir şey yazmaz)."""
    import main
    from panel.settings import SETTINGS_FILE
    assert SETTINGS_FILE.name == "ayarlar.json" and SETTINGS_FILE.parent.name == "pc"
    win = main.create_window()
    qtbot.addWidget(win)
    assert win.settings_path == SETTINGS_FILE
    win.close()


def test_thresholds_and_rules_survive_restart(qtbot, tmp_path) -> None:
    """ESK-07 kabulü: kapat-aç → eşikler korunur; GOS-03: çizgiler de geri gelir."""
    path = tmp_path / "ayarlar.json"
    first = _window(qtbot, settings_path=path)
    first.thresholds.set_texts("temp", "18", "30,5")
    first.thresholds.apply_button.click()
    first.auto_rules.set_texts("T", "26", "24")
    first.auto_rules.apply_button.click()
    first.close()
    assert path.exists()
    second = _window(qtbot, settings_path=path)
    assert second.thresholds.values()["temp"] == Threshold(18.0, 30.5)
    assert second.plots.threshold_levels("temp") == (18.0, 30.5)
    assert second.auto_rules.values()["T"] == (26.0, 24.0)
    assert second.auto_rules.values()["L"] == (20, 30)
    second.close()


def test_threshold_line_moves_immediately(qtbot, tmp_path) -> None:
    """GOS-03 kabulü: eşik değişince çizgi hemen yer değiştirir (ekran turu beklenmeden)."""
    win = _window(qtbot, settings_path=tmp_path / "a.json")
    win.thresholds.set_texts("dist", "", "50")
    win.thresholds.apply_button.click()
    assert win.plots.threshold_levels("dist") == (None, 50.0)
    win.thresholds.set_texts("dist", "10", "60")
    win.thresholds.apply_button.click()
    assert win.plots.threshold_levels("dist") == (10.0, 60.0)
    win.close()


def test_broken_settings_file_keeps_defaults_and_logs(qtbot, tmp_path) -> None:
    path = tmp_path / "ayarlar.json"
    path.write_text("{bozuk", encoding="utf-8")
    win = _window(qtbot, settings_path=path)
    assert win.thresholds.values()["temp"] == Threshold()
    assert win.auto_rules.values()["T"] == (30.0, 28.0)
    assert any("Ayar dosyası okunamadı" in e for e in win.event_log.entries())
    assert path.read_text(encoding="utf-8") == "{bozuk"        # kullanıcı değiştirmeden üzerine yazılmaz
    win.close()


def test_invalid_values_in_file_are_rejected_by_panel(qtbot, tmp_path) -> None:
    """Elle bozulmuş değer (alt ≥ üst, kural ters) uygulanmaz; panelde hata görünür."""
    path = tmp_path / "ayarlar.json"
    path.write_text(json.dumps({
        "surum": 1,
        "alarm_esikleri": {"temp": {"alt": 50, "ust": 30}, "light": {"alt": 10, "ust": None}},
        "otomatik_kural": {"T": [20.0, 25.0], "L": [10, 40]},
    }), encoding="utf-8")
    win = _window(qtbot, settings_path=path)
    assert win.thresholds.values()["temp"] == Threshold()
    assert win.thresholds.values()["light"] == Threshold(10.0, None)
    assert "alt eşiği üst eşikten küçük olmalı" in win.thresholds.error_text()
    assert win.auto_rules.values() == {"T": (30.0, 28.0), "L": (10, 40)}
    assert "açma değeri kapamadan büyük olmalı" in win.auto_rules.error_text()
    win.close()


# --- Olay listesi (HAT-03) ----------------------------------------------------------------------
def test_event_log_lives_in_tab_next_to_measurements(win: MainWindow) -> None:
    """Sağ sütunda yer açmak için olay listesi ve ölçümler sekmeli."""
    tabs = win.side_tabs
    assert [tabs.tabText(i) for i in range(tabs.count())] == ["Olaylar", "Ölçümler"]
    assert tabs.currentIndex() == 0


def test_connection_error_is_logged(win: MainWindow) -> None:
    win.on_error("COM9 açılamadı: port bulunamadı")
    assert win.event_log.entries()[-1].endswith("Bağlantı hatası: COM9 açılamadı: port bulunamadı")


def test_data_gap_logged_once_while_connected(win: MainWindow) -> None:
    win._status = CONNECTED
    win.on_data(_data(1), 5.0)
    win.refresh(now=5.5)
    for t in (7.1, 7.5, 8.0):                      # 2 sn veri yok: bir kez yazılır
        win.refresh(now=t)
    win.on_data(_data(2), 8.2)
    win.refresh(now=8.2)
    entries = win.event_log.entries()
    assert sum("Veri gelmiyor" in e for e in entries) == 1
    assert sum("Veri yeniden geliyor" in e for e in entries) == 1
    win._status = CLOSED


def test_data_gap_not_logged_when_disconnected(win: MainWindow) -> None:
    win.on_data(_data(1), 5.0)
    win.refresh(now=9.0)
    assert not any("Veri gelmiyor" in e for e in win.event_log.entries())


def test_bad_and_lost_messages_logged_in_batches(win: MainWindow) -> None:
    """Bozuk/kayıp mesajlar 5 sn'lik toplu satırlarla (her mesaja bir satır listeyi doldururdu)."""
    win.on_counters({"received": 50, "bad": 2, "lost": 0, "disconnects": 0})
    win.refresh(now=1.0)
    win.on_counters({"received": 60, "bad": 3, "lost": 1, "disconnects": 0})
    win.refresh(now=2.0)                            # 5 sn dolmadı: yeni satır yok
    entries = [e for e in win.event_log.entries() if "mesaj" in e]
    assert len(entries) == 1 and "Bozuk mesaj: +2 (toplam 2)" in entries[0]
    win.refresh(now=6.1)
    entries = [e for e in win.event_log.entries() if "mesaj" in e]
    assert len(entries) == 3
    assert "Bozuk mesaj: +1 (toplam 3)" in entries[1] and "Kayıp mesaj: +1 (toplam 1)" in entries[2]


# --- Veri kaydı (KAY-01) ------------------------------------------------------------------------
def test_recording_keeps_every_sequence_number_and_fps(qtbot, win: MainWindow, start_fake,
                                                       tmp_path) -> None:
    """KAY-01 kabulü: 100 Hz'de kayıt sırasında FPS hedefte (≥ 25), CSV'de bütün sıra numaraları."""
    win.connect_to(start_fake("normal", rate_hz=100).url)
    qtbot.waitUntil(lambda: win.state.last is not None, timeout=CONNECT_MS)
    path = tmp_path / "veri.csv"
    assert win.start_recording(path)
    assert win.record_button.text().startswith("Kaydı durdur")
    qtbot.wait(3000)
    fps = win.frames.fps(time.perf_counter())
    win.stop_recording()
    assert win.record_button.text() == "Veriyi kaydet"
    rows = read_data_csv(path)
    seqs = [r["sira"] for r in rows]
    assert len(seqs) >= 250
    assert seqs == list(range(seqs[0], seqs[0] + len(seqs)))      # boşluk yok, sıra bozulmamış
    assert fps >= 25
    entries = win.event_log.entries()
    assert any("Veri kaydı başladı" in e for e in entries)
    assert any(f"Veri kaydı bitti: {len(rows)} satır" in e for e in entries)


def test_recording_flushes_while_running_and_on_close(qtbot, tmp_path) -> None:
    win = _window(qtbot)
    path = tmp_path / "veri.csv"
    win.start_recording(path)
    win.on_data(_data(1), 1.0)
    win.refresh(now=1.0)
    win.on_data(_data(2), 2.5)
    win.refresh(now=2.5)                           # ≥ 1 sn geçti: toplu yazım
    assert [r["sira"] for r in read_data_csv(path)] == [1, 2]
    win.on_data(_data(3), 2.6)
    win.close()                                    # kapanırken kalan satırlar yazılır
    assert [r["sira"] for r in read_data_csv(path)] == [1, 2, 3]


def test_recording_to_unwritable_path_reports_error(win: MainWindow, tmp_path) -> None:
    assert not win.start_recording(tmp_path / "yok" / "veri.csv")
    assert win.recorder is None
    assert any("Veri kaydı başlatılamadı" in e for e in win.event_log.entries())


def test_write_error_during_recording_closes_file(win: MainWindow, tmp_path) -> None:
    """İnceleme bulgusu 5: diske yazılamayınca kayıt durur ve dosya kapanır (açık kalmaz)."""
    class FailingWriter:
        def writerows(self, rows) -> None:
            raise OSError("disk dolu")

    assert win.start_recording(tmp_path / "veri.csv")
    recorder = win.recorder
    win.on_data(_data(1), 10.0)
    recorder._writer = FailingWriter()
    win.refresh(now=10.0)
    assert win.recorder is None and recorder.closed
    assert any("kayıt durdu" in e for e in win.event_log.entries())


# --- Bağlantı yokken kaydırıcı (ertelenen iş 12) ------------------------------------------------
def test_slider_returns_at_once_when_command_cannot_be_sent(win: MainWindow) -> None:
    """Bağlı değilken kaydırıcı oynatılınca hemen gerçek (son bilinen) değere döner;
    0,5 sn sonra bayat değere zıplamaz."""
    win.on_data(DataMsg(1, 50, 23.5, 61, 87.4, 40, 0, "M", 0), 1.0)
    win.refresh(now=1.0)
    assert win.commands.led_slider.value() == 40
    win.commands.led_slider.setValue(200)
    assert win.commands.result_text() == "Bağlı değil: komut gönderilemedi"
    assert win.commands.led_slider.value() == 40
    win.refresh(now=time.perf_counter() + 1.0)
    assert win.commands.led_slider.value() == 40
