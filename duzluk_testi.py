"""
ÇİZGİ DÜZLÜĞÜ TESTİ: Kalibrasyon lens bozulmasını gerçekten düzeltiyor mu?

Mantık:
  Satranç tahtasının köşeleri gerçek hayatta düz çizgiler üzerindedir (sıralar ve sütunlar).
  Kamera görüntüsünde lens bozulması bu çizgileri hafifçe kıvırır.
  Her fotoğrafta her köşe sırasına en iyi düz çizgiyi uydurur, köşelerin bu çizgiden
  ortalama kaç piksel saptığını ölçeriz:
      - HAM köşeler (düzeltme yok)
      - DÜZELTİLMİŞ köşeler (kalibrasyon uygulanmış)
  Düzeltilmiş sapma ham sapmadan küçükse kalibrasyon işe yarıyor demektir.
  Gözle zor görülen farkı SAYIYLA gösterir.

Kullanım:
    python duzluk_testi.py calibration.npz
    python duzluk_testi.py calibration_tablet_tam.npz calibration_tablet_fixk3.npz calibration_kagit_tam.npz
    python duzluk_testi.py calibration_kagit_tam.npz calib_images_tablet    (başka bir foto klasörü)

  - .npz ile biten her argüman bir kalibrasyon dosyasıdır (birden fazla verebilirsin).
  - Klasör adı verirsen o klasördeki fotoğraflar kullanılır (varsayılan: calib_images).

Dürüstlük notu:
  Bir kalibrasyonu kendi çekildiği fotoğraflarda test etmek kolaydır (eğitim verisi).
  En anlamlı karşılaştırma, kalibrasyonun GÖRMEDİĞİ fotoğraflardadır
  (ör. tablet kalibrasyonunu kağıt fotoğraflarla test etmek).
"""
import glob
import os
import sys

import cv2
import numpy as np

from calibrate import COLS, ROWS, OUT_DIR


def line_rms(points):
    """Noktalara en iyi düz çizgiyi uydurur, çizgiden ortalama dik sapmayı (RMS, px) döndürür."""
    p = points - points.mean(axis=0)
    _, _, vt = np.linalg.svd(p, full_matrices=False)
    normal = vt[-1]                      # çizgiye dik yön
    return float(np.sqrt(np.mean((p @ normal) ** 2)))


def board_straightness(corners):
    """corners: (ROWS*COLS, 2). Tüm sıra ve sütunların ortalama çizgi sapması (px)."""
    grid = corners.reshape(ROWS, COLS, 2)
    devs = [line_rms(grid[r]) for r in range(ROWS)]
    devs += [line_rms(grid[:, c]) for c in range(COLS)]
    return float(np.mean(devs))


def load_photo_corners(folder):
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.001)
    result, size = [], None
    for p in sorted(glob.glob(os.path.join(folder, "*.png"))):
        gray = cv2.cvtColor(cv2.imread(p), cv2.COLOR_BGR2GRAY)
        size = size or gray.shape[::-1]
        found, c = cv2.findChessboardCorners(gray, (COLS, ROWS), None)
        if found:
            c = cv2.cornerSubPix(gray, c, (11, 11), (-1, -1), criteria)
            result.append(c.reshape(-1, 2))
    return result, size


def main():
    calib_files = [a for a in sys.argv[1:] if a.lower().endswith(".npz")]
    folders = [a for a in sys.argv[1:] if os.path.isdir(a)]
    folder = folders[0] if folders else OUT_DIR
    if not calib_files:
        sys.exit("Kullanım: python duzluk_testi.py calibration.npz [diger.npz ...] [foto_klasoru]")

    corners_list, size = load_photo_corners(folder)
    if not corners_list:
        sys.exit(f"{folder} içinde köşesi bulunan fotoğraf yok.")
    print(f"Fotoğraf klasörü: {folder} | köşesi bulunan fotoğraf: {len(corners_list)}\n")

    raw = np.array([board_straightness(c) for c in corners_list])
    print(f"HAM köşeler, ortalama çizgi sapması: {raw.mean():.4f} px (en kötü fotoğraf: {raw.max():.4f} px)\n")
    print(f"{'kalibrasyon':42s} {'duzeltilmis_px':>14s} {'iyilesme_%':>11s} {'daha_iyi_foto':>14s}")

    for f in calib_files:
        data = np.load(f)
        K, dist = data["camera_matrix"], data["dist_coeffs"]
        csize = tuple(int(v) for v in data["image_size"])
        if csize != tuple(size):
            print(f"{f:42s} ATLANDI: kalibrasyon {csize}, fotoğraflar {tuple(size)}")
            continue
        fixed = []
        for c in corners_list:
            # P=K: düzeltilmiş noktalar aynı piksel ölçeğinde kalır (kırpma/yakınlaştırma yok)
            u = cv2.undistortPoints(c.reshape(-1, 1, 2).astype(np.float32), K, dist, P=K)
            fixed.append(board_straightness(u.reshape(-1, 2)))
        fixed = np.array(fixed)
        gain = (raw.mean() - fixed.mean()) / raw.mean() * 100
        better = int(np.sum(fixed < raw))
        print(f"{os.path.basename(f):42s} {fixed.mean():14.4f} {gain:11.1f} {better:>9d}/{len(raw)}")

    print("\nOkuma: düzeltilmis_px ham değerden küçükse kalibrasyon çizgileri düzleştiriyor.")
    print("iyilesme_% negatifse kalibrasyon çizgileri DAHA ÇOK bozuyor demektir.")


if __name__ == "__main__":
    main()
