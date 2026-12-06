# Fizibilite Çalışması Planı
Kullanıcı isteği (2026-12-06): 3 kişilik ekip, projeye dair ön bilgi yok. Üç bölüm sırayla yapılır, her bölüm fazlara bölünür. Bir faz = bir oturumda bitebilecek iş. Her faz bitince kullanıcıya sunulur, onayla sıradakine geçilir.

Çıktılar (fizibilite/):
- 1-proje-fizibilitesi.md
- 2-isterler-fizibilitesi.md
- 3-is-bolumu-fizibilitesi.md

## Bölüm 1: Proje fizibilitesi
- [x] Faz 1.1 Sistem tanımı, temel kavramlar, donanım ve Arduino tarafının teknik fizibilitesi
  Bitti kontrolü: sistem şeması, kavram sözlüğü, Uno sınırları, her sensör/eyleyici için en az 2 seçenek + öneri, Arduino tarafı tasarım ilkeleri, faz sonucu.
- [x] Faz 1.2 İletişim, bilgisayar yazılımı, bloke etmeyen mimari ve ölçüm yönteminin teknik fizibilitesi
  Bitti kontrolü: seri iletişim kapasite hesabı, protokol seçenekleri, PC dil/arayüz seçenekleri karşılaştırması (kütüphane bilgileri Context7 ile doğrulanmış), eşzamanlılık modeli, gecikme ve FPS ölçüm yöntemi, donanımsız geliştirme (benzetim) seçenekleri, yapay zeka destekli geliştirme etkisi.
- [x] Faz 1.3 Ayrıntılı malzeme listesi (set eşleştirmesini ekip malzeme-listesi.md ile elle yapıyor, 1.4.5; fiyatlar Robotistan, 2026-12-06), zaman, beceri ve araç/ortam fizibilitesi
  Bitti kontrolü: ayrıntılı malzeme kontrol listesi (adet, özellik, ne işe yaradığı, zorunlu/isteğe bağlı); kullanıcı seti gönderince eldekilerle eşleştirme ve eksik listesi (eksikler için tarihli fiyat araştırması); süre tahmini; yapay zeka destekli ekip için öğrenme ihtiyacı; kurulacak yazılımlar ve araçlar.
  Not (2026-12-06): Malzemeler elde var; fiyat araştırması yalnız eksikler için. Ekip yapay zeka ağırlıklı çalışacak (bir kişi Claude, ikisi ChatGPT).
- [x] Faz 1.4 Risk analizi, alternatifler, sonuç ve öneri
  Bitti kontrolü: olasılık × etki risk tablosu + önlemler, 2-3 bütün çözüm alternatifi, gerekçeli öneri, yapılabilir/yapılamaz sonucu, ekipten cevap bekleyen sorular.

## Bölüm 2: İsterlerin (gereksinimlerin) fizibilitesi
- [x] Faz 2.1 İsterlerin çıkarılması (60 ister, 12 grup): görev metnindeki açık isterler + örtük isterler; fonksiyonel / fonksiyonel olmayan; kimlik numaralı liste, görev metnine izlenebilirlik
- [x] Faz 2.2 Her isterin fizibilitesi (60/60 yapılabilir; B1–B6 için öneri; kritik zincir): nasıl karşılanır, zorluk, risk, bağımlılık, kabul ölçütü (nasıl test edilir)
- [x] Faz 2.3 Önceliklendirme (M 41, S 15, C 4; 5 kapsam dilimi) (MoSCoW), en az teslim kapsamı ve ileri düzey kapsam, doğrulama planı

## Bölüm 3: İş bölümünün fizibilitesi (3 kişi, adil)
Not (2026-12-06): Kullanıcı önceliği "önce işin ayrıntılı bölünmesi": 3.1 iş kırılımı ayrıntılı olmalı (ekip kendisi de bölüştürebilsin). Beceri dağılımı önemsiz. Ekip hedefi ≈1 hafta; takvim buna göre.
- [x] Faz 3.1 (50 görev: G01–G48, G50, G51, G49 kullanılmadı + 5 artı; ≈125 kişi-saat; kritik yol ≈29 sa; 3 doğal akış) İş kırılım yapısı, iş yükü tahmini (puan), bağımlılıklar ve kritik yol
- [x] Faz 3.2 (M4 karma önerildi; kişi başı ≈41–43 sa) Bölüştürme modelleri ve adalet ölçütleri (yük, öğrenme, görünürlük, risk paylaşımı) karşılaştırması
- [x] Faz 3.3 Genel iş planı (kapsam değişti: kullanıcı gün bazlı takvim ve kişi ataması istemedi, iş bölümünü ekip yapacak) → is-plani.md

**Fizibilite çalışması tamamlandı (2026-12-06).**
