# Deneme Günlüğü

Bu dosya, ödevi yaparken **ne denediğimi, nerede takıldığımı ve nasıl çözdüğümü** kayıt altında tutmak için.
Her çalışma oturumunda en az bir girdi yazıyorum. Hataları saklamıyorum, çünkü en çok bunlardan öğreniyorum.

## Girdi şablonu

```
### [Tarih Saat] Kısa başlık
- **Ne yapmaya çalıştım:**
- **Ne oldu:**
- **Neden oldu (sebep):**
- **Ne yaptım:**
- **Sonuç:**
- **Ne öğrendim:**
```

---

## Genel bilgiler

- Bilgisayar / kamera: Lenovo laptop, dahili kamera
- Çözünürlük: 1280x720 (test_camera.py ile doğruladım)
- Python sürümü: 3.13.5
- OpenCV sürümü: 5.1.0 (pip ile kurulumda gelen sürüm)
- NumPy sürümü: (terminalde `pip show numpy` yaz, Version satırını buraya yaz)
- Proje klasörü: C:\agv-kamera-odevi
- Kalibrasyon tahtası: BoofCV A4 deseni, 9x6 kare = 8x5 iç köşe, PDF'e göre kare 3,0 cm. Tabletten gösterdim, ekranda ölçtüğüm kare 19,7 mm.

---

## Görev 1: Kamera kalibrasyonu

### [12 Aralık] Klasör yeri ve sanal ortam kurulumu
- **Ne yapmaya çalıştım:** Projeyi ve Python ortamını kurmak
- **Ne oldu:** Python 3.13.5 çıktı. Klasörü masaüstü yerine C:\agv-kamera-odevi altında oluşturdum. VS Code'da "Python: Select Interpreter" komutu ilk başta çıkmadı. PowerShell'de venv'i etkinleştirirken terminalde Set-ExecutionPolicy komutu çalıştı (terminal kaydında görünüyor).
- **Neden oldu (sebep):** Python eklentisi, bir .py dosyası açılmadan etkinleşmemiş olabilir (kesin değil). PowerShell varsayılan olarak betik çalıştırmayı kısıtlıyor.
- **Ne yaptım:** venv oluşturdum, etkinleştirdim, opencv-python ve numpy kurdum. Python dosyalarını klasöre ekledikten sonra yorumlayıcı seçimi tamamlandı.
- **Sonuç:** Terminalde (venv) görünüyor, kodlar çalışıyor.
- **Ne öğrendim:** Klasörü Türkçe karakter ve OneDrive içermeyen bir yola koymak (C:\agv-kamera-odevi), OpenCV'nin dosya yollarında çıkabilecek sorunları baştan önlüyor.

### [12 Aralık] test_camera.py ilk çalıştırma
- **Ne yapmaya çalıştım:** Kameranın açıldığını ve çözünürlüğünü test etmek
- **Ne oldu:** İlk çalıştırmada "can't open file ... No such file or directory" hatası aldım. Dosyayı düzeltip tekrar çalıştırınca terminalde 1280.0 720.0 yazdı ve kamera açıldı.
- **Neden oldu (sebep):** test_camera.py dosyası terminalin bulunduğu klasörde (C:\agv-kamera-odevi) yoktu, henüz oluşturmamıştım ya da yanlış yerde oluşturmuştum.
- **Ne yaptım:** Dosyayı doğrudan agv-kamera-odevi klasörüne, venv klasörüyle aynı hizada oluşturdum.
- **Sonuç:** Kamera 1280x720 çözünürlükte çalışıyor.
- **Ne öğrendim:** Python dosyası, terminalin açık olduğu klasörde olmalı. venv klasörünün içine dosya konulmuyor.

### [12 Aralık] Satranç tahtası: kare sayısı ve iç köşe sayısı
- **Ne yapmaya çalıştım:** İndirdiğim tahta PDF'ini koda tanıtmak
- **Ne oldu:** Dosya adında "9x6" yazıyordu, ama OpenCV 9x6 iç köşe bekliyordu. PDF'i açıp kareleri saydığımda yatayda 6, dikeyde 9 kare vardı.
- **Neden oldu (sebep):** BoofCV kare sayısını, OpenCV ise karelerin birleştiği iç köşe sayısını esas alıyor. İç köşe sayısı kare sayısından birer eksik.
- **Ne yaptım:** Koddaki COLS=8, ROWS=5 olarak ayarladım.
- **Sonuç:** Kodda köşeler bulundu, 25 fotoğrafın hepsinde tahta tespit edildi.
- **Ne öğrendim:** "Satranç tahtası boyutu" iki farklı şekilde tanımlanabiliyor. Hangisini kullandığımı kontrol etmek gerek.

### [12-13 Aralık] Tabletle kalibrasyon hazırlığı
- **Ne yapmaya çalıştım:** Satranç tahtasıyla kalibrasyon yapmak
- **Ne oldu:** Yazıcıya erişimim yoktu, tahtayı tabletin ekranından gösterdim.
- **Neden oldu (sebep):** Kağıt çıktısı alamadım.
- **Ne yaptım:** Tahtanın yatayda 6 karelik genişliğini cetvelle ölçtüm: 118 mm, yani 118/6 = 19,67 mm. Dikeyde 9 kareyi ölçtüm: 178 mm, yani 178/9 = 19,78 mm. İki ölçüm birbirine yakın çıktı, ortalamayı 19,7 mm aldım ve kodda SQUARE_MM=19.7 yaptım.
- **Sonuç:** Kare boyutu 19,7 mm olarak girildi.
- **Ne öğrendim:** Ekranda gösterilen kare boyutu PDF'deki 30 mm'den farklı, gerçek boyutu ölçmek gerekiyor. Tek kare yerine birkaç kareyi birlikte ölçüp bölmek daha doğru.

### [13 Aralık] 25 kalibrasyon fotoğrafı
- **Ne yapmaya çalıştım:** Kalibrasyon için fotoğraf toplamak
- **Ne oldu:** calibrate_improved.py capture ile 25 fotoğraf kaydettim (img_00 - img_24). Çözünürlük doğrulaması 1280x720 olarak geçti.
- **Neden oldu (sebep):** Hedefim en az 20 fotoğraftı.
- **Ne yaptım:** Tableti sabit tutup kamerayı farklı mesafe ve açılara getirerek fotoğraf çektim.
- **Sonuç:** 25 fotoğraf toplandı.
- **Ne öğrendim:** Tablet küçük olduğu için tahta görüntünün küçük bir kısmını kaplıyor. Kenarları yeterince kapsamak zor olabilir (sonradan önem kazandı).

### [13 Aralık] OpenCV 5.1.0 ile cv2.norm hatası
- **Ne yapmaya çalıştım:** Kalibrasyonu hesaplamak (python calibrate_improved.py calibrate)
- **Ne oldu:** "Input type mismatch (expected: _src1.type() == _src2.type())" hatası aldım, hata cv2.norm satırında çıktı.
- **Neden oldu (sebep):** Kullandığım OpenCV 5.1.0 sürümünde cv2.norm tür kontrolü eski sürümlere göre daha katı. İki dizinin türü uyuşmuyordu (tek kanallı ve iki kanallı).
- **Ne yaptım:** Hata hesabını cv2.norm yerine numpy ile yaptıran düzeltilmiş dosyaları klasöre koydum.
- **Sonuç:** Düzeltilmiş kodla kalibrasyon hatasız tamamlandı.
- **Ne öğrendim:** OpenCV'nin ana sürümleri arasında davranış farkı olabiliyor. Hata mesajındaki tür bilgisini (CV_32FC1, CV_32FC2) okuyarak sorunu anlayabiliyorum.

### [13 Aralık] İlk kalibrasyon sonucu (tam model)
- **Ne yapmaya çalıştım:** 25 fotoğrafla kamera matrisini ve bozulma katsayılarını bulmak
- **Ne oldu:** Ortalama yeniden izdüşüm hatası 0,221 px, OpenCV RMS 0,232. En yüksek hata img_22'de (0,42 px). Hiçbir fotoğraf 1 pikseli geçmedi, hiçbiri elenmedi. fx=933,41, fy=933,39, cx=641,91, cy=390,15. k1=-0,240, k2=0,864, k3=-1,048.
- **Neden oldu (sebep):** -
- **Ne yaptım:** Sonuçları inceledim. cy görüntü merkezinden (360) yaklaşık 30 piksel kaymıştı, k3 de büyüktü, bu bana şüpheli geldi.
- **Sonuç:** fx ve fy birbirine çok yakın çıktı (pikseller kare). cy ve k3 şüpheli.
- **Ne öğrendim:** Düşük hata kalibrasyonun iyi olduğunu tek başına kanıtlamıyor.

### [13 Aralık] Önce/sonra görseli
- **Ne yapmaya çalıştım:** Kalibrasyonun görüntüyü düzeltip düzeltmediğini gözle kontrol etmek
- **Ne oldu:** İlk denemede (tam model, ızgarasız) cetvelin düzeltilmiş tarafta daha bombeli göründüğünü düşündüm. Sonra g tuşuyla ızgara ekledim. Izgaralı görüntüleri k3 sabit (fixk3) kalibrasyonla aldım, kitap, defter, cetvel ve kapı kasasında iki taraf arasında belirgin fark göremedim. Kapı kasasının eğik görünmesi kameranın açısından kaynaklanan perspektifti, lens bozulması değildi.
- **Neden oldu (sebep):** İki durumu (tam model, fixk3) aynı koşulda karşılaştırmadım, bu yüzden "bombeli" izlenimimi kesin sayamam. Sağ görüntünün kırpılıp yakınlaştırılması da nesnelerin iki tarafta farklı yerde durmasına yol açıyor.
- **Ne yaptım:** Gözle karşılaştırmanın yanıltıcı olabileceğini görüp sayısal bir test (test seti deneyi) yapmaya karar verdim.
- **Sonuç:** Gözle kesin bir fark ayırt edemedim.
- **Ne öğrendim:** Perspektif ile lens bozulması farklı şeyler. Gözle yapılan kontrol yanıltıcı olabiliyor, sayıyla desteklemek gerek.

### [13 Aralık] Tam model ve fixk3 (k3 sabit) karşılaştırması
- **Ne yapmaya çalıştım:** k3 katsayısını sıfıra sabitleyen sade modelin daha güvenilir olup olmadığına bakmak
- **Ne oldu:** fixk3 ile ortalama hata 0,283 px, fx=899,17, fy=899,73, cx=648,41, cy=394,18, k1=-0,131, k2=0,181. Tam modelde hata 0,221 px, fx=933,4 idi. İki model arasında fx farkı yaklaşık %3,7.
- **Neden oldu (sebep):** fixk3'ün parametresi az olduğu için aynı fotoğraflarda hata biraz yükseldi, bu beklenen bir şey.
- **Ne yaptım:** İki modeli de test seti deneyiyle karşılaştırdım (bir sonraki girdi).
- **Sonuç:** fx farkı QR'da mesafe belirsizliği yaratacak (mesafe fx ile orantılı).
- **Ne öğrendim:** Hata değerine bakarak modeli seçmek yeterli değil. fx farkı doğrudan ölçeceğim mesafeye yansıyor.

### [13 Aralık] Deney 1: Kaç fotoğraf yeterli? (test seti)
- **Ne yapmaya çalıştım:** Kalibrasyon için kaç fotoğrafın yeterli olduğunu ve iki modelin kararlılığını ölçmek
- **Ne oldu:** 25 fotoğraftan 5'ini test seti ayırdım, kalan 20'den N=6,8,10,12,15,20 fotoğrafla her N için 5 farklı rastgele seçimle kalibre ettim.
  - Tam model: test hatası N=6'dan itibaren ~0,20 px'te sabit kaldı (0,198 - 0,205). fx'in standart sapması N=6'da 26,8 px, N>=8'de 4-7 px.
  - fixk3: test hatası ~0,23 - 0,25 px, fx standart sapması N=6'da 33,8, N=8'de 24,9, N=12-15'te 11,6 - 13,6 px.
  - İkisinde de N=20'de fx_std 0 çıktı, çünkü havuzda tam 20 fotoğraf var ve her deneme aynı kümeyi seçiyor. Bu anlamlı bir sonuç değil.
- **Neden oldu (sebep):** Tam model, fixk3'e göre hem daha düşük test hatası hem daha kararlı fx verdi. Bilmediğim kısım: fixk3'ün neden daha kötü çıktığı. Olası sebep, lensin gerçek bozulmasının k3'e ihtiyaç duyması.
- **Ne yaptım:** İlk tahminimi (k3 büyük, cy kayık, aşırı uyum var, fixk3 daha iyi olur) verilere göre yanlış buldum ve yazdım.
- **Sonuç:** Tablette tam model daha iyi. En az 8 fotoğrafla fx kararlı hale geliyor. Test fotoğrafları da tabletten geldiği için kenar kapsamı eksikliği bu deneyle yakalanamıyor.
- **Ne öğrendim:** Basit görünen modeli seçmek her zaman daha güvenilir demek değil, varsayımı ölçerek sınamak lazım. fx'in kararlılığı (fx_std) hata değerinden daha bilgilendirici olabiliyor. Fotoğraf seçimi fx'i ~5 px oynatırken model seçimi ~34 px oynatıyor.

### [Yarın] Kağıt tahtayla kalibrasyon (yapılacak)
- Tahtayı yazdırıp sert kartona yapıştıracağım, kare boyutunu cetvelle ölçeceğim.
- calib_images klasörünü calib_images_tablet olarak yeniden adlandıracağım, eski sonuçları da (calibration_tablet_tam.npz, calibration_tablet_fixk3.npz) saklayacağım.
- Tam modelle kalibre edip deneyi tekrarlayacağım ve üç sonucu karşılaştıracağım: tablet tam, tablet fixk3, kağıt.
- QR adımında fx'i bilinen boyuttaki QR ve metreyle ölçülen mesafeyle ayrıca doğrulayacağım.

---

## Görev 2: QR okuma ve konum

(Bu bölüm QR aşamasına gelince doldurulacak.)

---

## Görev 3: Renkli şerit

(Bu bölüm şerit aşamasına gelince doldurulacak.)

---

## Bonus: Işık değişimi

(İstersen yapıldığında doldurulacak.)

---

## Savunma notları

Sözlü savunmada sorulabilecek soruları ve kendi cümlelerimle cevaplarımı buraya yazıyorum.

- **Soru:** Kamera kalibrasyonu neden gerekli? Yapmasaydık ne olurdu?
  **Cevabım:**
- **Soru:** Kamera matrisi ne anlatıyor? fx, fy, cx, cy ne demek?
  **Cevabım:**
- **Soru:** Bozulma katsayıları ne işe yarıyor?
  **Cevabım:**
- **Soru:** Kare sayısı ile iç köşe sayısı farkı nedir? Bu tahtada neden 8x5?
  **Cevabım:**
- **Soru:** Kare boyutunu (mm) neden bilmek zorundayız? Yanlış girseydim ne değişirdi?
  **Cevabım:**
- **Soru:** Yeniden izdüşüm hatası (piksel) ne demek? Senin değerin kaç, bu iyi mi?
  **Cevabım:**
- **Soru:** Test seti deneyinde ne gördün? Tam model ve fixk3 arasında hangisi daha iyiydi ve bunu nasıl anladın?
  **Cevabım:**
- **Soru:** İlk tahminin yanlış çıktı, bunu nasıl fark ettin?
  **Cevabım:**
