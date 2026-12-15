"""
Kamera kalibrasyonu (satranç tahtası ile).

Kullanım:
    python calibrate.py capture    -> kameradan fotoğraf topla (SPACE ile kaydet, q ile çık)
    python calibrate.py calibrate  -> toplanan fotoğraflardan kalibrasyonu hesapla

Sonuç: calibration.npz (kamera matrisi + bozulma katsayıları)
"""
import glob
import os
import sys

import cv2
import numpy as np

# ---- AYARLAR (kendi tahtana göre değiştir) ----
COLS = 8            # BoofCV A4 tahtası: 9x6 KARE = 8x5 İÇ KÖŞE (OpenCV iç köşe sayar)
ROWS = 5            # iç köşe sayısı (dikey)
SQUARE_MM = 30.1   # basılı bir karenin kenarı (mm) -> baskıdan sonra cetvelle ölç!
WIDTH, HEIGHT = 1280, 720   # kalibrasyon ve sonraki kodlarda AYNI çözünürlük kullanılmalı
CAMERA_INDEX = 0
OUT_DIR = "calib_images"
OUT_FILE = "calibration.npz"
MIN_IMAGES = 15
# ------------------------------------------------


def capture():
    os.makedirs(OUT_DIR, exist_ok=True)
    cap = cv2.VideoCapture(CAMERA_INDEX)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, HEIGHT)
    cap.set(cv2.CAP_PROP_AUTOFOCUS, 0)  # odak değişirse kalibrasyon bozulur; bazı kameralarda çalışmaz

    count = len(glob.glob(os.path.join(OUT_DIR, "*.png")))
    print("SPACE: kaydet (köşeler yeşil çizilmişken) | q: çık")

    while True:
        ok, frame = cap.read()
        if not ok:
            print("Kameradan görüntü alınamadı.")
            break

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        found, corners = cv2.findChessboardCorners(
            gray, (COLS, ROWS), cv2.CALIB_CB_FAST_CHECK
        )

        preview = frame.copy()
        if found:
            cv2.drawChessboardCorners(preview, (COLS, ROWS), corners, found)
        cv2.putText(preview, f"Kaydedilen: {count}  (en az {MIN_IMAGES})", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0) if found else (0, 0, 255), 2)
        cv2.imshow("Kalibrasyon - capture", preview)

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        if key == ord(" ") and found:
            path = os.path.join(OUT_DIR, f"img_{count:02d}.png")
            cv2.imwrite(path, frame)  # çizimsiz ham kareyi kaydet
            count += 1
            print("Kaydedildi:", path)

    cap.release()
    cv2.destroyAllWindows()


def calibrate():
    paths = sorted(glob.glob(os.path.join(OUT_DIR, "*.png")))
    if len(paths) < MIN_IMAGES:
        print(f"Uyarı: {len(paths)} fotoğraf var, en az {MIN_IMAGES} önerilir.")
    if not paths:
        sys.exit("Hiç fotoğraf yok. Önce: python calibrate.py capture")

    # Tahtanın gerçek dünyadaki köşe koordinatları (mm, z=0 düzlemi)
    objp = np.zeros((ROWS * COLS, 3), np.float32)
    objp[:, :2] = np.mgrid[0:COLS, 0:ROWS].T.reshape(-1, 2) * SQUARE_MM

    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.001)
    objpoints, imgpoints = [], []
    img_size = None

    for p in paths:
        gray = cv2.cvtColor(cv2.imread(p), cv2.COLOR_BGR2GRAY)
        img_size = gray.shape[::-1]  # (genişlik, yükseklik)
        found, corners = cv2.findChessboardCorners(gray, (COLS, ROWS), None)
        if not found:
            print("Köşe bulunamadı, atlandı:", p)
            continue
        corners = cv2.cornerSubPix(gray, corners, (11, 11), (-1, -1), criteria)
        objpoints.append(objp)
        imgpoints.append(corners)

    if len(objpoints) < 5:
        sys.exit("Yeterli geçerli fotoğraf yok.")

    rms, K, dist, rvecs, tvecs = cv2.calibrateCamera(
        objpoints, imgpoints, img_size, None, None
    )

    # Ortalama yeniden izdüşüm hatası (piksel) -> README'ye yaz
    total = 0.0
    for i in range(len(objpoints)):
        proj, _ = cv2.projectPoints(objpoints[i], rvecs[i], tvecs[i], K, dist)
        # Her köşe için piksel farkı, sonra karekök-ortalama-kare (RMS). OpenCV 5 uyumlu: numpy ile hesaplanır.
        diff = imgpoints[i].reshape(-1, 2) - proj.reshape(-1, 2)
        total += np.sqrt(np.mean(np.sum(diff ** 2, axis=1)))
    mean_err = total / len(objpoints)

    np.savez(OUT_FILE, camera_matrix=K, dist_coeffs=dist,
             image_size=np.array(img_size), rms=rms, mean_error=mean_err)

    print(f"Kullanılan fotoğraf: {len(objpoints)}/{len(paths)}")
    print("RMS hatası:", rms)
    print("Ortalama yeniden izdüşüm hatası (px):", mean_err)
    print("Kamera matrisi:\n", K)
    print("Bozulma katsayıları:\n", dist.ravel())
    print("Kaydedildi:", OUT_FILE)


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("capture", "calibrate"):
        sys.exit("Kullanım: python calibrate.py [capture|calibrate]")
    capture() if sys.argv[1] == "capture" else calibrate()
