"""Kart üstündeki göstergeler: RGB durum rengi ve alarm buzzer'ı (Faz 9A M3; G64 / B6).

Protokol 5.2: `RGB,r,g,b` ve `BUZ,0|1` isteğe bağlıdır; Arduino açılışta ve güvenli durumda
ikisini de kapatır. Bu sınıf yalnız "ne gönderilmeli" kararını verir (Qt'siz, test edilebilir);
gönderme ana penceredir.

- Renk: alarm varsa kırmızı; yoksa otomatik modda mavi, manuelde yeşil.
- Buzzer: ses açık ve onaylanmamış en az bir alarm varsa öter.
- Komut yalnız istenen durum son gönderilenden farklıysa gider.
- Kart komutu bilmiyorsa (ret 1, eski program) o gösterge bir daha gönderilmez; bir kez bildirilir.
- Onay gelmezse bir kez yeniden gönderilir; yine gelmezse bir sonraki değişikliğe kadar beklenir
  (onay vermeyen kartta her turda göndermesin). Göstergeler arka plan trafiğidir: ana pencere
  bunları komut gecikmesi ölçümüne ve onaysız komut sayacına katmaz.
"""
from __future__ import annotations

OFF = (0, 0, 0)
RED = (255, 0, 0)
GREEN = (0, 255, 0)
BLUE = (0, 0, 255)
INDICATOR_COMMANDS = ("RGB", "BUZ")
REASON_UNKNOWN_COMMAND = 1
UNSUPPORTED_NOTE = {
    "RGB": "Arduino RGB komutunu bilmiyor (eski program ya da RGB yok): durum rengi gönderilmiyor",
    "BUZ": "Arduino BUZ komutunu bilmiyor (eski program ya da buzzer yok): sesli alarm gönderilmiyor",
}
_MODE_AUTO = "A"


class Indicators:
    def __init__(self) -> None:
        self._sent: dict[str, tuple] = {}
        self._unsupported: set[str] = set()
        self._retried: set[str] = set()
        self.reset()

    def reset(self) -> None:
        """Kart göstergeleri kapattı (açılış, güvenli durum, bağlantı kapandı)."""
        self._sent = {"RGB": OFF, "BUZ": (0,)}
        self._retried = set()

    def forget_unsupported(self) -> None:
        """Yeni bağlantı: belki başka program yüklendi, yeniden denenir."""
        self._unsupported.clear()

    def changes(self, alarms: set[str], acked: set[str], mode: str, sound: bool) -> list[tuple]:
        """Gönderilecek komutlar [(ad, değerler...)]; gönderilmiş sayılır."""
        color = RED if alarms else (BLUE if mode == _MODE_AUTO else GREEN)
        buzz = 1 if sound and (alarms - acked) else 0
        wanted = {"RGB": color, "BUZ": (buzz,)}
        out = []
        for name in INDICATOR_COMMANDS:
            if name in self._unsupported or self._sent.get(name) == wanted[name]:
                continue
            self._sent[name] = wanted[name]
            out.append((name, *wanted[name]))
        return out

    def on_result(self, name: str, ok: bool, reason: int | None) -> str | None:
        """Komut sonucu. Başarısızsa yeniden denenir; ret 1 ise kapatılır ve bir kez not döner."""
        if ok:
            self._retried.discard(name)
            return None
        if reason == REASON_UNKNOWN_COMMAND:
            if name in self._unsupported:
                return None
            self._unsupported.add(name)
            return UNSUPPORTED_NOTE[name]
        if name in self._retried:                  # ikinci kez gelmedi: değişikliğe kadar bekle
            return None
        self._retried.add(name)
        self._sent.pop(name, None)                 # durumu bilinmiyor: bir sonraki turda yeniden
        return None
