Deneme Günlüğü

Ödevi yaparken neler yaptığımı ve ne sonuç aldığımı sırayla yazdım. Ayrıntılı sonuçlar için README'ye, ham veriler için olcum_tablosu.csv, serit_olcum.csv ve sonuclar/ klasörüne bakılabilir.

Ortam: Lenovo laptop, dahili kamera, 1280x720. Python 3.13.5, OpenCV 5.1.0, Windows(cmd).

13 Aralık: Kurulum ve kamera kalibrasyonu

Kurulum. Proje klasörünü açtım, sanal ortam (venv) kurdum, opencv-python ve numpy yükledim. PowerShell betik çalıştırmayı engellediği için Set-ExecutionPolicy ile izin verdim. test_camera.py ile kameranın 1280x720 açıldığını doğruladım.

Tahta. Kalibrasyon için BoofCV A4 desenini kullandım. Desen 9x6 kare, OpenCV iç köşe sayısı istediği için 8x5 yazdım.

Tabletle kalibrasyon. Önce tahtayı tabletten gösterdim. Ekranda cetvelle ölçtüm: 6 kare 118 mm, 9 kare 178 mm, ortalama kare kenarı 19,7 mm. 25 fotoğraf çektim. OpenCV 5.1.0'da cv2.norm tür hatası verdiği için yeniden izdüşüm hatasını numpy ile hesapladım.

Tam model: ortalama hata 0,221 px, fx = 933,4, k3 = -1,05.
k3 sabit model: ortalama hata 0,283 px, fx = 899,2.

Önce/sonra görseli. Ham ve düzeltilmiş görüntüyü yan yana gösteren ve ızgara çizen bir mod ekledim (calibrate_improved.py undistort).

Deney 1, tablet verisi. 5 fotoğrafı test seti olarak ayırdım, kalanlardan N fotoğrafla kalibre edip test hatasına baktım. Tam modelin test hatası yaklaşık 0,20 px, k3 sabit modelin yaklaşık 0,24 px çıktı.

Basılı kâğıtla kalibrasyon. Tahtayı yazdırdım, kare kenarını cetvelle ölçtüm (30,1 mm) ve 39 fotoğraf çektim.

Tam model: hata 0,403 px, fx = 913,8.
k3 sabit model: hata 0,450 px, fx = 915,8.

Deney 1, kâğıt verisi. Aynı deneyi kâğıt fotoğraflarıyla tekrarladım. Tam modelin test hatası yaklaşık 0,35 px, k3 sabit modelin yaklaşık 0,40 px çıktı. fx'in fotoğraf seçimine duyarlılığı N=15'ten sonra 1-5 piksele indi.

Deney 2, çizgi düzlüğü testi. Satranç tahtası köşe sıralarına doğru uydurup ham ve düzeltilmiş köşelerin sapmasını ölçtüm, kalibrasyonların kendi fotoğrafları dışındaki fotoğraflarla da denedim. Üç kalibrasyon da çizgileri %10-28 düzleştirdi.

Dosyalar. Üç kalibrasyonu ayrı .npz dosyalarına ve raporlara kaydettim. QR ölçümleri ve demo için calibration.npz (kâğıt, k3 sabit) kullandım.

13-14 Aralık: QR kodu ve mesafe ölçümü

QR üretimi. qr_olustur.py ile "YZT - MERGEN PARS - PALET 1" metnini 300 DPI'da A4'e yerleştirdim. Çıktı hedeften küçük baskılandı, siyah dış kenarı cetvelle ölçtüm: 96 mm (başka bir ölçümde 93 mm okumuştum). qr_pose.py içinde QR_BOYUT_MM = 96.0 kullandım.

Konum hesabı. qr_pose.py QR'ın 4 köşesini bulup solvePnP ile derinlik (Z), doğrusal mesafe, yön açısı, duruş (yaw) ve eğim (pitch) hesaplıyor. Köşeleri geri izdüşürüp köşe hatasını da gösteriyor.

Mesafe ölçümü. olcum_kaydet.py ile 34, 53 ve 100 cm'de 30'ar kare kaydettim.

Gerçek mesafe	Z (ort ± std)	Hata
34 cm	34,94 ± 0,033 cm	+0,94 cm (%2,77)
53 cm	53,78 ± 0,116 cm	+0,78 cm (%1,47)
100 cm	102,93 ± 0,772 cm	+2,93 cm (%2,93)

Ortalama mutlak hata %2,39 oldu. 100 cm'de QR görüntü merkezinden 0,5 cm, 53 cm'de 5,7 cm kayıktı, bu yüzden Z ile doğrusal mesafe farklı çıktı.

İkinci ölçüm seti. 33,3 / 41,1 / 58,8 cm'de aynı ölçümü hem kâğıt hem tablet kalibrasyonuyla aldım. Kâğıt kalibrasyonunda Z hatası 0,0 / 0,0 / +1,5 cm, tablet kalibrasyonunda +0,8 / +0,6 / +2,6 cm çıktı. Tabletin fx'i kâğıttan yaklaşık %2 büyük olduğundan tablet kalibrasyonu mesafeyi daha büyük buldu.

14 Aralık: Renkli şerit takibi ve karar kuralları

HSV eşikleri. hsv_ayarla.py ile bandın üstüne tıklayıp eşikleri kendi ortamımda ölçtüm, sonucu hsv_ayar.json dosyasına kaydettim. Sarı bant: H 9-23, S ≥ 101, V ≥ 101.

Şerit takibi. lane_tracker.py: görüntünün alt yarısını alıyor, Gauss bulanıklığı uyguluyor, HSV'ye çevirip inRange ile maske çıkarıyor, morfolojik açma ve kapama yapıyor, en büyük konturun ağırlık merkezini (cv2.moments) buluyor. Sapmayı kalibrasyondaki optik merkez cx ile karşılaştırıyor.

Karar kuralları. agv_karar.py: sapma 30 pikseli geçerse sağa/sola dön, değilse düz ilerle, şerit yoksa dur; QR derinliği 25 cm'nin altına inince yaklaşma uyarısı. Komutun değişmesi için aynı komutun üst üste 3 kare gelmesini şart koştum. Yaklaşma uyarısı 25 cm'de açılıyor, 28 cm'nin üstüne çıkınca kapanıyor. Kuralları birim testlerle denedim.

15 Aralık: Demo

Demo. agv_demo.py şerit takibini, QR konumunu ve komutları tek ekranda birleştiriyor. Kodu gözden geçirirken QR aramasının, şerit çizgileri çizilmiş görüntüde yapıldığını gördüm. Gri dönüşümü çizimlerden önceye aldım. Demoyu kaydedip agv_demo_06.mp4 olarak repoya ekledim.

Mavi şerit. Mavi bant sarıya göre daha kötü okunduğu için hsv_ayarla.py ile eşikleri yeniden ölçtüm ve maskeyi lane_tracker.py içinde izleyerek kontrol ettim.

Işık değişimi bonusu. Görüntünün parlaklık kanalına CLAHE uyguladım ve V alt sınırını ortamın medyan parlaklığına göre gevşettim (b tuşu). serit_olcum.py ile sabit ve adaptif yöntemi açık ve kısılmış ışıkta 90'ar karelik ölçümlerle karşılaştırdım.

Genel:
Mesafe fx ile orantılı: iki kalibrasyon arasındaki %2'lik fx farkı mesafe ölçümüne aynı oranda yansıdı.
Kalibrasyon hatasına tek başına bakmak yetmedi. Tablette hata en düşük olan model (tam model) deneylerde de daha iyi çıktı, ama bunu görmek için test setiyle ayrıca denemem gerekti.
Bu kamerada lens bozulması küçük, düzeltme en çok görüntünün köşelerinde etkili.
HSV'de renk tonu ışıktan daha az etkileniyor, ama S ve V eşiklerini ortama göre ayrı ölçmem gerekti.
