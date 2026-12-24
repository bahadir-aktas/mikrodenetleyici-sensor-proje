# İş Planı: Gerçek Zamanlı Sensör İzleme ve Kontrol Paneli
Ekip: 3 kişi (planlandığı gibi) · Sunum: büyük olasılıkla 2026-12-31 civarı (kesin değil) · Hazırlanma: 2026-12-06 · Güncelleme: 2026-12-24
Bu plan **neyin, hangi sırayla, hangi koşulla bitmiş sayılacağını** söyler.

> **Gerçekleşen durum (2026-12-24):** Plan üç kişilik ekip için yazıldı. 2026-12-17'den beri geliştirme ve devre kurulumu tek kişi tarafından, yapay zeka (Claude) ile yürütülüyor; ekip toplantısı, dal ve birleştirme isteği akışı kullanılmıyor (bölüm 5). Kart gerektirmeyen bütün işler bitti: bilgisayar programı, Arduino kodu, sahte Arduino ve ölçüm araçları. Arduino kodu, bilgisayarda çalışan **sanal Arduino Uno** üzerinde (derlenmiş gerçek kod) denendi. Devre 2026-12-18'de kuruldu ve temel işlevler gerçek kartla denendi. Kalanlar bölüm 3'ün sonundaki "Kalan işler" listesinde. Her aşamanın altında kısa bir durum satırı var.

Ayrıntı gerekirse:
- Görevlerin tam listesi (saat, bağımlılık, kart gereksinimi): fizibilite/3-is-bolumu-fizibilitesi.md (3.1)
- İsterler ve "bitti" testleri: fizibilite/2-isterler-fizibilitesi.md
- Teknik arka plan (donanım, protokol, mimari): fizibilite/1-proje-fizibilitesi.md
- Malzeme kontrol listesi: fizibilite/malzeme-listesi.md

---

## 1. Ne yapıyoruz (bir paragraf)
Arduino Uno'ya bağlı sıcaklık (LM35), ışık (LDR) ve mesafe (HC-SR04) sensörleri sürekli ölçüm yapar ve değerleri USB kablosuyla saniyede 20 kez bilgisayara yollar. Bilgisayardaki Python programı (PySide6 + pyqtgraph + pySerial) değerleri canlı grafiklerle gösterir. Kullanıcının girdiği eşik değerleri aşılınca alarm verir, hataları gösterir ve kullanıcının komutlarıyla LED ve fanı kontrol eder. Program veriyi ayrı bir iş parçacığında okur, ekranı ayrı çizer; böylece ikisi birbirini bekletmez. İletişim gecikmesi ve ekran yenileme hızı ölçülüp raporlanır.

## 2. Teslim edilecekler
| Çıktı | İçerik |
|---|---|
| Çalışan sistem | Kurulu devre + Arduino kodu + bilgisayar programı |
| Kod deposu (GitHub) | `arduino/`, `pc/`, `sahte_arduino/`, `sanal_arduino/`, `tools/`, `docs/` |
| Protokol belgesi | İki tarafın konuştuğu mesaj biçimi |
| Rapor | Mimari, bloke etmeyen tasarım, protokol, ölçüm yöntemi ve sonuçları, karşılaştırma deneyi |
| Sunum + canlı demo | Bağlan → canlı veri → eşik/alarm → komut → USB çek/tak → ölçüm ekranı |

## 3. Aşamalar
Her aşama **kendi başına çalışan** bir sürüm bırakır. Bir aşamanın "bitti" koşulu sağlanmadan sonrakinin isteğe bağlı işlerine geçilmez.

### Aşama 0: Hazırlık
**Amaç:** Herkes çalışabilir durumda; iki taraf aynı "dili" konuşmaya hazır.
Yapılacaklar:
- [ ] Herkes **kendi işine gereken** kurulumu yapar (G01). Herkese gereken: Git / GitHub. Bilgisayar programını çalıştırmak için: + Python + `pyside6 pyqtgraph pyserial numpy pytest`, VS Code. Arduino kartıyla çalışmak için: + Arduino IDE, CH340 sürücüsü. Hangi iş için neyin gerektiği `docs/ilk-adimlar.md`'de.
- [ ] GitHub deposu ve klasör yapısı açılır, herkes eklenir. (G02)
- [ ] **Protokol belgesi v1** yazılır; herkes göz atar, itiraz varsa konuşulur. (G03) ← **en önce bu** · Hazır: `docs/protokol.md`
- [ ] **Ortak yapay zeka bağlam belgesi** hazırlanır (bölüm 6). (G04) · Taslak hazır: `docs/baglam-paketi.md`
- [ ] Devre kurulur: sensörler, LED'ler, fan + sürücü; güç vermeden ikinci kişi kontrol eder. (G05, G07)
- [ ] Her sensör tek tek Serial Monitor'de doğru okunur. (G06)
- [ ] Herkes kısa öğrenme deneylerini yapar: `delay`'siz yanıp sönen LED, küçük Qt penceresi + grafik, iş parçacığı denemesi. (G08)

**Bitti koşulu:** Üç sensör Serial Monitor'de makul değer veriyor; LED ve fan elle sürülebiliyor; herkes protokol belgesine göz attı; herkesin bilgisayarında kendi işine gereken araçlar çalışıyor.

**Durum (2026-12-24):** Bitti. Devre kuruldu, sensörler, LED ve fan tek tek denendi (G05–G07; deneme programları `arduino/parca_testleri/`). Devre daha düzenli olması için büyük breadboard'da baştan kurulacak; yerleşim ve kontrol listesi: `docs/pin-plani.md`.

### Aşama 1: Uçtan uca iskelet
**Amaç:** Veri Arduino'dan ekrana, doğru mimariyle akıyor (henüz sade).
Yapılacaklar:
- [ ] Arduino: `millis` ile zamanlama, sensör okuma, saniyede 20 veri mesajı, açılışta "hazırım" mesajı, sağlama hesabı. (G09, G10)
- [ ] **Sahte Arduino v1:** protokole uygun veri üreten Python programı (kartsız çalışmak için). (G11)
- [ ] Bilgisayar: mesaj ayrıştırıcı + birim testleri. (G12)
- [ ] Bilgisayar: bağlantı yöneticisi (port seçimi, bağlan/kes; `COM3` ya da `socket://127.0.0.1:7777`). (G13)
- [ ] Bilgisayar: **okuyucu iş parçacığı** (veriyi arayüzden ayrı okur). (G14)
- [ ] Bilgisayar: ana pencere, sayısal göstergeler, bir canlı grafik, zamanlayıcıyla çizim. (G15)
- [ ] Entegrasyon: önce sahte Arduino, sonra gerçek kartla. (G16)

**Bitti koşulu:** Hem gerçek karttan hem sahte Arduino'dan gelen veri ekranda akıyor; okuma ayrı iş parçacığında; iki taraftan 100'er satır ayrıştırıcıdan hatasız geçiyor.

**Durum (2026-12-24):** Bitti. Gerçek kartla sözleşme testi de geçti (G16): açılış mesajı, 100 hatasız veri satırı, ping yanıtları ve veri hızı.

### Aşama 2: En az teslim (görevin tüm maddeleri)
**Amaç:** Görev metnindeki her istek çalışıyor.
Yapılacaklar:

*Arduino tarafı*
- [ ] Komut alma (parça parça), komutu uygulama ve onay mesajı. (G17)
- [ ] LED ve fan komutları; durumlarının veri mesajına eklenmesi. (G18)
- [ ] Mesafe sensöründe zaman aşımlı ölçüm; sensör hatalarının bildirilmesi. (G19)
- [ ] Ping'e anında yanıt. (G20)

*Bilgisayar çekirdeği*
- [ ] Güvenli yazma (komut ve ping karışmaz). (G21)
- [ ] Kopma algılama, yeniden bağlanma, "port başka programda açık" mesajı. (G27)
- [ ] Gecikme ölçümü (ping ile gidiş-dönüş), komut gecikmesi, ekran yenileme hızı (FPS). (G28, G29, G30)
- [ ] Ölçüm paneli ve CSV'ye kaydetme. (G31)

*Arayüz*
- [ ] Üç canlı grafik (son 60 sn). (G22)
- [ ] Eşik paneli (doğrulamalı) + alarm gösterimi. (G23)
- [ ] Komut paneli (LED/fan) + onay gelmezse uyarı. (G24)
- [ ] LED/fan durum göstergesi. (G25)
- [ ] Hata gösterimi: sensör hataları, iletişim hata sayaçları. (G26)

*Test ve belge*
- [ ] **Sahte Arduino v2:** komut yanıtları ve hata senaryoları (eşik aşımı, sensör hatası, bozuk mesaj, onaysız komut, kopma). (G32)
- [ ] Pin planı + devre fotoğrafı; README'nin "Programı çalıştırma" bölümü. (G34) · Pin planı `docs/pin-plani.md` ve README çalıştırma bölümü yazıldı; fotoğraf devre kurulunca eklenecek.
- [ ] **Kabul kontrolü:** görev metninin her maddesi tek tek denenir. (G33)

**Bitti koşulu:** Bölüm 7'deki "görev maddeleri" listesinin hepsi işaretli. Gecikme ve FPS ölçümü çalışıyor.

**Durum (2026-12-24):** Bütün maddeler sahte ve sanal Arduino ile çalışıyor ve testli. Gerçek kartla denenip geçenler: bağlan/kes, USB çekilince yeniden bağlanma, "port meşgul" mesajı, LED ve fan komutları (komut onayı ortanca 4,9 ms), sensör kablosu çıkınca hata, eşik alarmı ve onayı, 1000 ping'in tamamına yanıt. Kalan: gecikme ve ekran hızının gerçek kartla rapor için ölçülmesi, bölüm 7 tablosunun işaretlenmesi (G33) ve devre fotoğrafı.

### Aşama 3: Güçlendirme
**Amaç:** İleri düzey beklentiyi güçlü biçimde kanıtlamak ve sistemi sağlamlaştırmak.
Yapılacaklar (sıra önemli; zaman darsa sondan kısılır):
- [ ] **Karşılaştırma deneyi:** bilerek bloke eden sürüm ile doğru sürümü aynı koşulda ölçmek, grafiklemek. ← en değerli iş (G35)
- [ ] Arduino güvenli durum: bilgisayardan haber gelmezse fanı kapat. (G36)
- [ ] Otomatik mod: eşik aşılınca fanı Arduino açar; bilgisayardan manuel/otomatik seçimi. (G37, G38)
- [ ] Alarmda titremeyi önleme (histerezis). (G39)
- [ ] Gönderim hızı ayarı ve farklı hızlarda (10/20/50/100 Hz) ölçüm serisi. (G40)
- [ ] Grafikte eşik çizgileri; eşiklerin ayar dosyasında saklanması. (G41)
- [ ] Olay listesi; sensör verisinin CSV kaydı. (G42)
- [ ] Sensör filtreleri. (G43)
- [ ] 30 dakikalık dayanıklılık testi. (G44)
- [ ] Ek birim testleri. (G45)

**Bitti koşulu:** Karşılaştırma deneyinin grafikleri hazır; sistem 30 dakika sorunsuz çalışıyor.

**Durum (2026-12-24):** Bütün maddeler yapıldı. Karşılaştırma deneyi ve hız serisi sahte ve sanal Arduino ile ölçüldü; 30 dakikalık test sahte Arduino ile geçti. Gerçek kartta fan kartın 5V'unu düşürüp sıcaklığı şişiriyordu; fan 3 × AA pille ayrı beslenerek çözüldü (`docs/fan-besleme-sorunu.md`). Kalan: otomatik modda fanın kendiliğinden kapanması, ölçümlerin gerçek kartla tekrarı ve fan takılıyken 30 dakikalık test (G44).

### Aşama 4: Teslim
- [ ] Rapor. (G46)
- [ ] Sunum slaytları. (G47)
- [ ] Demo senaryosu + prova: sistemin tamamı kısaca anlatılabiliyor. (G48) · Senaryo yazıldı: `docs/demo-senaryosu.md`.

**Bitti koşulu:** Demo 5 dakikada aksamadan prova edildi; rapor görevin her maddesini karşılıyor.

**Durum (2026-12-24):** Demo senaryosu yazıldı ve buzzer, RGB LED ile pil için güncellendi; prova yapılmadı. Rapor ve sunum en sona, gerçek kart ölçümlerinden sonra yazılacak (teslim biçimi henüz belli değil).

### Vakit kalırsa (artı)
Alarmı onaylama/susturma · protokol sürüm uyarısı · veri yaşı ölçümü · LED → LDR ile fiziksel uçtan uca gecikme ölçümü · buzzer ile sesli alarm. (G60–G64) · **Durum (2026-12-24):** hepsinin programı yazıldı ve testli. RGB LED durum rengi ve sürüklerken canlı kaydırıcı da eklendi. Buzzer, RGB LED, LED → LDR ölçümü ve canlı kaydırıcı gerçek kartta henüz denenmedi.

### Kalan işler (2026-12-24, sırayla)
- [ ] 1. Karta güncel program yüklenir (buzzer ve RGB için gerekli).
- [ ] 2. Devre **büyük breadboard'da** baştan kurulur: her parça ayrı bölgede, parça parça, her parçadan sonra denenerek. Küçük breadboard'da kablolar karışmıştı. Yerleşim planı: `docs/pin-plani.md` bölüm 5.1; kesin delik adresleri kurulum başlarken yazılır.
- [ ] 3. Buzzer ve RGB LED kartta denenir. Senaryo: el mesafe sensörüne 20 cm'den yakına gelince buzzer öter ve RGB kırmızı olur. Bunun için ayrı bir Arduino kuralı yok; paneldeki mesafe alt eşiği ve "Alarmda buzzer öttür" kutusu yeter. Panel kapalıyken ya da kart bağlı değilken ses çıkmaz.
- [ ] 4. Otomatik mod kartta denenir: ısınınca fan açılır, soğuyunca kendiliğinden kapanır.
- [ ] 5. Fan sabitlenir, pil beslemesinde akımı ölçülür, 5–10 dakika sürekli çalıştırılır. Sunum için kablolu 3'lü pil yatağı alınır.
- [ ] 6. Gerçek kartla rapor ölçümleri: gidiş-dönüş süresi, komut onayı, ekran hızı, veri yaşı, LED → LDR gecikmesi, karşılaştırma deneyi, hız serisi. Önce `tools/karsilastirma.py`, `tools/hiz_serisi.py` ve `tools/dayaniklilik.py` araçlarına gerçek kart portu seçeneği (`--port`) eklenir; şu an kendi başlattıkları sahte ya da sanal Arduino ile çalışıyorlar.
- [ ] 7. Fan takılıyken 30 dakikalık dayanıklılık testi (G44).
- [ ] 8. Devre fotoğrafı çekilir, `docs/pin-plani.md` ve `docs/demo-senaryosu.md` içindeki boş yerler doldurulur.
- [ ] 9. Bölüm 7'deki tablo gerçek kartla tek tek işaretlenir (G33), demo prova edilir (G48).
- [ ] 10. Sunum tarihi ve teslim biçimi hocadan öğrenilir; rapor ve sunum hazırlanır (G46, G47).

Denenemeyecek olan: USB çıkıkken otomatik kuralın sürmesi (kart USB'den beslendiği için ayrı bir kart beslemesi ister); raporda belirtilir.

## 4. Sıra ve bağımlılıklar
```
Protokol belgesi ──┬──► Sahte Arduino ──────────────┐
                   ├──► Arduino kodu (kartla) ──────┤
                   └──► Ayrıştırıcı → Okuyucu iş ───┴──► Entegrasyon → Arayüz / komut / ölçüm
                        parçacığı → Ana pencere          → Kabul kontrolü → Karşılaştırma deneyi → Rapor → Sunum
```
- **İlk iş protokol belgesi.** O bitmeden kod yazılırsa parçalar birleşmez.
- **İkinci iş sahte Arduino.** Kart tek olduğu için diğerleri bununla beklemeden çalışır.
- **Kritik zincir:** protokol → ayrıştırıcı → okuyucu iş parçacığı → ana pencere → ölçümler → karşılaştırma deneyi → rapor → sunum (≈29 saat ardışık). Bu zincirdeki gecikme teslimi kaydırır.
- **Kart gerektiren işler** (≈20 saat): devre kurulumu ve sensör denemeleri, LED/fan ve mesafe sensörü kodlarının denenmesi, entegrasyonlar, dayanıklılık testi, demo. Kart kimdeyse bu işler onun etrafında planlanır.
- Toplam iş ≈125 kişi-saat (tahmin) → 3 kişiyle 1 haftada kişi başı günde ≈6 saat.

## 5. Çalışma kuralları
Bu kurallar üç kişilik ekip için yazıldı. Tek kişilik çalışmada (2026-12-17'den beri) nasıl uygulandığı her maddenin sonunda yazıyor.

1. **Protokol belgesi tek kaynaktır.** Mesaj biçimini değiştirmek isteyen önce belgeyi günceller ve ekibe haber verir, sonra kodu değiştirir. *Tek kişide de geçerli: önce belge (sürüm kaydıyla), sonra kod.*
2. **GitHub:** Herkes kendi işi için dal (branch) açar, bitince ana dala birleştirme isteği (pull request) gönderir; başka biri inceleyip onaylar. Kayıt mesajında görev ve ister kimliği yazılır: `G19 / ARD-07: mesafe sensörü hata kodu`. *Tek kişide: kayıtlar doğrudan ana dala (main) gider; görev ve ister kimliği kuralı sürüyor.*
3. **"Bitti" tanımı:** (a) ilgili isterin kabul testi sağlandı, (b) yapan dışında biri denedi, (c) kod GitHub'da, (d) aşağıdaki kontrol listesi geçti. *Tek kişide (b) yerine: otomatik testler ve her aşamanın sonunda bağımsız bir yapay zeka incelemesi.*
4. **Kod kontrol listesi** (yapay zekanın ürettiği her kodda bakılır):
   - Arduino: `delay(` yok · mesafe ölçümü zaman aşımlı (yankı süresi kodun kendi döngüsüyle ölçülüyor, `pulseIn` kullanılmıyor) · komutlar parça parça okunuyor · `String` yerine `char[]` · mesajlar protokol belgesiyle birebir aynı.
   - Bilgisayar: seri okuma arayüz iş parçacığında değil · okuyucu iş parçacığı arayüze doğrudan dokunmuyor (sinyal kullanıyor) · grafik zamanlayıcıyla toplu çiziliyor · okuma zaman aşımlı, kablo çekilince donmuyor · veri listeleri sınırsız büyümüyor · port hataları yakalanıyor.
5. **Kart kuralı:** Kod yüklemeden önce bilgisayar programı ve Serial Monitor kapatılır (port aynı anda tek programda açık olabilir). Devre değiştirilirken kart USB'den ve fan pilden çıkarılır.
6. **Kısa günlük haberleşme:** Ne bitti, sırada ne var, takılan var mı. İlerleme bir panoda (GitHub Projects ya da ortak tablo) görev kimlikleriyle izlenir. *Tek kişide kullanılmıyor; ilerleme kayıt mesajlarında görev kimlikleriyle izleniyor.*
7. **Herkes bütünü bilir:** Kendi kısmını yapan, en az bir başka kısmın kodunu inceler. Sunumda herkese her şey sorulabilir. *Sunum öncesi ekip, sistemin tamamını README ve demo senaryosu üzerinden birlikte gözden geçirir.*

## 6. Yapay zeka (Claude / ChatGPT) ile çalışma
Ekipte iki farklı araç kullanılıyor; tasarımlar birbirinden kopmasın diye **herkes aynı bağlamı verir.**

**Ortak bağlam paketi:** `docs/baglam-paketi.md` (G04). Her yeni sohbetin başında bu dosya ve `docs/protokol.md` araca verilir. İçinde proje özeti, kesinleşmiş teknik kararlar, pin planı, klasör yapısı, kod kontrol listesi ve "bitti" tanımı var.

**İstem şablonu:** `docs/baglam-paketi.md` bölüm 8'deki şablon kullanılır (doldurulmuş örneği de orada). Başka şablon kullanılmaz.
**Kurallar:**
- Yapay zekanın "çalışır" demesi yetmez; kabul testi gerçekten yapılır.
- Anlamadığınız kodu birleştirmeyin; yapay zekaya satır satır açıklatın. Sunumda soru gelir.
- Devre bağlantısı önerilerini pin planı ve modül belgeleriyle karşılaştırın; yanlış bağlantı kartı bozabilir.

## 7. Teslim öncesi kontrol: görev maddeleri
| Görev metni | Karşılayan iş | ✓ |
|---|---|---|
| Arduino verileri seri port üzerinden bilgisayara göndermeli | Aşama 1 (G09, G10, G14) | ☐ |
| Sensör değerleri anlık gösterilmeli | Aşama 1–2 (G15, G22) | ☐ |
| Kullanıcı eşik değerleri belirleyebilmeli | Aşama 2 (G23) | ☐ |
| Bilgisayardan gönderilen komutlar Arduino tarafından uygulanmalı | Aşama 2 (G17, G18, G24) | ☐ |
| Alarm ve hata durumları arayüzde gösterilmeli | Aşama 2 (G23, G26, G19, G27) | ☐ |
| Veri alma ve arayüz güncelleme birbirini bloke etmemeli | Aşama 1 (G14, G15) + Aşama 3 (G35 kanıt) | ☐ |
| İletişim gecikmesi ölçülmeli | Aşama 2 (G28, G29) | ☐ |
| Arayüz güncelleme hızı ölçülmeli | Aşama 2 (G30) | ☐ |

## 8. İş bölümü için fikir (karar ekibin)
*Not (2026-12-18): Bu bölüm planlama dönemine aittir; iş bölümü uygulanmadı, geliştirme tek kişiyle yürüdü. Kayıt olarak bırakıldı.*

Tek kart olduğu için işin doğal olarak üç akışa ayrıldığı görülüyor:
- **Donanım + Arduino** (kart sahibi),
- **Bilgisayar çekirdeği + ölçümler** (en riskli ve kritik zincir burada),
- **Arayüz + sahte Arduino**.

Ortak işler (protokol, rapor, sunum, inceleme) bu akışların yükünü dengeleyecek biçimde dağıtılırsa kişi başı yük ≈41–43 saatte eşitlenir. Ayrıntı, adalet ölçütleri ve kontrol soruları: fizibilite/3-is-bolumu-fizibilitesi.md (3.2).
