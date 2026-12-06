# Proje Tanımı (kullanıcının verdiği metin, değiştirilmeden)
Alındığı tarih: 2026-12-06

18. Gerçek Zamanlı Sensör İzleme ve Kontrol Paneli

Amaç: Arduino'dan alınan verileri bilgisayarda gerçek zamanlı gösteren ve Arduino'ya komut gönderebilen bir kontrol paneli geliştirmek.

Önerilen donanım:
- Arduino Uno
- Sıcaklık, ışık ve mesafe sensörleri
- LED veya fan
- Bilgisayar

Yapılacak çalışmalar:
- Arduino verileri seri port üzerinden bilgisayara göndermelidir.
- Bilgisayar uygulamasında sensör değerleri anlık gösterilmelidir.
- Kullanıcı eşik değerleri belirleyebilmelidir.
- Bilgisayardan gönderilen komutlar Arduino tarafından uygulanmalıdır.
- Alarm ve hata durumları arayüzde gösterilmelidir.

İleri düzey beklenti: Veri alma ve arayüz güncelleme işlemleri birbirini bloke etmeyecek şekilde tasarlanmalı; iletişim gecikmesi ve arayüz güncelleme hızı ölçülmelidir.

# Netleşecek konular (kullanıcıyla birlikte irdelenecek)
Kararlar netleştikçe buradaki madde işaretlenir. Her madde için öneriler ve gerekçeler: fizibilite/1-proje-fizibilitesi.md (Bölüm 1 Özeti); ekipten beklenen sorular aynı belgede 1.4.4.
- [x] Sensör modelleri ve eyleyici: LM35, LDR (2), HC-SR04; LED/RGB LED + fan (L9110 modülü ya da 5 V fan + D4184/FR120N)
- [x] Bilgisayar uygulaması: Python + PySide6 + pyqtgraph + pySerial
- [x] Seri iletişim protokolü: 115200 baud, sağlamalı / sıra numaralı / onaylı metin satırı (v1 taslağı yazıldı: docs/protokol.md, ekip onayı bekliyor; 1-proje-fizibilitesi.md 1.2.2'deki ilk taslak geçersiz)
- [x] Komut seti ve eşik / alarm: alarm bilgisayarda, otomatik fan kuralı Arduino'da (B2)
- [x] Engellemeyen mimari: QThread + pySerial okuyucu, zamanlayıcıyla toplu çizim (B3)
- [x] Ölçüm yöntemi: ping ile RTT, komut gecikmesi, FPS, bloke eden/etmeyen karşılaştırma
- [x] Donanım elde (Robotistan Uno Başlangıç Seti + eski parçalar, 1 kart); kartsız çalışma için sahte Arduino + Wokwi
- [ ] Teslim biçimi ve tarihi: sunum büyük olasılıkla aralığın son haftası; ayrıntılar hoca tarafında belli değil (varsayım: demo + rapor + sunum)
