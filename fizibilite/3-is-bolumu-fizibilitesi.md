# Bölüm 3: İş Bölümünün Fizibilitesi (3 kişi, adil)
Proje: Gerçek Zamanlı Sensör İzleme ve Kontrol Paneli · İsterler: fizibilite/2-isterler-fizibilitesi.md · Teknik zemin: fizibilite/1-proje-fizibilitesi.md
Fazlar: 3.1 İş kırılımı, iş yükü, bağımlılıklar (bu bölüm) · 3.2 Bölüştürme modelleri ve adalet ölçütleri · 3.3 Genel iş planı (gün bazlı takvim ve kişi ataması yapılmadı; ekip isteği)
Ekip isteği: önce işin ayrıntılı bölünmesi; ekip bu listeyle kendisi de paylaştırabilmeli. Hedef ≈1 hafta. Kullanıcıda 1 kart var.

---

# Faz 3.1: İş Kırılımı, İş Yükü ve Bağımlılıklar
Durum: tamamlandı (2026-12-06).

## 3.1.1 Tabloyu okuma
- **Görev kimliği** `G01`… Her görev tek kişiye verilebilecek büyüklükte (≈1–4 saat). GitHub'da kayıt mesajına görev ve ister kimliği birlikte yazılır: `G19 / ARD-07: mesafe sensörü hata kodu`.
- **Saat:** yapay zeka destekli, başlangıç seviyesindeki biri için **beklenen** süre (tahmin). Gerçek süre ±%30 sapabilir.
- **Bağımlı:** başlamadan önce bitmiş olması gereken görevler. Boşsa hemen başlanabilir.
- **Kart:** ● = gerçek Arduino gerekir · ◐ = Wokwi benzetimiyle de olur · boş = kartsız (sahte Arduino ya da yalnız bilgisayar).
- **Alan:** DON = donanım · ARD = Arduino yazılımı · PCÇ = bilgisayar çekirdeği (bağlantı, okuma, ölçüm) · PCA = bilgisayar arayüzü · TST = test ve sahte Arduino · DOK = belge, rapor, sunum · ORT = herkes.
- Her görevin "bitti" testi, ilgili ister kimliklerinin kabul ölçütüdür (Bölüm 2, 2.2) ve "bitti" tanımına uyar (2.3.3).

## 3.1.2 Görev listesi

### Dilim 0: Hazırlık (1. gün)
| Görev | İş | İsterler | Saat | Bağımlı | Kart | Alan |
|---|---|---|---|---|---|---|
| G01 | Kurulum, **her üye kendi bilgisayarında, kendi işine gerekeni** (3 × 1,5 sa üst sınır; kartla çalışmayan Arduino IDE ve CH340 kurmaz): Arduino IDE, CH340 sürücüsü, Python + `pyside6 pyqtgraph pyserial numpy pytest`, VS Code, Git/GitHub Desktop | — | 4,5 | — | | ORT |
| G02 | GitHub deposu, klasör yapısı (`arduino/`, `pc/`, `sahte_arduino/`, `docs/`), `.gitignore`, README iskeleti; üyeleri ekle | DOK-03 | 1 | G01 | | DOK |
| G03 | **Protokol belgesi v1**: mesaj tablosu (`$D $A $E $H $C $P`), alanlar, örnek satırlar, sağlama hesabı, hata kodları, sürüm. Üç kişi okur; onay şart değil (+2 × 0,5 sa) | DOK-01, ILT-01..04 | 4 | — | | DOK |
| G04 | **Ortak yapay zeka bağlam belgesi**: proje özeti, teknik kararlar (B1–B6), kod inceleme listesi (2.3.4), "bitti" tanımı, protokol belgesine bağlantı. Herkes kendi aracına (Claude / ChatGPT) bunu verir | — | 1,5 | G03 | | DOK |
| G05 | Devre kurulumu: LM35, LDR bölücüler (2 adet), HC-SR04, pin planına göre; güç vermeden ikinci kişi kontrolü | ARD-09 | 2,5 | — | ● | DON |
| G06 | Sensör deneme kodları: her sensör ayrı ayrı Serial Monitor'de; değerlerin makullüğü (termometre, cetvel, el ile ışık kapatma) | ARD-01 | 2 | G05 | ● | DON |
| G07 | Eyleyici devresi: LED'ler / RGB LED dirençleriyle, fan + sürücü modülü; basit aç/kapa ve PWM denemesi | ARD-04, ARD-09 | 2 | G05 | ● | DON |
| G08 | **Öğrenme deneyleri, her üye** (3 × 2 sa): "delay'siz yanıp sönen LED" (`millis`), küçük Qt penceresi + pyqtgraph grafiği, iş parçacığı + sinyal denemesi; yapay zekadan açıklamalı | — | 6 | G01 | ◐ | ORT |
| | **Dilim 0 toplam** | | **23,5** | | | |

### Dilim 1: Uçtan uca iskelet (2. gün)
| Görev | İş | İsterler | Saat | Bağımlı | Kart | Alan |
|---|---|---|---|---|---|---|
| G09 | Arduino iskeleti: `millis` zamanlayıcıları, sensör okuma fonksiyonları, 20 Hz `$D` gönderimi, açılışta `$H` | ARD-01, ARD-02, ARD-05 | 3 | G03, G06 | ◐ | ARD |
| G10 | Arduino protokol yardımcıları: satır oluşturma, sağlama hesabı (`char[]`, `F()`) | ILT-02, ILT-03 | 1,5 | G03 | ◐ | ARD |
| G11 | **Sahte Arduino v1** (Python, TCP sunucusu `socket://localhost:7777`): `$H`, 20 Hz `$D` (gerçekçi değerler), `$P` yanıtı | TST-01, BAG-04 | 3 | G03 | | TST |
| G12 | Ayrıştırıcı + sağlama doğrulama + birim testleri (geçerli / bozuk / yarım satır) | ILT-03, TST-02 | 2,5 | G03 | | PCÇ |
| G13 | Bağlantı yöneticisi: port listesi, URL ile açma (`COM3`, `socket://`, `rfc2217://`), bağlan / kes, durum bilgisi | BAG-01, BAG-02, BAG-04 | 2,5 | G01 | | PCÇ |
| G14 | **Okuyucu iş parçacığı** (QThread): zaman aşımlı satır okuma → ayrıştırma → varış zamanı damgası → sinyal | MIM-01, MIM-03 | 3 | G12, G13 | | PCÇ |
| G15 | Ana pencere iskeleti: üç sayısal gösterge + bir canlı grafik; QTimer ile ≈30 Hz toplu çizim | GOS-01, GOS-02 (bir grafik), MIM-02 | 3 | G14 | | PCA |
| G16 | **Entegrasyon 1**: önce sahte Arduino, sonra gerçek kartla uçtan uca; sözleşme testi (iki çıktıdan 100'er satır ayrıştırıcıdan geçer) | ILT-01..04 | 1,5 | G09, G10, G11, G15 | ● | TST |
| | **Dilim 1 toplam** | | **20** | | | |

### Dilim 2: En az teslim (3.–4. gün)
| Görev | İş | İsterler | Saat | Bağımlı | Kart | Alan |
|---|---|---|---|---|---|---|
| G17 | Arduino komut alma: baytları her döngüde tampona alma, satır bitince ayrıştırma, `$A` onay / `ERR` | ARD-03, KMT-02 | 3 | G10 | ◐ | ARD |
| G18 | Arduino LED / fan komutları (`LED`, `FAN` PWM) ve durumun `$D` mesajına eklenmesi | ARD-04, KMT-01, GOS-04 | 1,5 | G07, G17 | ● | ARD |
| G19 | HC-SR04 zaman aşımlı ölçüm (25 ms, 70 ms'de bir); sensör hatalarında `$E` ve "değer yok" | ARD-03, ARD-07 | 2 | G09 | ● | ARD |
| G20 | Arduino `$P` ping yanıtı (hemen, sıra no + `millis`) | ILT-04 | 1 | G17 | ◐ | ARD |
| G21 | Bilgisayar yazma kuyruğu / kilitli yazma (komut ve ping karışmaz) | MIM-04 | 1,5 | G14 | | PCÇ |
| G22 | Üç grafik + NumPy halka tampon (son 60 sn) | GOS-02, GOS-05 | 2 | G15 | | PCA |
| G23 | Eşik paneli (alt / üst, doğrulama) + alarm gösterimi (renk, uyarı yazısı) | ESK-01, ESK-02, ESK-03 | 3 | G15 | | PCA |
| G24 | Komut paneli (LED / fan düğmeleri, kaydırıcılar) + bekleyen komut takibi + 500 ms onay zaman aşımı uyarısı | KMT-01, KMT-03 | 3 | G15, G21 | | PCA |
| G25 | Eyleyici durum göstergesi (Arduino'dan gelen bilgiyle) | GOS-04 | 1 | G15 | | PCA |
| G26 | Hata gösterimi: sensör bazında hata durumu, iletişim sayaçları (sağlama, kayıp, onaysız, kopma) | HAT-01, HAT-02 | 2 | G15 | | PCA |
| G27 | Kopma algılama (2 sn veri yok / hata), yeniden bağlanma, "port meşgul" mesajı | BAG-03, BAG-05 | 2,5 | G14 | | PCÇ |
| G28 | RTT ölçümü: ping döngüsü (`perf_counter`), istatistik (en küçük, ortalama, ortanca, %95, en büyük), histogram | OLC-01 | 2,5 | G21 | | PCÇ |
| G29 | Komut gecikmesi ölçümü (gönderim → onay) | OLC-02 | 1 | G24 | | PCÇ |
| G30 | FPS ve çizimler arası süre ölçümü | OLC-03 | 1,5 | G15 | | PCÇ |
| G31 | Ölçüm paneli (canlı değerler) + CSV'ye kaydet | OLC-04 | 2 | G28, G30 | | PCÇ |
| G32 | **Sahte Arduino v2**: komutlara `$A` yanıtı ve senaryolar (eşik aşımı, sensör hatası, bozuk mesaj, onay göndermeme, kopma); senaryo seçimi komut satırından | TST-01 | 3 | G11 | | TST |
| G33 | **Entegrasyon 2 + en az teslim kabul kontrolü**: senaryo testleri, gerçek kartla kabul ölçütleri, 2.1.2 tablosunun satır satır işaretlenmesi | Tüm M | 3 | G17–G32 | ● | TST |
| G34 | Pin planı belgesi + devre fotoğrafı; README'nin tamamlanması (kurulum, çalıştırma, sahte Arduino kullanımı) | DOK-02, DOK-03 | 1,5 | G07, G16 | | DOK |
| | **Dilim 2 toplam** | | **37** | | | |

### Dilim 3: Güçlendirme (5.–6. gün)
| Görev | İş | İsterler | Saat | Bağımlı | Kart | Alan |
|---|---|---|---|---|---|---|
| G35 | **Karşılaştırma deneyi**: "bloke eden" test modu (okuma ana iş parçacığında) ↔ önerilen yapı; aynı koşulda FPS ve olay döngüsü gecikmesi; grafikler | OLC-07 | 4 | G31 | | PCÇ |
| G36 | Arduino güvenli durum: 3 sn haber yoksa fan kapalı / yerel kural | ARD-06 | 1 | G17 | ● | ARD |
| G37 | Arduino otomatik mod: `THR` ve `MODE` komutları, eşik + histerezisle fan / LED kuralı | ESK-05, KMT-04 | 2,5 | G17, G18 | ◐ | ARD |
| G38 | Bilgisayar: manuel / otomatik mod anahtarı; `THR` değerlerinin bağlanınca Arduino'ya gönderilmesi (alarm eşikleri gönderilmez) | KMT-04, ESK-05 | 1,5 | G23, G24, G37 | | PCA |
| G39 | Alarmda histerezis ve en az 0,5 sn süre koşulu | ESK-04 | 1,5 | G23 | | PCA |
| G40 | `RATE` komutu (Arduino + arayüz) ve 10 / 20 / 50 / 100 Hz ölçüm serisi | KMT-05, OLC-08 | 2,5 | G17, G31 | ◐ | PCÇ |
| G41 | Grafikte eşik çizgileri + eşiklerin JSON ayar dosyasında saklanması | GOS-03, ESK-07 | 2 | G23 | | PCA |
| G42 | Zaman damgalı olay listesi + sensör verisinin CSV kaydı (toplu yazım) | HAT-03, KAY-01 | 2 | G26 | | PCA |
| G43 | Arduino filtreleri (mesafeye medyan, sıcaklığa ortalama) | ARD-08 | 1 | G19 | ◐ | ARD |
| G44 | 30 dk+ dayanıklılık testi (bellek, FPS, sayaçlar) ve çıkan düzeltmeler | TST-03, GOS-05 | 2 | G33 | ● | TST |
| G45 | Birim testlerinin genişletilmesi (istatistik, komut takibi, eşik mantığı) | TST-02 | 1,5 | G28, G39 | | PCÇ |
| | **Dilim 3 toplam** | | **21,5** | | | |

### Dilim 4: Teslim (7. gün; sunuma kadar düzeltme payı var)
| Görev | İş | İsterler | Saat | Bağımlı | Kart | Alan |
|---|---|---|---|---|---|---|
| G46 | **Rapor**: amaç, donanım ve pin planı, mimari şeması, bloke etmeyen tasarımın açıklaması, protokol, ölçüm yöntemi ve sonuç grafikleri, karşılaştırma deneyi, sınırlar | DOK-04 | 6 | G35, G40 | | DOK |
| G47 | Sunum slaytları | DOK-05 | 3 | G46 | | DOK |
| G48 | Demo senaryosu + **üç kişiyle prova** (3 × 1 sa): bağlan → canlı veri → eşik / alarm → komut → USB çek / tak → ölçüm ekranı | DOK-05 | 3 | G44 | ● | DOK |
| | **Dilim 4 toplam** | | **12** | | | |

### Sürekli işler (bütün hafta)
| Görev | İş | Saat | Alan |
|---|---|---|---|
| G50 | Kod incelemesi ve çapraz test: her görevin "bitti" kontrolünü yapan dışında biri yapar (2.3.3, 2.3.4) | 6 | ORT |
| G51 | Günlük kısa toplantı (≈15 dk × 3 kişi × 7 gün): dün ne bitti, bugün ne, engel var mı | 5 | ORT |
| | **Sürekli toplam** | **11** | |

### İsteğe bağlı artılar (C; vakit kalırsa, ana toplama dahil değil)
| Görev | İş | İsterler | Saat | Bağımlı | Kart |
|---|---|---|---|---|---|
| G60 | Alarmı onaylama / susturma | ESK-06 | 1 | G23 | |
| G61 | Protokol sürüm uyumu uyarısı | ILT-05 | 0,5 | G13 | |
| G62 | Veri yaşı ölçümü (saat farkı tahmini) | OLC-05 | 3 | G28 | ◐ |
| G63 | Fiziksel uçtan uca gecikme: LED → LDR | OLC-06 | 2 | G24, G06 | ● |
| G64 | Buzzer ile sesli alarm | B6 | 1 | G37 | ● |
| | **Artılar toplam** | | **7,5** | | |

## 3.1.3 İş yükü özeti
**Dilime göre**
| Dilim | Saat | Hedef gün | Kişi başı (3 kişi) |
|---|---|---|---|
| 0 Hazırlık | 23,5 | 1 | ≈7,8 |
| 1 İskelet | 20 | 2 | ≈6,7 |
| 2 En az teslim | 37 | 3–4 | ≈12,3 (2 günde) |
| 3 Güçlendirme | 21,5 | 5–6 | ≈7,2 (2 günde) |
| 4 Teslim | 12 | 7 | ≈4 |
| Sürekli | 11 | 1–7 | ≈3,7 |
| **Toplam (M + S)** | **≈125** | 7 gün | **≈42 saat (günde ≈6)** |
| Artılar (C) | +7,5 | vakit kalırsa | |

**Alana göre**
| Alan | Saat | Görevler |
|---|---|---|
| DON + ARD (donanım ve Arduino yazılımı) | ≈23 | G05–G07, G09, G10, G17–G20, G36, G37, G43 |
| PCÇ (bağlantı, okuyucu, ölçüm) | ≈27 | G12–G14, G21, G27, G28–G31, G35, G40, G45 |
| PCA (arayüz) | ≈21 | G15, G22–G26, G38, G39, G41, G42 |
| TST (sahte Arduino, entegrasyon, dayanıklılık) | ≈12,5 | G11, G16, G32, G33, G44 |
| DOK (protokol, bağlam belgesi, README, rapor, sunum, demo) | ≈20 | G02–G04, G34, G46–G48 |
| ORT (kurulum, öğrenme, inceleme, toplantı) | ≈21,5 | G01, G08, G50, G51 |

**Tahminin güncellenmesi:** Bölüm 1'deki kaba tahmin ≈77–128 kişi-saatti. Görev bazında hesap ≈125 saat (±%25: ≈95–155) veriyor, yani kaba aralığın üst ucu. **1 haftalık hedef için kişi başı günde ≈6 saat gerekiyor.** Bu tempo tutmazsa M + OLC-07 korunur, diğer S'ler sunuma kadarki süreye kayar (Bölüm 2, 2.3.2 kuralı).

## 3.1.4 Bağımlılıklar ve kritik yol
**Kritik yol** (en uzun bağımlılık zinciri; buradaki gecikme bütün projeyi geciktirir):
```
G03 Protokol (4) → G12 Ayrıştırıcı (2,5) → G14 Okuyucu iş parçacığı (3) → G15 Ana pencere (3)
   → G30 FPS ölçümü (1,5) → G31 Ölçüm paneli (2) → G35 Karşılaştırma deneyi (4)
   → G46 Rapor (6) → G47 Sunum (3)
Toplam ≈29 saat, ardışık
(Ona yakın ikinci zincir: G14 → G21 Yazma kuyruğu → G28 RTT → G31; yalnız 0,5 saat kısa.)
```
Bu zincir tek kişiye kalırsa bile ≈5–6 iş gününe sığar. Ama zincirdeki her gecikme doğrudan teslimi kaydırır, bu yüzden **kritik yol görevleri öncelikli ve en düzenli çalışacak kişiye** verilmeli (Faz 3.2).

**Paralel çalışmayı mümkün kılan iki görev:** `G03` (protokol) ve `G11` (sahte Arduino). İkisi bitince Arduino, bilgisayar çekirdeği ve arayüz akışları birbirini beklemeden ilerler. İlk gün sabahı önce G03 yapılmalı.

**Entegrasyon noktaları** (herkesin buluştuğu anlar): G16 (2. gün sonu), G33 (4. gün sonu), G44 ve G48 (6.–7. gün).

## 3.1.5 Tek kart kısıtı
- **Gerçek kart gerektiren (●) iş:** G05, G06, G07, G16, G18, G19, G33, G36, G44, G48 ≈ **20 saat** (G63, G64 artılarıyla +3). Bir haftada tek kartla rahat sığar: günde ortalama ≈3 saat kart kullanımı.
- **Wokwi ile de olan (◐) iş:** G08, G09, G10, G17, G20, G37, G40, G43. Kart sahibi olmayan biri Arduino kodu yazacaksa bunları benzetimde geliştirip son denemeyi kartta yapar.
- **Kartsız iş:** geri kalan her şey (bilgisayar uygulaması, sahte Arduino, ölçüm, belgeler) ≈ 105 saat.
- **Sonuç:** Kart sahibinin (kullanıcı) donanım ve Arduino akışını alması en doğal düzen. Diğer iki kişi sahte Arduino sayesinde kart beklemeden çalışır. İkinci bir klon kart (≈400 TL) bu kısıtı tamamen kaldırır ama zorunlu değil.

## 3.1.6 Görevlerden üç doğal iş akışı çıkıyor (Faz 3.2'nin girdisi)
Bağımlılıklar ve kart kısıtı, işi kendiliğinden üç akışa ayırıyor:

| Akış | İçerik | Saat (≈) | Kart |
|---|---|---|---|
| **A. Donanım + Arduino** | DON + ARD görevleri, gerçek kartla entegrasyon ve dayanıklılık testleri | 23 + ≈7 (G16, G33, G44 payı) | Kart sahibi |
| **B. Bilgisayar çekirdeği + ölçüm** | Bağlantı, okuyucu iş parçacığı, yazma kuyruğu, kopma, ölçümler, karşılaştırma deneyi | ≈27 | Kartsız |
| **C. Arayüz + sahte Arduino** | Pencere, grafikler, eşik / alarm, komut paneli, hata gösterimi, sahte Arduino v1–v2 | ≈21 + 6 | Kartsız |
| Ortak | Protokol, bağlam belgesi, kurulum, öğrenme, inceleme, toplantı, rapor, sunum, demo | ≈41,5 | — |

Akışların yükleri eşit değil (A ≈30, B ≈27, C ≈27). Ortak işlerin (özellikle rapor ve sunumun) dağılımıyla dengelenmesi ve bunun "adil" sayılıp sayılmayacağı Faz 3.2'nin konusu.

Sonraki faz: 3.2 Bölüştürme modelleri (akışa göre, dikey dilime göre, dönüşümlü) ve adalet ölçütleri (yük, öğrenme, görünürlük, risk).

---

# Faz 3.2: Bölüştürme Modelleri ve Adalet Ölçütleri
Durum: tamamlandı (2026-12-06).

## 3.2.1 "Adil" ne demek: altı ölçüt
Adalet yalnız saatleri eşitlemek değildir. Bu proje için altı ölçüt kullanıldı:

| # | Ölçüt | Ne demek | Nasıl ölçülür | Ağırlık |
|---|---|---|---|---|
| A1 | **İş yükü** | Herkesin harcadığı emek yakın | Kişi başı tahmini saat; hedef ±%10 | 3 |
| A2 | **Zorluk ve risk** | Zor, riskli ve kritik yoldaki işler tek kişide toplanmıyor | Kişi başına kritik yol saati, ⚠ işaretli ister sayısı | 2 |
| A3 | **Öğrenme** | Herkes projenin özünü öğreniyor: Arduino, Python, iş parçacığı, protokol | Herkesin her alandan en az bir işe dokunması ya da incelemesi | 2 |
| A4 | **Görünürlük** | Sunum ve raporda herkesin anlatacak somut bir parçası var; "görünmez iş" (test, belge) tek kişiye kalmıyor | Rapor ve sunumda kişi başına bölüm | 2 |
| A5 | **Bağımsızlık** | Kimse başkasını beklerken boş kalmıyor (tek kart kısıtı dahil) | Bekleme kaynaklı boş saat | 2 |
| A6 | **Sorumluluk netliği** | Her parçanın belli bir sahibi var; "kimin işiydi" tartışması çıkmıyor | Sahibi belirsiz görev sayısı | 1 |

Not: Ekipte iki farklı yapay zeka aracı (Claude, ChatGPT) kullanılıyor. Araçların hızı farklı olabilir; adalet **sonuç miktarına değil, üstlenilen iş ve sorumluluğa** göre ölçülür.

## 3.2.2 Bölüştürme modelleri
| Model | Nasıl | Artıları | Eksileri |
|---|---|---|---|
| **M1. Akışa göre (alan sahipliği)** | Herkes bir akışın sahibi: A donanım + Arduino, B bilgisayar çekirdeği + ölçüm, C arayüz + sahte Arduino (3.1.6) | Bağımlılıklar az, herkes beklemeden çalışır; kart sorunu çözülür; sahiplik net | Öğrenme dar kalabilir (herkes kendi alanını bilir); ortak işler dağıtılmazsa yük eşitsiz |
| **M2. Dikey dilim (özelliğe göre)** | Herkes bir özelliği uçtan uca yapar: ör. 1. kişi sıcaklık + fan + otomatik mod, 2. kişi ışık + LED + alarm, 3. kişi mesafe + ölçüm | Herkes her katmanı öğrenir; sunumda herkesin bir "özelliği" olur | Üç kişi aynı Arduino koduna ve aynı pencereye yazar → çakışmalar; tek kart herkese lazım; ortak iskelet (okuyucu, protokol) kimsenin değil |
| **M3. Havuzdan çekme (dönüşümlü)** | Görevler bir panoda; boşalan sıradaki uygun görevi alır | Yük kendiliğinden dengelenir; herkes farklı işlere dokunur | Sahiplik zayıf; kritik yol parçalanır; acemi ekipte "kim neyi yapıyordu" karışıklığı; kart sırası sorunu |
| **M4. Karma (önerilen)** | Akış sahipliği (M1) + ortak işlerin saat hesabıyla dağıtılması + çapraz inceleme ve eşli entegrasyonla öğrenme + 4. gün sonunda yük dengeleme | M1'in hızını ve netliğini korur, eksiklerini (öğrenme, görünürlük, yük) kapatır | Biraz düzen ister: pano, inceleme sırası, dengeleme toplantısı |

## 3.2.3 Modellerin puanlanması
Puan: 1 = zayıf, 2 = orta, 3 = iyi. Ağırlıklı toplam = Σ(puan × ağırlık); en yüksek 36.

| Ölçüt (ağırlık) | M1 Akış | M2 Dikey dilim | M3 Havuz | M4 Karma |
|---|---|---|---|---|
| A1 Yük (3) | 2 | 2 | 3 | 3 |
| A2 Zorluk / risk (2) | 2 | 2 | 1 | 3 |
| A3 Öğrenme (2) | 1 | 3 | 3 | 2 |
| A4 Görünürlük (2) | 2 | 3 | 2 | 3 |
| A5 Bağımsızlık (2) | 3 | 1 | 2 | 3 |
| A6 Sorumluluk (1) | 3 | 2 | 1 | 3 |
| **Ağırlıklı toplam** | **25** | **26** | **26** | **34** |

**Sonuç: M4 (karma).** M2, 1 haftalık süre ve tek kartla fazla çakışma üretir. M3 acemi bir ekipte kritik yolu dağıtır. M1 hızlıdır ama tek başına öğrenmeyi ve yük dengesini sağlamaz. M4 bunları ek kurallarla kapatıyor.

## 3.2.4 M4'te yükün hesabı (adil mi?)
**Sabit ortak pay (herkes eşit yapar):** kurulum G01 (1,5) + öğrenme G08 (2) + kod inceleme payı G50 (2) + toplantı G51 (≈1,7) + demo provası G48 (1) + protokol belgesini okuyup onaylama G03'ün payı (0,5) = **≈8,7 saat / kişi**.

**Dağıtılan ortak işler** (akış yüklerini eşitlemek için; yalnız öneri, kişi atamasını ekip yapar):

| İş | Saat | Kime (öneri) | Gerekçe |
|---|---|---|---|
| G03 Protokol belgesi (yazım) | 3 | B | Ayrıştırıcıyı B yazacak; A ilk gün devreyle meşgul |
| G02 Depo ve klasör yapısı | 1 | C | İlk gün C'nin sırası en boş |
| G04 Yapay zeka bağlam belgesi | 1,5 | C | Ortak belge işi; G03'ün hemen ardından |
| G34 Pin planı + README | 1,5 | A | Devreyi A kurdu |
| G46 Rapor | 6 | A, B, C 2'şer saat | Herkes kendi akışının bölümünü yazar (görünürlük) |
| G47 Sunum slaytları | 3 | C | Rapor bölümlerini birleştirir; anlatımı herkes kendi bölümü için yapar |

**Kişi başı toplam (tahmini saat):**
| Kişi | Akış işi | Dağıtılan ortak | Sabit ortak | **Toplam** | Ortalamadan sapma |
|---|---|---|---|---|---|
| A (donanım + Arduino; kart sahibi) | 29,5 | 1,5 + 2 = 3,5 | 8,7 | **≈41,7** | ≈−%0,4 |
| B (bilgisayar çekirdeği + ölçüm) | 27 | 3 + 2 = 5 | 8,7 | **≈40,7** | ≈−%3 |
| C (arayüz + sahte Arduino) | 27 | 1 + 1,5 + 2 + 3 = 7,5 | 8,7 | **≈43,2** | ≈+%3 |
| Toplam | | | | **≈125,6** | (yuvarlama farkı) |

**Zorluk ve risk dağılımı (A2):**
| Kişi | Kritik yol saati | Riskli (⚠) işler | Yorum |
|---|---|---|---|
| A | ≈2 (yalnız rapor payı) | ARD-03 (G17, G19), ARD-09 (G05) | Donanım hatası riski; kart sorumluluğu |
| B | ≈18 (G03, G12, G14, G30, G31, G35 + rapor payı) | MIM-01 (zor), BAG-03, OLC-07 | **En yüksek risk**; saati biraz düşük tutuldu |
| C | ≈8 (G15, rapor payı, G47 sunum) | GOS-05; sunumu birleştirme sorumluluğu | Görünür iş fazla; saati biraz yüksek |

Sonuç: Saatler ±%3 içinde eşit. Risk B'de toplanıyor; bu yüzden B'nin saati en düşük tutuldu ve B'nin kritik işleri için eşli çalışma kuralı konuldu (3.2.5). **M4 bu ölçütlerle adil.**

## 3.2.5 M4'ün adalet kuralları
1. **Çapraz inceleme sırası:** A'nın kodunu B, B'ninkini C, C'ninkini A inceler ve "bitti" kontrolünü yapar (2.3.3). Böylece herkes başka bir akışı da öğrenir (A3).
2. **Eşli entegrasyon:** G16 (A + B), G33 (A + C), G44 (A + B) iki kişiyle yapılır. Üçü de gerçek kart ister ve kart A'da olduğu için A her entegrasyonda var; B ve C sırayla katılır, böylece ikisi de kartı ve sistemi birlikte görür. (G44 ilk hâlinde B + C idi; kartsız ikili olduğu için düzeltildi.)
3. **Kritik yol yardımı:** B'nin G14 (okuyucu iş parçacığı) ve G35 (karşılaştırma deneyi) işlerinde takılma 2 saati geçerse C eşli çalışmaya katılır.
4. **Herkes bütünü anlatabilir:** Demo provasında (G48) her kişi kendi bölümüne ek olarak sistemin tamamını 2 dakikada anlatır. Sunumda hoca herkese her şeyi sorabilir (A3, A4).
5. **4. gün sonu dengeleme:** G33'te herkesin harcadığı ve kalan saat panoda karşılaştırılır. Biri ortalamadan %15'ten fazla gerideyse kritik yol dışındaki bir görevi en hafif kişiye devreder.
6. **Kart kuralı:** Kart A'da. Diğerlerinin kart gerektiren işi (entegrasyonlar) önceden saat belirlenerek birlikte yapılır; ya da ikinci bir klon kart alınır.
7. **Görünür takip:** Görevler bir panoda (GitHub Projects ya da paylaşılan tablo) sahibi, tahmini ve gerçek saatiyle izlenir. Tartışma çıkarsa sayılara bakılır.

## 3.2.6 Ekip kendisi paylaştırmak isterse
3.1'deki görev listesi her modelle kullanılabilir. Hangi yöntem seçilirse seçilsin, adil olup olmadığını şu dört soruyla kontrol edin:
- Kişi başı saatler ortalamanın ±%10'u içinde mi? (A1)
- Kritik yol (3.1.4) ve ⚠ işaretli işler tek kişide mi toplanmış? Toplanmışsa o kişinin saati azaltılmış mı? (A2)
- Herkes hem Arduino hem bilgisayar tarafında en az bir işe dokunuyor ya da inceliyor mu? (A3)
- Rapor ve sunumda herkesin kendi bölümü var mı? (A4)

Sonraki faz: 3.3 Genel iş planı (kapsam değişti, aşağıya bakın).

---

# Faz 3.3: Genel İş Planı
Durum: tamamlandı (2026-12-06). **Kapsam değişti:** Ekip gün bazlı takvim ve kişi ataması istemedi; iş bölümünü kendisi yapacak. 3.2'deki adil bölme yalnız fikir olarak kalır. Bunun yerine ekip için genel iş planı hazırlandı: **is-plani.md**
İçerik: teslim edilecekler, 5 aşama (her biri için yapılacaklar ve "bitti" koşulu), sıra ve bağımlılıklar, ekip çalışma kuralları, Claude/ChatGPT ortak bağlam paketi ve istem şablonu, görev maddeleri kontrol tablosu, iş bölümü fikri.

# Bölüm 3 Özeti
- İş 50 görevde (G01–G48, G50, G51; G49 kullanılmadı) + 5 artıda (G60–G64) ≈125 kişi-saat; kritik zincir ≈29 saat; kart gerektiren iş ≈20 saat (3.1).
- Adil bölme fikri: akış sahipliği + ortak işlerle dengeleme + çapraz inceleme (3.2). Karar ekibin.
- Uygulanacak plan: is-plani.md (3.3).
