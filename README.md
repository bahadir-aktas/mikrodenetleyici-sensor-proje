# Gerçek Zamanlı Sensör İzleme ve Kontrol Paneli

Arduino Uno'ya bağlı sıcaklık, ışık ve mesafe sensörlerinin değerlerini USB kablosuyla bilgisayara gönderen ve bilgisayarda canlı grafiklerle gösteren bir proje. Kullanıcı bilgisayardan eşik değerleri girer, eşik aşılınca alarm görür ve Arduino'ya bağlı LED ile fanı programdan yönetir. Programda veri okuma ile ekran çizimi birbirini bekletmez. İletişim gecikmesi ve ekran yenileme hızı ölçülür.

Üç kişilik bir ders projesi. Kodun büyük kısmı yapay zeka araçlarıyla (Claude, ChatGPT) yazılıyor. Ortak kurallar bu depodaki belgelerde.

**Durum:** Planlama bitti, protokol ve ortak kurallar hazır. Kod yazımı başlıyor.

---

## Yeni misin? Buradan başla
👉 **[docs/ilk-adimlar.md](docs/ilk-adimlar.md)**: Projeyi 5 dakikada anlatır, neye ihtiyacın olduğunu söyler, kurulumu adım adım gösterir. Kendi işine gerekmeyen bölümleri atlayabilirsin.

## Aradığın bilgi nerede?
| Arıyorsan | Dosya |
|---|---|
| Projenin özü, kurulum, ilk gün | [docs/ilk-adimlar.md](docs/ilk-adimlar.md) |
| Tek sayfalık görsel özet: sistem şeması, malzemeler, yapılacak işler (sunumda da kullanılabilir) | [docs/proje-ozeti.html](docs/proje-ozeti.html) (GitHub bunu kod olarak gösterir; indirip tarayıcıda açın) |
| Arduino ile bilgisayarın mesaj kuralları | [docs/protokol.md](docs/protokol.md) |
| Teknik kararlar, pin planı, klasör ve dosya adları, kod kuralları, yapay zekaya verilecek metin | [docs/baglam-paketi.md](docs/baglam-paketi.md) |
| Aşamalar, sıra, ekip çalışma kuralları, teslim öncesi kontrol | [is-plani.md](is-plani.md) |
| Malzeme kontrol listesi | [fizibilite/malzeme-listesi.md](fizibilite/malzeme-listesi.md) |
| Görev metni (hocanın verdiği) | [proje-tanimi.md](proje-tanimi.md) |
| Ayrıntılı arka plan: donanım, isterler ve kabul testleri, görev listesi ve saatler | [fizibilite/](fizibilite/) (1, 2, 3 numaralı belgeler) |

## Klasör yapısı
```
arduino/          Arduino kodu
pc/               Bilgisayar programı (Python) ve testleri
sahte_arduino/    Kart yokken onun yerine geçen Python programı
docs/             Protokol, bağlam paketi, ilk adımlar, pin planı, rapor
fizibilite/       Planlama aşamasının ayrıntılı belgeleri
```
Kod klasörleri ilk kod gelince açılacak. Dosya adlarının tam listesi: [docs/baglam-paketi.md](docs/baglam-paketi.md) bölüm 4.

## Programı çalıştırma
Kod yazılınca buraya eklenecek: bağımlılıkların kurulması, sahte Arduino ile ve gerçek kartla çalıştırma.

## Birlikte çalışırken
- **Mesaj kurallarının tek kaynağı protokol belgesi.** Bir şey değişecekse önce belge değişir, ekibe haber verilir, sonra kod.
- Herkes kendi işi için ayrı bir dal (branch) açar, bitince birleştirme isteği (pull request) gönderir. Başka biri bakıp onaylar.
- Kayıt (commit) mesajında görev ve ister kimliği yazılır: `G19 / ARD-07: mesafe sensörüne zaman aşımı eklendi`
- Ayrıntı: [is-plani.md](is-plani.md) bölüm 5.
