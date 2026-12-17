"""Arduino tarafı testleri için TCP istemcisi (sahte Arduino; Faz 7'de sanal Arduino).

Bağlantı yalnız host/port ile kurulur; böylece aynı davranış testleri gerçek Arduino
koduna (avr8js sanal Arduino, socket://127.0.0.1:7778) da uygulanabilir.
"""
from __future__ import annotations

import socket

from panel.protocol import AckMsg, DataMsg, EventMsg, HelloMsg, Message, build_command, parse_line

READ_TIMEOUT_S = 3.0
SEARCH_LINES = 200      # aranan mesaj en çok bu kadar satır içinde gelmeli


class Client:
    """Satır okur, satır yazar; aradığı mesaja kadar gelenleri `seen`'de biriktirir."""

    def __init__(self, port: int, host: str = "127.0.0.1", timeout_s: float = READ_TIMEOUT_S) -> None:
        self.sock = socket.create_connection((host, port), timeout=timeout_s)
        self.reader = self.sock.makefile("r", encoding="ascii", newline="\n")
        self.seen: list[Message] = []
        self._cmd_id = 0

    def read_line(self) -> str:
        """Bir satır okur; bağlantı kapandıysa test başarısız."""
        line = self.reader.readline()
        assert line, "bağlantı kapandı"
        return line

    def read_msg(self) -> Message:
        """Bir satır okuyup çözer."""
        return parse_line(self.read_line())

    def send(self, line: str) -> None:
        """Satırı satır sonuyla gönderir."""
        self.sock.sendall((line + "\n").encode("ascii"))

    def close(self) -> None:
        self.reader.close()
        self.sock.close()

    # --- Arama yardımcıları ----------------------------------------------------------
    def wait_for(self, kind: type, max_lines: int = SEARCH_LINES, where=lambda m: True) -> Message:
        """`kind` türünde (ve koşulu sağlayan) ilk mesaja kadar okur."""
        for _ in range(max_lines):
            msg = self.read_msg()
            self.seen.append(msg)
            if isinstance(msg, kind) and where(msg):
                return msg
        raise AssertionError(f"{max_lines} satırda {kind.__name__} gelmedi")

    def wait_hello(self) -> HelloMsg:
        """İlk mesaj "hazırım" olmalı."""
        msg = self.read_msg()
        assert isinstance(msg, HelloMsg), msg
        return msg

    def next_data(self) -> DataMsg:
        return self.wait_for(DataMsg)

    def wait_event(self, code: int, max_lines: int = SEARCH_LINES) -> EventMsg:
        return self.wait_for(EventMsg, max_lines, lambda m: m.code == code)

    def command(self, name: str, *values) -> AckMsg:
        """Sıradaki numarayla komut gönderir, o numaranın onayını döndürür."""
        self._cmd_id += 1
        cmd_id = self._cmd_id
        self.send(build_command(cmd_id, name, *values))
        return self.wait_for(AckMsg, where=lambda m: m.cmd_id == cmd_id)

    def raw_command_ack(self, line: str) -> AckMsg:
        """Elle yazılmış (bozuk olabilecek) komut satırını gönderir, ilk onayı döndürür."""
        self.send(line)
        return self.wait_for(AckMsg)
