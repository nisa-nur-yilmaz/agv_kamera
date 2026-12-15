"""
DENEY 1: Kalibrasyonda kaç fotoğraf yeterli?

Mantık:
  Az fotoğrafla kalibre edince, o fotoğraflardaki hata (eğitim hatası) küçük görünür
  ama kalibrasyon aslında kötüdür. Bunu yakalamak için bazı fotoğrafları kalibrasyona
  HİÇ KATMAYIZ (test seti), sonra kalibrasyonun bu "görmediği" fotoğraflardaki hatasına bakarız.
  Test hatası düşüp düzleştiği nokta "yeterli fotoğraf sayısı" demektir.

Kullanım:
    python deney_foto_sayisi.py          -> tam model (k1,k2,p1,p2,k3)
    python deney_foto_sayisi.py fixk3    -> sade model (k3 = 0'a sabit)
İki modeli aynı test seti ile karşılaştırmak için ikisini de çalıştır (SEED aynı olduğu için
test fotoğrafları ve rastgele alt kümeler aynı gelir).

Ön koşul: calib_images/ içinde en az ~25 fotoğraf (5 test + 20 eğitim havuzu).
Çıktı: ekranda tablo + deney_foto_sayisi.csv
"""
import csv
import glob
import os
import random
import sys

import cv2
import numpy as np

from calibrate import COLS, ROWS, SQUARE_MM, OUT_DIR

TEST_COUNT = 5                       # kalibrasyona katılmayacak fotoğraf sayısı
TRIALS = 5                           # her N için kaç farklı rastgele alt küme denenecek
SIZES = [6, 8, 10, 12, 15, 20, 25, 30]
SEED = 42                            # aynı sonucu tekrar alabilmek için
OUT_CSV = "deney_foto_sayisi.csv"
FIX_K3 = len(sys.argv) > 1 and sys.argv[1] == "fixk3"
if FIX_K3:
    OUT_CSV = "deney_foto_sayisi_fixk3.csv"
FLAGS = cv2.CALIB_FIX_K3 if FIX_K3 else 0


def load_corners():
    """Her fotoğraftan köşeleri bulur. Bulunamayanları atlar."""
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.001)
    corners_list, size = [], None
    for p in sorted(glob.glob(os.path.join(OUT_DIR, "*.png"))):
        gray = cv2.cvtColor(cv2.imread(p), cv2.COLOR_BGR2GRAY)
        size = size or gray.shape[::-1]
        found, c = cv2.findChessboardCorners(gray, (COLS, ROWS), None)
        if found:
            corners_list.append(cv2.cornerSubPix(gray, c, (11, 11), (-1, -1), criteria))
    return corners_list, size


def rms_error(objp, img_pts, rvec, tvec, K, dist):
    proj, _ = cv2.projectPoints(objp, rvec, tvec, K, dist)
    # OpenCV 5 uyumlu: cv2.norm yerine numpy ile piksel RMS
    diff = img_pts.reshape(-1, 2) - proj.reshape(-1, 2)
    return float(np.sqrt(np.mean(np.sum(diff ** 2, axis=1))))


def main():
    corners, size = load_corners()
    print(f"Köşesi bulunan fotoğraf: {len(corners)}")
    if len(corners) < TEST_COUNT + 8:
        sys.exit("Yeterli fotoğraf yok. Daha fazla çek: python calibrate_improved.py capture")

    objp = np.zeros((ROWS * COLS, 3), np.float32)
    objp[:, :2] = np.mgrid[0:COLS, 0:ROWS].T.reshape(-1, 2) * SQUARE_MM

    rng = random.Random(SEED)
    idx = list(range(len(corners)))
    rng.shuffle(idx)
    test_idx, pool_idx = idx[:TEST_COUNT], idx[TEST_COUNT:]
    print(f"Model: {'k3 sabit (fixk3)' if FIX_K3 else 'tam model'}")
    print(f"Test seti: {TEST_COUNT} fotoğraf | Eğitim havuzu: {len(pool_idx)} fotoğraf\n")

    rows = []
    print(f"{'N':>4} {'egitim_hata':>12} {'test_hata':>10} {'fx_ort':>9} {'fx_std':>8}")
    for n in SIZES:
        if n > len(pool_idx):
            break
        train_errs, test_errs, fxs = [], [], []
        for _ in range(TRIALS):
            chosen = rng.sample(pool_idx, n)
            obj = [objp] * n
            img = [corners[i] for i in chosen]
            _, K, dist, rvecs, tvecs = cv2.calibrateCamera(obj, img, size, None, None, flags=FLAGS)

            tr = [rms_error(objp, img[i], rvecs[i], tvecs[i], K, dist) for i in range(n)]
            train_errs.append(np.mean(tr))

            te = []
            for ti in test_idx:
                ok, rv, tv = cv2.solvePnP(objp, corners[ti], K, dist)
                te.append(rms_error(objp, corners[ti], rv, tv, K, dist))
            test_errs.append(np.mean(te))
            fxs.append(K[0, 0])

        row = (n, np.mean(train_errs), np.mean(test_errs), np.mean(fxs), np.std(fxs))
        rows.append(row)
        print(f"{row[0]:>4} {row[1]:>12.3f} {row[2]:>10.3f} {row[3]:>9.1f} {row[4]:>8.1f}")

    with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["N", "egitim_hata_px", "test_hata_px", "fx_ortalama", "fx_std"])
        w.writerows(rows)
    print(f"\nKaydedildi: {OUT_CSV}")


if __name__ == "__main__":
    main()
