# AGV Kamera ve Görüntü İşleme

**Hazırlayan: Nisa Nur Yılmaz**
Bu repo, laptop kamerasıyla yapılan dört işi içerir: **kamera kalibrasyonu**, **QR kodundan mesafe ve açı hesabı** (`solvePnP`), **renkli şerit takibi** (HSV) ve bunları birleştiren **kural tabanlı komut simülasyonu**. Ayrıca ışık değişimi bonusu için bir yöntem ve ölçüm aracı vardır.

Bu belgede iki tür bilgi ayrıdır: **ölçtüklerim** (tablolar ve CSV dosyaları) ve **tahminlerim** ("olası", "hipotez" diye işaretli). Sonuçların nasıl bulunduğunu, hangi hataları yaptığımı ve ne öğrendiğimi [`DENEME_GUNLUGU.md`](DENEME_GUNLUGU.md) dosyasına yazdım.

**Demo videosu:**`media/agv_demo_00`

---

## 1. Kurulum ve çalıştırma

Python 3.13.5 ve OpenCV 5.1.0 ile (Windows, Lenovo laptop dahili kamera, 1280x720) denenmiştir.

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

Hazır `calibration.npz` repoda bulunur, kalibrasyonu yeniden yapmadan aşağıdaki programlar çalışır. Kalibrasyon çözünürlüğü 1280x720'dir, kamera farklı çözünürlük verirse program hata verir.

| Ne yapmak istiyorsun | Komut |
|---|---|
| Kamera testi | `python test_camera.py` |
| Kalibrasyon fotoğrafı çek | `python calibrate_improved.py capture` (SPACE: kaydet, q: çık) |
| Kalibrasyonu hesapla | `python calibrate_improved.py calibrate` (`calibrate fixk3`: k3 sabit model) |
| Önce/sonra görseli (g: ızgara) | `python calibrate_improved.py undistort` |
| Fotoğraf sayısı deneyi | `python deney_foto_sayisi.py` (`fixk3` seçeneğiyle sade model) |
| Çizgi düzlüğü testi | `python duzluk_testi.py calibration_kagit_tam.npz` |
| QR mesafe ve açı | `python qr_pose.py` (başka kalibrasyon: `python qr_pose.py calibration_tablet_tam.npz`) |
| QR mesafe ölçümü (30 kare) | `python olcum_kaydet.py 34.0` sonra `python olcum_kaydet.py ozet` |
| Bant rengini ölç (HSV) | `python hsv_ayarla.py` (bandın üstüne tıkla, `a` öner, `w` kaydet) |
| Şerit takibi | `python lane_tracker.py` (`python lane_tracker.py mavi`) |
| Işık bonusu ölçümü | `python serit_olcum.py` (kullanım dosyanın başında) |
| Tümünü birleştiren demo | `python agv_demo.py` (v: video kaydı, s: görüntü, c: renk, b: ışık bonusu, m: maske, q: çık) |
| Karar kurallarının testi | `python agv_karar.py` |

## 2. Dosya düzeni

```
calibrate.py / calibrate_improved.py   Kalibrasyon (fotoğraf toplama, hesaplama, kötü kareleri eleme, önce/sonra)
deney_foto_sayisi.py                   Deney 1: kaç fotoğraf yeterli (test seti ile)
duzluk_testi.py                        Deney 2: kalibrasyon çizgileri gerçekten düzleştiriyor mu
qr_olustur.py                          QR kodunu üretir ve A4'e yerleştirir (300 DPI, 10 cm hedefi)
qr_pose.py                             QR'ı bulur, solvePnP ile mesafe, yön ve duruş açısı hesaplar
olcum_kaydet.py / olcum_tablosu.csv    30 karelik mesafe ölçümü ve kayıtları
hsv_ayarla.py / hsv_ayar.json          Bandın HSV eşiklerini kendi ortamımda ölçme aracı ve sonucu
lane_tracker.py                        Şerit takibi, sapma ölçümü
serit_olcum.py                         Işık bonusu için sabit/adaptif karşılaştırma ölçümü
agv_karar.py / agv_demo.py             Komut simülasyonu ve hepsini birleştiren demo
calibration.npz                        QR ölçümlerinde ve demoda kullanılan kalibrasyon (bkz. bölüm 3 notu)
calibration_*.npz, calibration_report_*.txt, deney_*.csv   Üç kalibrasyonun sonuçları ve deney verileri
DENEME_GUNLUGU.md                      Denemelerim, hatalarım ve öğrendiklerim
media/                                 Görseller ve demo videosu
serit_olcum.csv                        Işık bonusu ölçüm kayıtları
```

---

## 3. Kamera kalibrasyonu

**Yöntem:** OpenCV `calibrateCamera`, 1280x720. Tahta BoofCV A4 deseni: 9x6 **kare** = **8x5 iç köşe** (OpenCV kare değil iç köşe sayar). Her fotoğrafın yeniden izdüşüm hatası ayrı hesaplanır, 1 pikseli geçenler elenir (hiçbir fotoğraf elenmedi). Önce tabletten, sonra basılı kâğıttan kalibrasyon yaptım ve karşılaştırdım.

| Kalibrasyon | Fotoğraf | Kare kenarı | Ort. hata | fx / fy | cx / cy | k1 / k2 / k3 |
|---|---|---|---|---|---|---|
| Kâğıt, tam model (`calibration_kagit_tam.npz`) | 39 | 30,1 mm | 0,403 px | 913,80 / 910,24 | 631,3 / 375,3 | -0,186 / 0,570 / -0,611 |
| Kâğıt, k3 sabit (`calibration.npz`) | 39 | 30,1 mm | 0,450 px | 915,83 / 912,52 | 632,7 / 376,4 | -0,114 / 0,174 / 0 |
| Tablet, tam model (`calibration_tablet_tam.npz`) | 25 | 19,7 mm | 0,221 px | 933,41 / 933,39 | 641,9 / 390,2 | -0,240 / 0,864 / -1,048 |
| Tablet, k3 sabit (`calibration_tablet_fixk3.npz`) | 25 | 19,7 mm | 0,283 px | 899,17 / 899,73 | 648,4 / 394,2 | -0,131 / 0,181 / 0 |

> **Not (hangi dosya kullanıldı):** QR ölçümleri ve demo `calibration.npz` ile yapıldı; bu dosya **kâğıt, k3 sabit** modeldir. Deneylerim (aşağıda) tam modelin daha iyi olduğunu gösterdi.Tam modeli kullanmak için `calibration_kagit_tam.npz` dosyasını `calibration.npz` adıyla kopyalamak yeterlidir.

### Deney 1: Kaç fotoğraf yeterli? (`deney_foto_sayisi.py`)

Fotoğrafların 5'i kalibrasyona hiç katılmadan test seti olarak ayrıldı. Kalanlardan N fotoğrafla, her N için 5 farklı rastgele seçimle kalibre edip test hatasına ve `fx`'in standart sapmasına baktım (kâğıt verisi, 39 fotoğraf):

| N | Test hatası, tam model | Test hatası, k3 sabit | fx std, tam | fx std, k3 sabit |
|---:|---:|---:|---:|---:|
| 6 | 0,379 | 0,481 | 11,1 | 7,4 |
| 8 | 0,374 | 0,441 | 16,7 | 21,2 |
| 10 | 0,366 | 0,425 | 8,2 | 3,3 |
| 12 | 0,356 | 0,409 | 8,5 | 8,8 |
| 15 | 0,358 | 0,413 | 4,0 | 5,3 |
| 20 | 0,357 | 0,410 | 2,7 | 3,7 |
| 25 | 0,352 | 0,402 | 2,9 | 3,7 |
| 30 | 0,350 | 0,402 | 1,2 | 1,1 |

- Tam model her N'de k3 sabit modelden daha düşük test hatası verdi (yaklaşık 0,05 px). Tabletteki deneyde de aynı yön çıktı (tam ~0,20, k3 sabit ~0,24).
- `fx`'in fotoğraf seçimine duyarlılığı N=15 ve üstünde 1-5 piksele iniyor. Yaklaşık 15-20 fotoğraf yeterli görünüyor.
- **Sınırlar:** Test seti yalnızca 5 fotoğraf. N=30 (havuz 34) için seçimler birbirine çok benzediğinden `fx std` doğal olarak küçülüyor, bu satıra fazla güvenmemek gerekir.
- **Beklemediğim sonuç:** Tablette `k3` büyük (-1,05) ve `cy` merkezden 30 px kayıktı, aşırı uyum yaptığını düşünmüştüm ve k3'ü sabitleyen modelin daha iyi olacağını tahmin etmiştim. Ölçümler tersini gösterdi.

### Deney 2: Çizgi düzlüğü testi (`duzluk_testi.py`)

Gerçekte satranç tahtasının köşe sıraları düz çizgidir. Lens bozulması bunları hafifçe kıvırır. Her sıraya en iyi doğruyu uydurup köşelerin doğrudan ortalama sapmasını (piksel) ham ve düzeltilmiş halde ölçtüm. Kalibrasyonun **görmediği** fotoğraflarla da çapraz test yaptım:

| Test fotoğrafları | Ham | Kâğıt tam | Tablet tam | Tablet k3 sabit |
|---|---:|---:|---:|---:|
| Kâğıt fotoğrafları (39) | 0,220 px | 0,158 (%28,4, 33/39) | 0,163 (%25,7, 31/39) | 0,198 (%9,9, 26/39) |
| Tablet fotoğrafları (25) | 0,155 px | 0,126 (%18,8, 23/25) | 0,125 (%19,5, 23/25) | 0,133 (%14,2, 22/25) |

- Üç kalibrasyon da çizgileri düzleştiriyor (%10-28). Hiçbiri sapmayı sıfırlamıyor, kalan 0,13-0,20 px muhtemelen köşe tespit gürültüsü (bu bir tahmin).
- Kâğıt ve tablet tam modeli birbirine neredeyse eşit çıktı (fark köşe tespit gürültüsü içinde), birinin diğerinden iyi olduğunu söyleyemem. k3 sabit model iki testte de en zayıf.
- Bu test `fx`'i (odak uzaklığını) sınamaz, yalnızca bozulma katsayılarını sınar. Test `calibration.npz` (k3 sabit kâğıt) üzerinde ayrıca çalıştırılmadı.
- Önce/sonra görselinde (`media/`) fark gözle zor seçiliyor: bu kameranın bozulması küçük, düzeltme esas olarak görüntünün uç köşelerinde belirgin.

---

## 4. QR kodu: mesafe ve açı

**Yöntem (`qr_pose.py`):** `QRCodeDetectorAruco` (OpenCV'de varsa, yoksa klasik dedektör) ile 4 köşe bulunur, köşeler QR merkezine göre açıyla sıralanır, `solvePnP` (`SOLVEPNP_ITERATIVE`) ile konum bulunur. Çıktılar:
- **Derinlik Z:** QR'ın kameraya dik uzaklığı. **Mesafe:** kamera merkezinden QR merkezine doğrusal uzaklık.
- **Yön açısı:** QR'a bakış yönü (+ = QR sağda). **Duruş (yaw):** QR düzleminin dönüklüğü (+ = QR'ın yüzü kameranın sağına bakıyor). **Eğim (pitch).**
- **Köşe hatası:** Bulunan konumdan köşeleri geri izdüşürüp gerçek köşelerle farkı. 3 pikseli geçerse sonuç "güvenilmez" işaretlenir.

**Mesafe ölçümü** (`olcum_kaydet.py`, kalibrasyon: `calibration.npz`). Her mesafede 30 ardışık kare.

| Gerçek Mesafe | n | Derinlik Z (ort ± std) | Doğrusal Mesafe (ort ± std) | Hata (Z) | Yan kayma | Köşe hatası |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **34.0 cm** | 30 | 34.94 ± 0.033 cm | 35.15 ± 0.034 cm | +0.94 cm (%+2.77) | +3.1 cm | 0.69 px |
| **53.0 cm** | 30 | 53.78 ± 0.116 cm | 54.80 ± 0.116 cm | +0.78 cm (%+1.47) | +5.7 cm | 0.88 px |
| **100.0 cm** | 30 | 102.93 ± 0.772 cm | 104.90 ± 0.782 cm | +2.93 cm (%+2.93) | +0.5 cm | 0.52 px |

**Değerlendirme**
- Üç mesafede ortalama mutlak hata **%2,39**, en büyük **%2,93**.
- Üç hata da **pozitif**: program mesafeyi olduğundan büyük buluyor (sistematik sapma).
- Standart sapma küçük (0,03-0,77 cm) ama bu, QR yerinden oynamadan ardışık karelerin gürültüsüdür. QR'ı yeniden yerleştirip tekrarlamadım, bu yüzden gerçek tekrarlanabilirliği ölçmüş sayılmam.
- **Sapmanın kaynağı doğrulanmadı.** Olası açıklamalar:
  1. **QR boyutu (en olası).** `Z`, varsayılan QR boyutuyla doğru orantılıdır. Üç ölçümde (gerçek / ölçülen) oranının ortalaması 0,977, yani QR 96 mm yerine ~93,8 mm olsaydı sapma yok olurdu. Daha önce 93 mm de ölçmüştüm. Siyah dış kenarı yeniden ölçmek gerekir.
  2. `fx` belirsizliği: kalibrasyonlar arası fark ±%2. Ölçümlere uymak için gereken `fx` (~894) kalibrasyonların hepsinden küçük (899-933), bu yüzden daha az olası.
  3. Cetvel okuma ve hizalama hatası (±0,5 cm civarı).
- Yan kayma: QR görüntü merkezinden 0,5-5,7 cm kayıktı, bu yüzden Z ile doğrusal mesafe birbirinden farklı.


---

## 5. Renkli şerit takibi ve ışık bonusu

**Yöntem (`lane_tracker.py`):**
1. Görüntünün alt %50'si (`ROI_TOP_RATIO = 0.50`) işlenir. Bu hem işlem yükünü yarıya indirir hem arka plan nesnelerinden gelen yanlış tespitleri azaltması beklenir (ayrıca ölçmedim).
2. Gauss bulanıklığı, HSV'ye çevirme, `inRange` ile maske, morfolojik açma ve kapama.
3. En büyük kontur seçilir, ağırlık merkezi (`cv2.moments`) bulunur. Sapma, kalibrasyondaki optik merkez `cx` ile karşılaştırılır (piksel, normalize -1..+1 ve şeridin eğimi).

**Eşikler tahmin değil, kendi ortamımda ölçüldü** (`hsv_ayarla.py` ile bandın üstüne tıklayarak, sonuç `hsv_ayar.json`): sarı bant H 9-23, S ≥ 101, V ≥ 101; mavi bant H 109-121, S ≥ 103, V ≥ 22. Doygunluk alt sınırı, soluk (bej, ahşap) yüzeylerin maskeye girmesini zorlaştırır.

**Bonus: ışık değişimi.** Lamba kapanınca sabit eşik bandı kaybedebilir. Önlem (`b` tuşu):
- Görüntünün yalnızca parlaklık kanalına CLAHE uygulanır (LAB uzayında L). Renk kanalları değişmez, ama HSV'ye dönünce S ve V yine de kayabilir.
- `V` alt sınırı ortamın medyan parlaklığına göre gevşer (`v_min = clip(0.45 × medyan_V, 35, 110)`). **Ölçtüğüm `S` alt sınırı korunur**: loş ışıkta `S`'yi de düşürmek bej yüzeyleri şerit sanmaya yol açabiliyor (sentetik testte gördüm).

**Ölçüm** (`serit_olcum.py`, bant ve kamera sabit, her satır 90 kare). "Doğru %", şeridin beklenen yerden ±40 px içinde bulunduğu karelerin oranıdır:
Kaydedildi: bulundu %100.0 | doğru %100.0 | offset ort. -18.7 px (std 0.5) | ortam V 129
(venv) PS C:\agv-kamera-odevi> python serit_olcum.py ozet
ortam          yontem   ortam_V  bulundu_%  dogru_%  offset_ort    std
isik_acik      adaptif      123      100.0    100.0       -19.2    0.6
isik_acik      sabit        125      100.0    100.0       -24.2    0.6
isik_kapali    adaptif      129      100.0    100.0       -18.7    0.5
isik_kapali    sabit        126      100.0    100.0       -18.7    0.6

---

## 6. Komut simülasyonu (`agv_karar.py`)

Şerit sapması ve QR derinliği, bir **simülasyon** olarak ekrana komut yazan kurallara bağlanır. Gerçek motor sürücüsüne bağlı **değildir**.

| Girdi | Komut |
|---|---|
| Sapma > +30 px | `KOMUT: SAGA DON` |
| Sapma < -30 px | `KOMUT: SOLA DON` |
| \|Sapma\| ≤ 30 px | `KOMUT: DUZ ILERLE` |
| Şerit bulunamadı | `KOMUT: SERIT YOK - DUR` (güvenlik için ekledim) |
| QR derinliği < 25 cm | `DURUM: PALETE YAKLASILDI - YAVASLA / DUR` |

- **Titremeyi önlemek için:** yeni komutun üst üste 3 kare gelmesi gerekir; yaklaşma uyarısı 25 cm'de açılır, 28 cm'nin üstüne çıkınca kapanır (histerezis).
- 30 px, görüntü genişliğinin %2,3'üdür. Bu değeri ve 25 cm'yi ben seçtim, deneysel bir gerekçesi yok.
- Kurallar `python agv_karar.py` ile birim testten geçer.

---


