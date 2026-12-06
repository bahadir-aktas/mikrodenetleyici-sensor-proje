# Malzeme Kontrol Listesi
Ekip elle işaretler: elde olanı [x] yapın, eksik kalanları sipariş edin. Ayrıntı ve gerekçeler: fizibilite/1-proje-fizibilitesi.md (1.1.5–1.1.6, 1.3.1). Pin planı: `docs/baglam-paketi.md` bölüm 3.
Z = zorunlu · Ö = önerilen · İ = isteğe bağlı (artı özellik)

## Kart ve bağlantı
- [ ] Z · Arduino Uno R3 uyumlu kart, 1 adet (setten gelen klon). İkinci kart paralel çalışmayı kolaylaştırır (İ)
- [ ] Z · USB-A – USB-B kablo (veri taşıyan)
- [ ] Z · Breadboard, 830 delik
- [ ] Z · Jumper kablo erkek-erkek (≈40)
- [ ] Ö · Jumper kablo dişi-erkek (≈40)

## Sensörler
- [ ] Z · LM35 (LM35DZ olur) sıcaklık sensörü, 1 adet. Bacak sırası belgesinden kontrol edilmeli
- [ ] Z · LDR 5 mm, 2 adet (biri ortam ışığı, biri LED → LDR gecikme ölçümü)
- [ ] Z · HC-SR04 ultrasonik mesafe sensörü, 1 adet
- [ ] İ · DS18B20 sıcaklık sensörü (+ 4,7 kΩ direnç)
- [ ] İ · BH1750 ışık sensörü (I2C)

## Eyleyiciler
- [ ] Z · LED 5 mm, en az 3 adet (kırmızı, yeşil, sarı)
- [ ] Ö · RGB LED 5 mm, ortak katot, 1 adet
- [ ] Z · Fan: **ya** L9110 sürücülü fan modülü (en kolay) **ya da** 5 V DC fan + lojik seviye MOSFET modülü (D4184 ya da FR120N). **IRF520 modülü almayın** (5 V'ta tam açılmaz)
- [ ] Z (çıplak fan + MOSFET kullanılırsa) · 1N4007 diyot, 1–2 adet
- [ ] İ · Buzzer: **yalnız aktif** buzzer modülü (pasif buzzer `tone()` ister, RGB LED'in mavi pinini bozar)

## Pasif elemanlar
- [ ] Z · Direnç 220 Ω ya da 330 Ω, en az 5 adet (LED'ler)
- [ ] Z · Direnç 10 kΩ, en az 3 adet (LDR bölücü)
- [ ] Z · Direnç 100 kΩ, 1 adet (LM35 çıkışı A0 → GND; sensör kopunca hata anlaşılsın diye)
- [ ] Ö · Kondansatör 100 nF ve 10 µF, 2–3 adet (besleme gürültüsü)

## Araç
- [ ] Ö · Dijital multimetre (ekipte 1 tane yeter)

## Bilgisayar tarafı (her ekip üyesi)
- [ ] Arduino IDE 2.x
- [ ] CH340 sürücüsü (kart COM portu olarak görünmezse)
- [ ] Python 3.11+ ve `pip install pyside6 pyqtgraph pyserial numpy pytest`
- [ ] VS Code
- [ ] Git + GitHub hesabı (GitHub Desktop kolaylaştırır)
