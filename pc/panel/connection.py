"""Port listeleme, port açma (Türkçe hata mesajlarıyla) ve kilitli yazma (G13, BAG-01/04/05, MIM-04).

Arayüz nesnesi içe aktarılmaz; okuyucu işçi ve testler doğrudan kullanır.
"""
from __future__ import annotations

import threading
import time

import serial
import serial.tools.list_ports as list_ports_mod

from panel.protocol import LINE_END

BAUD = 115200
READ_TIMEOUT_S = 0.05          # readline en çok bu kadar bekler (kopma ve durdurma fark edilsin)

BUSY_MESSAGE = ("Port başka bir programda açık (ör. Arduino IDE Serial Monitor). "
                "Kapatıp yeniden deneyin.")
EXAMPLE_URLS = "COM3, socket://127.0.0.1:7777"


class PortOpenError(Exception):
    """Port açılamadı; mesaj kullanıcıya gösterilecek Türkçe metindir."""


class PortWriteError(Exception):
    """Porta yazılamadı (kablo çekildi ya da port kapandı)."""


def list_ports() -> list[tuple[str, str]]:
    """Bilgisayardaki seri portlar: (ad, açıklama), ada göre sıralı."""
    return sorted((p.device, p.description) for p in list_ports_mod.comports())


def describe_open_error(exc: BaseException, url: str) -> str:
    """pyserial istisnasını kullanıcının anlayacağı Türkçe mesaja çevirir."""
    text = str(exc)
    if isinstance(exc, ValueError):
        return f"Geçersiz port adı: {url} (örnek: {EXAMPLE_URLS})"
    if "PermissionError" in text or "Access is denied" in text:
        return BUSY_MESSAGE
    if "FileNotFoundError" in text:
        return f"Port bulunamadı: {url}. Kart takılı mı? Port listesini yenileyin."
    if url.startswith("socket://") or url.startswith("rfc2217://"):
        return f"Bağlanılamadı: {url}. Sahte ya da sanal Arduino çalışıyor mu?"
    return f"Port açılamadı: {url} ({text})"


def open_port(url: str, timeout: float = READ_TIMEOUT_S) -> serial.SerialBase:
    """COM3, socket://… ya da rfc2217://… adresini açar; hata olursa PortOpenError."""
    url = url.strip()
    if not url:
        raise PortOpenError("Port seçilmedi.")
    try:
        return serial.serial_for_url(url, baudrate=BAUD, timeout=timeout, write_timeout=1.0)
    except (serial.SerialException, ValueError, OSError) as exc:
        raise PortOpenError(describe_open_error(exc, url)) from exc


class SafeWriter:
    """Porta tam satırları kilitle yazar: komut ve ping hiçbir zaman karışmaz."""

    def __init__(self, port) -> None:
        self._port = port
        self._lock = threading.Lock()
        self.last_write: float | None = None   # son yazmanın başladığı an (kalp atışı, RTT)

    def write_line(self, line: str) -> None:
        """Satır sonunu ekleyip satırı tek parça yazar."""
        if LINE_END in line or "\r" in line:
            raise ValueError("Satırın içinde satır sonu olamaz")
        if not line.isascii():
            raise ValueError("Yalnız İngilizce karakterler gönderilebilir")
        data = (line + LINE_END).encode("ascii")
        with self._lock:
            t_start = time.perf_counter()    # yazmadan önce: cevabın varışı bundan önce olamaz
            try:
                self._port.write(data)
            except (serial.SerialException, OSError) as exc:
                raise PortWriteError(f"Arduino'ya yazılamadı: {exc}") from exc
            self.last_write = t_start
