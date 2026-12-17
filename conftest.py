"""Bütün testler için ortak ayarlar (depo kökü)."""
import os

# Qt pencereleri testlerde ekrana açılmasın (ekransız mod).
# Pencereyi gerçekten görmek için QT_QPA_PLATFORM=windows verilerek çalıştırılabilir.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
