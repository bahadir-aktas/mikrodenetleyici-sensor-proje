# Bölüm 4: Ekip Belgelerinin Fizibilitesi (README, İlk Adımlar, Proje Özeti HTML)
Durum: tamamlandı ve onaylandı (2026-12-06). Yazılan belgeler: `README.md`, `docs/ilk-adimlar.md`; proje özeti HTML sonra.

## 4.1 Okuyucular
| Okuyucu | Ne bilir | Ne ister | Nereden gelir |
|---|---|---|---|
| Ekip arkadaşı (asıl okuyucu) | Projeye dair ön bilgi yok; Arduino/Python/Git deneyimi az ya da yok | "Bu ne, ne yapmam lazım, nereden başlarım?" sorularının cevabı, adım adım | GitHub deposunun ana sayfası (README) |
| Arkadaşın yapay zeka aracı (ChatGPT / Claude) | Hiçbir şey; yalnız yapıştırılanı bilir | Düz, açık, tutarlı metin; çelişmeyen tek kaynak | Yapıştırılan dosya |
| Hoca (olası) | Konuyu bilir, projeyi bilmez | Projenin özü, mimari, ölçüm, kim ne yaptı | Depo ya da sunum |
| Biz, sonraki hafta | Ayrıntıları unutmuş | Bir bilginin hangi dosyada olduğu | README |

## 4.2 Araştırma bulguları
1. **Belge türleri karışmamalı.** Diátaxis çerçevesine göre dört tür belge var ve her biri farklı bir ihtiyaca cevap verir: öğretici (adım adım ilk deneyim), nasıl yapılır (belli bir işi yapma), başvuru (kesin ayrıntı: protokol, pin planı) ve açıklama (neden böyle, nasıl çalışıyor). En sık hata, adım adım anlatımın açıklamaya boğulması. → Bizde başvuru belgeleri zaten var (protokol, bağlam paketi, iş planı). Yeni belgeler bunları **tekrar etmez, bağlantı verir.**
2. **README, deponun kapısıdır.** GitHub kök klasördeki README.md'yi deponun ana sayfasında otomatik gösterir. İyi README kısa olur: proje ne, nasıl başlanır, ne nerede.
3. **Bağlantılar göreli yazılır.** GitHub mutlak yolların klonlanan depolarda çalışmayabileceğini söylüyor; `docs/protokol.md` gibi göreli yollar her bilgisayarda çalışır. → Depoya girecek belgelerde `C:\Dev\...` yolu kullanılmaz (Faz 4.2).
4. **Uyarı kutuları az kullanılır.** GitHub `> [!WARNING]` gibi beş tür uyarı kutusu çiziyor; kendi yazım kılavuzu bunları belge başına bir iki taneyle sınırlamayı öneriyor. → Yalnız kartı bozabilecek konular için (fan doğrudan pine bağlanmaz, D0/D1 boş).
5. **Şemalar metin olarak yazılabilir.** GitHub, Markdown içindeki Mermaid şemalarını çizer; yapay zeka araçları da aynı metni okuyabilir. → Sistem şeması resim yerine Mermaid ile (hem ekran hem yapay zeka için).
6. **HTML dosyası GitHub'da sayfa olarak görünmez**, kaynak kod olarak görünür. Sayfa olarak görmek için indirip tarayıcıda açmak (ya da ileride GitHub Pages) gerekir. → HTML, Markdown belgelerinin yerine geçmez; görsel özet ve sunum yardımcısıdır.

## 4.3 Karar: üç belge, üç ayrı iş
| Belge | Dosya | Türü | Tek cümlelik işi | Uzunluk |
|---|---|---|---|---|
| **README** | `README.md` (kök) | Kapı + yol haritası | "Bu depo ne, nereden başlarım, aradığım bilgi hangi dosyada?" | Kısa: ≈1–2 ekran |
| **İlk Adımlar** | `docs/ilk-adimlar.md` | Öğretici + kısa açıklama | "Projeyi 5 dakikada anla, başlamak için gerekenleri hazırla, kurulumu yap, ilk gün ne yapacağını bil." | Orta: ≈150–200 satır |
| **Proje Özeti (HTML)** | `docs/proje-ozeti.html` | Görsel açıklama | "Sistemin nasıl çalıştığını ve projenin özünü tek sayfada, görsel olarak göster." | Tek sayfa |

Dosya adları ASCII (kural). `ilk-adimlar` adı, Claude'un kendi `baslangic.md` dosyasıyla karışmasın diye seçildi.

## 4.4 İçerik sınırı: her bilginin tek sahibi
Bir bilgi yalnız sahibi olan belgede ayrıntılı yazılır; diğerleri bir cümleyle anar ve bağlantı verir. Böylece bir şey değişince tek yer güncellenir, yapay zeka araçları çelişkili bilgi görmez.

| Bilgi | Sahibi (ayrıntı burada) | README | İlk Adımlar | HTML |
|---|---|---|---|---|
| Proje ne, neden | README (3–4 cümle) | ✔ | 1 paragraf | ✔ görsel |
| Sistem nasıl çalışır (Arduino → USB → program) | İlk Adımlar (Mermaid şema) | — | ✔ | ✔ ayrıntılı görsel |
| Görev metni maddeleri, ileri düzey beklenti | İlk Adımlar | — | ✔ | ✔ |
| Başlamak için gerekenler (malzeme, yazılım, hesap) | İlk Adımlar | bağlantı | ✔ | — |
| Kurulum adımları ve "doğru mu?" kontrolleri | İlk Adımlar | bağlantı | ✔ | — |
| Malzeme listesi | `fizibilite/malzeme-listesi.md` | — | bağlantı | — |
| Pin planı, teknik kararlar, klasör yapısı, kod kuralları | `docs/baglam-paketi.md` | üst klasörler | bağlantı | mimari görseli |
| Mesaj kuralları | `docs/protokol.md` | — | bağlantı + okuma bölümü | mesaj akışı görseli |
| Aşamalar, sıra, ekip kuralları | `is-plani.md` | bağlantı | ilk günün işleri | aşama zaman çizgisi |
| Yapay zekayla çalışma | `docs/baglam-paketi.md` §0, §8 | 1 satır | 3 adımlık özet | — |
| Hız hedefleri (≤100 ms, ≥25 FPS) | `docs/baglam-paketi.md` §2 | — | 1 cümle | ✔ görsel |
| Çalıştırma komutları | README (kod gelince, G34) | ✔ | — | — |

## 4.5 Bölüm listeleri
**README.md**
1. Başlık + 3–4 cümlelik tanım
2. Durum satırı (ör. "Planlama bitti, kod yazımı başlıyor"; elle güncellenir)
3. **Yeni misin? Buradan başla** → `docs/ilk-adimlar.md`
4. "Ne arıyorsan, nerede" tablosu (protokol, bağlam paketi, iş planı, malzeme, fizibilite, proje özeti)
5. Klasör yapısı (yalnız üst düzey; ayrıntı bağlam paketinde)
6. Programı çalıştırma (şimdilik "kod yazılınca eklenecek"; G34)
7. Ekip kuralları özeti (dal, kayıt mesajı biçimi; ayrıntı iş planı §5)

**docs/ilk-adimlar.md**
1. Bu belge kimin için, ne kadar sürer
2. Proje 5 dakikada: ne yapıyoruz, sistem şeması (Mermaid), görevin istediği maddeler, ileri düzey beklenti, hedef (≈1 hafta)
3. **Hangi adımlar senin için?** İhtiyaca göre parçalar (kişi ya da rol ataması değil; iş bölümü izlenimi verilmez, iş bölümünü ekip yapar; is-plani §8'deki fikir yalnız "isterseniz" diye anılır). Zorunlu sıra yok; kişi kendi işine gerekmeyen bölümü atlar:
   | Ne için | Gerekenler |
   |---|---|
   | **Herkes (en az)** | GitHub hesabı + depoyu indirme (Git ya da GitHub Desktop), belgeleri okuma ve onaylama |
   | Bilgisayar programı ya da sahte Arduino yazacak / deneyecek | + Python ve paketler, VS Code. **Arduino kartı ve Arduino IDE gerekmez** (sahte Arduino kartın yerine geçer) |
   | Arduino kodu yazacak ya da devre kuracak (kart kimdeyse) | + Arduino IDE, CH340 sürücüsü, malzeme ve devre |
   | Yalnız rapor / sunum / ölçüm yorumu | Yalnız "Herkes (en az)" satırı; programı denemek isterse Python satırı |
   Her kurulum adımının başında "kimin için" etiketi olur (ör. "Yalnız Arduino ile çalışacaksan"). Kartı olmayan kişi gerçek kartla yapılan işleri (entegrasyon) kart sahibinin bilgisayarında, onunla birlikte yapar.
4. Kurulum adım adım (yalnız kendi satırındaki adımlar): her adımın sonunda "doğru gittiğini nasıl anlarsın" (ör. Aygıt Yöneticisi'nde "USB-SERIAL CH340 (COMx)")
5. İlk gün: okuma sırası (protokol 0–5 ve 9, bağlam paketi 0), isteğe bağlı "okudum" kutuları, ilk işler (G03/G04'e göz atma, devre, sahte Arduino)
6. Yapay zekayla çalışma: 3 adım + bağlantı
7. Takılırsan: sık sorunlar (COM portu görünmüyor, port meşgul, Serial Monitor açık, kart ısınıyor)
8. Kart güvenliği: tek uyarı kutusu

**docs/proje-ozeti.html** (Faz 5; kapsam o zaman kullanıcıyla netleşecek, öneri)
1. Proje bir bakışta (başlık, tek cümle, üç sensör + iki eyleyici)
2. Sistem şeması (Arduino → USB → program; komutlar ters yönde)
3. Bloke etmeme: programdaki iki işçi (dinleyen ve çizen), neden donmaz
4. Mesaj akışı örneği (hazırım → veri → komut → onay)
5. Hedef sayılar ve neyin ölçüleceği
6. Aşamalar (0–4) zaman çizgisi
7. Belge haritası (hangi dosya ne işe yarar)
Teknik: tek dosya, dış kütüphane yok (internetsiz açılır), açık/koyu tema, yazdırılabilir. Sunumda da kullanılabilir.

## 4.6 Yazım kuralları (üç belge için)
- Türkçe, kısa cümle; teknik terim ilk geçtiği yerde parantez içinde açıklanır.
- Bağlantılar göreli; kişisel bilgi (kullanıcı adı, e-posta, kişisel yol) yok.
- Sayılar ve kararlar sahibi olan belgeden alınır, yeniden hesaplanmaz.
- Uyarı kutusu belge başına en çok 2.
- Yazıldıktan sonra kontrol: bağlantılar gerçek dosyaları gösteriyor mu, sayılar sahip belgeyle aynı mı.
- **Zorlama yok:** okuma sırası ve kurulum öneri niteliğinde; her bölüm "kimin için" olduğunu baştan söyler, okuyucu kendine gerekmeyeni atlar. Herkes için zorunlu olan yalnız: depoya erişim, protokol ve bağlam paketinin onayı, kart güvenliği kuralları (devreye dokunacaksa).

## 4.7 Sonuç
Yapılabilir ve düşük riskli: içerik zaten var, yeni belgeler onu düzenleyip yönlendiriyor. Tahmini yazım maliyeti: README + İlk Adımlar ≈25–35k token (Faz 3); HTML ≈30–45k token (Faz 5, tarayıcı doğrulamasıyla).

Kaynaklar:
- GitHub, About the repository README file: https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes
- GitHub, Basic writing and formatting syntax (göreli bağlantılar, uyarı kutuları): https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/basic-writing-and-formatting-syntax
- GitHub Docs style guide (uyarı kutusu sınırı): https://docs.github.com/en/contributing/style-guide-and-content-model/style-guide
- Diátaxis: https://diataxis.fr/ ve https://www.diataxis.fr/start-here/
