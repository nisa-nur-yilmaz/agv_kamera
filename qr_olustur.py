import cv2
import numpy as np

icerik = "YZT - MERGEN PARS - PALET 1"
encoder = cv2.QRCodeEncoder.create()
qr = encoder.encode(icerik)

if len(qr.shape) == 3:
    qr = cv2.cvtColor(qr, cv2.COLOR_BGR2GRAY)

#siyah dış kenarların kalması için kırpma
ys, xs = np.where(qr < 128)
qr_siyah_kare = qr[ys.min():ys.max() + 1, xs.min():xs.max() + 1]

# 100 mm / 25.4 mm * 300 DPI = 1181 piksel
boyut_px = 1181
qr_10cm = cv2.resize(qr_siyah_kare, (boyut_px, boyut_px), interpolation=cv2.INTER_NEAREST)

a4_sayfa = np.full((3508, 2480), 255, dtype=np.uint8)
y_bas = (3508 - boyut_px) // 2
x_bas = (2480 - boyut_px) // 2
a4_sayfa[y_bas:y_bas + boyut_px, x_bas:x_bas + boyut_px] = qr_10cm

cv2.imwrite("qr_palet_10cm.png", a4_sayfa)

#doğrulama testi
test_goruntu = cv2.resize(a4_sayfa, (0, 0), fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
detector = cv2.QRCodeDetector()
okunan_metin, _, _ = detector.detectAndDecode(test_goruntu)

print("Olusturuldu: qr_palet_10cm.png (Siyah kare tam 10.0 cm x 10.0 cm)")
print("Okuma testi sonucu:", okunan_metin)