# Malzeme Listesi (kesinleşti: 2026-12-15)
Ekipteki tek kart ve malzemeler bir kişide. Aşağıdakiler: elde olanlar + Robotistan siparişi. Ayrıntı ve gerekçeler: fizibilite/1-proje-fizibilitesi.md (1.1.5–1.1.6, 1.3.1). Pin planı: `docs/baglam-paketi.md` bölüm 3.
Sonuç (2026-12-15 donanım fizibilitesi): parçalar sağlam olduğu sürece, ikinci kart alınmasa bile, bu malzemeler görev metnindeki her isteri ve artı özellikleri karşılar.

## Elde olanlar
| Malzeme | Adet | Not |
|---|---|---|
| Arduino Uno klon (CH340) + USB A–B kablo | 1 | |
| Breadboard | 3 | 2 yarım boy (30 sütun), 1 tam boy. Ana devre bir yarım boya sığar (~17–21 sütun); ikincisi LED → LDR gecikme düzeneği; büyük yedek |
| Jumper erkek-erkek ve dişi-erkek | çok | Sayılmadı; siparişte birer paket var |
| LM35DZ | 1 | Orijinal |
| HC-SR04 | 1 | Daha önce çalıştı |
| LDR 5 mm (2 bacaklı) | 1 | |
| LED 5 mm | 6 | 4 kırmızı, 2 yeşil |
| Direnç 330 Ω | ~10 | LED'ler (ana LED 1 + RGB 3) |
| Direnç 1 kΩ ve 10 kΩ | çok | 10 kΩ: LDR bölücüleri |
| Kondansatör 100 nF ("104") | birkaç | Test edilmedi; siparişte yedek var |
| Aktif buzzer modülü | 1 | Bulunursa; siparişte yedek var |
| RGB LED | 1 | Tipi belli değil (ortak anot olabilir); siparişte ortak katot var |
| Dijital multimetre (DT830D) | 1 | 2026-12-15 test edildi: bip, 10k → 9,79 kΩ, AA pil → 1,47 V |

## Sipariş (Robotistan sepeti, 617,94 TL + 149 TL kargo = 766,94 TL)
| Ürün | Adet | Neden |
|---|---|---|
| L9110 sürücülü motor ve fan modülü | 2 | Zorunlu eyleyici; 1 yedek (motorlu parça). Pinler VCC, GND, INA, INB; 5 V |
| 5 mm LDR | 2 | 2 gerekiyor; eldekiyle 3, 1 yedek |
| LM35DZ (China) | 1 | Yedek (orijinali tükenmişti) |
| HC-SR04 | 1 | Yedek (zorunlu sensör; eldeki eski) |
| 1/4 W 100K direnç | 50 | LM35 çıkışı A0 → GND (kopukluk algısı); 1 kullanılır |
| 100 nF seramik kondansatör | 25 | Besleme gürültüsü; eldekilere yedek |
| 10 µF 35 V elektrolitik | 4 | Besleme gürültüsü |
| 100 µF 35 V elektrolitik | 4 | Fan modülünün VCC–GND'sine, modülün yanına (fan kalkışında gerilim düşmesi / kartın yeniden başlaması / LM35 değer zıplaması önlemi); 2 kullanılır. Uzun bacak +, şeritli taraf − (ters takılmaz) |
| 5 mm sarı LED | 10 | Yedek; mevcut protokolde ayrı alarm LED'i yok (alarm rengi RGB'de) |
| 5 mm şeffaf RGB LED, ortak katot | 2 | Durum LED'i (isteğe bağlı artı) |
| Aktif buzzer modülü | 1 | İsteğe bağlı artı; HIGH'da öter |
| Jumper dişi-erkek, 30 cm, 40'lı | 1 | HC-SR04, fan, buzzer (11 kablo) |
| Jumper erkek-erkek, 30 cm, 40'lı | 1 | ~30–35 kablo |

Yedek Uno alınmadı (2026-12-15): tek kartla yeterli; kablolama USB çıkarılmışken yapılır, güç vermeden önce ikinci kişi kontrol eder.
Alınmayanlar: dişi-dişi kablo (kullanılmıyor), IRF520 modülü (5 V'ta tam açılmaz), pasif buzzer (`tone()` RGB mavisini bozar), ikinci multimetre.

## Kurulumdan sonra eklenenler ve parça sonuçları (2026-12-24)
| Malzeme | Adet | Not |
|---|---|---|
| AA alkalin pil | 3 | **Gerekli.** Fanı ayrı besler (≈4,5–4,8 V). Fan modülü ≈0,5 A çekiyor, kartın USB beslemesi yetmiyor (`docs/fan-besleme-sorunu.md`). Sunum günü yenisi takılır |
| Kablolu 3'lü AA pil yatağı | 1 | Önerilir, elde yok; piller şimdilik kabloyla seri bağlı |
| 1 kΩ direnç | 1 | Eldekilerden; D5 ile fan modülünün INA ucu arasına |

Breadboard: ana devre yarım boya sığdı ama kablolar karıştı; devre tam boy breadboard'da yeniden kurulacak (`docs/pin-plani.md` bölüm 5.1).

Parça denemeleri (2026-12-18): yedek LM35DZ (China) bozuk çıktı, orijinali devrede. LDR'ler, HC-SR04, LED ve iki fan modülü çalışıyor. İki fan modülü ters yönlere üflüyor; havayı sıcaklık sensörüne üfleyen kullanılır. Buzzer ve RGB LED henüz denenmedi.

## Kurulumda dikkat
- Pilin +'sı kartın 5V'una asla bağlanmaz; yalnız GND'ler birleşir.
- Renk kuralı: kırmızı = 5V, siyah = GND, diğerleri sinyal. Kırmızı/siyah yetmezse tek bir değişiklikle (ör. turuncu = 5V, kahverengi = GND) bütün devrede aynı kalsın.
- 30 cm kablolar modüller için; breadboard içinde eldeki kısa kablolar.
- Breadboard'un güç hatları ortadan bölünmüş olabilir: multimetre bip kademesiyle kontrol edin, bölünmüşse kabloyla birleştirin.
- Parçalar gelince devreyi kurmadan önce her biri tek tek kısa bir test koduyla denenir.
- Elde olan RGB LED'in tipi multimetrenin diyot kademesiyle anlaşılır: siyah uç en uzun bacakta, kırmızı uç diğerlerinde yanıyorsa ortak katot.

## Bilgisayar tarafı (her ekip üyesi)
- [ ] Arduino IDE 2.x
- [ ] CH340 sürücüsü (klon kart COM portu olarak görünmezse; 16U2'li yedek kart sürücü istemez)
- [ ] Python 3.11+ ve `pip install pyside6 pyqtgraph pyserial numpy pytest`
- [ ] VS Code
- [ ] Git + GitHub hesabı (GitHub Desktop kolaylaştırır)
