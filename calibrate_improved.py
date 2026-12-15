"""
Geliştirilmiş kamera kalibrasyonu (calibrate.py'ye dokunmaz, ayarlarını ondan alır).

Eklenenler:
  1) Fotoğraf başına hata hesabı + kötü fotoğrafları otomatik eleyip yeniden kalibrasyon
  2) Çözünürlük doğrulaması (kameradan ve dosyadan)
  3) Düzeltme (undistort) önce/sonra görseli

Kullanım:
    python calibrate_improved.py capture            -> fotoğraf topla (çözünürlük kontrollü)
    python calibrate_improved.py calibrate          -> hesapla, kötüleri ele, kaydet, rapor yaz
    python calibrate_improved.py calibrate fixk3    -> aynısı, ama k3 sabit (sade model)
    python calibrate_improved.py undistort          -> kameradan canlı önce/sonra, SPACE ile kaydet
    python calibrate_improved.py undistort foto.png -> verilen fotoğraf için önce/sonra kaydet

Çıktılar:
    calibration.npz                       (kamera matrisi, bozulma katsayıları, çözünürlük)
    calibration_report.txt                (README'ye kopyalanabilir özet)
    media/undistort_before_after.png      (önce/sonra görseli)
"""
import glob
import os
import sys

import cv2
import numpy as np

# Ayarlar calibrate.py'den gelir; orada değiştirirsen burada da geçerli olur.
from calibrate import (CAMERA_INDEX, COLS, HEIGHT, OUT_DIR, OUT_FILE, ROWS,
                       SQUARE_MM, WIDTH)

ERROR_THRESHOLD_PX = 1.0   # bu değerin üstündeki fotoğraflar elenir (piksel, RMS)
MIN_KEEP = 10              # eleme sonrası en az bu kadar fotoğraf kalmalı
MIN_IMAGES = 20            # önerilen fotoğraf sayısı
REPORT_FILE = "calibration_report.txt"
MEDIA_DIR = "media"
BEFORE_AFTER_FILE = os.path.join(MEDIA_DIR, "undistort_before_after.png")


# ---------------------------------------------------------------- yardımcılar
def open_camera():
    """Kamerayı açar ve gerçekten elde edilen çözünürlüğü doğrular."""
    cap = cv2.VideoCapture(CAMERA_INDEX)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, HEIGHT)
    cap.set(cv2.CAP_PROP_AUTOFOCUS, 0)  # bazı kameralarda çalışmaz
    real_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    real_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    if (real_w, real_h) != (WIDTH, HEIGHT):
        cap.release()
        sys.exit(f"HATA: Kamera {WIDTH}x{HEIGHT} vermiyor, gerçek çözünürlük "
                 f"{real_w}x{real_h}. calibrate.py içindeki WIDTH/HEIGHT değerini "
                 f"kameranın desteklediği bir değere çek.")
    print(f"Kamera çözünürlüğü doğrulandı: {real_w}x{real_h}")
    return cap


def object_points():
    objp = np.zeros((ROWS * COLS, 3), np.float32)
    objp[:, :2] = np.mgrid[0:COLS, 0:ROWS].T.reshape(-1, 2) * SQUARE_MM
    return objp


def per_image_errors(objpoints, imgpoints, rvecs, tvecs, K, dist):
    """Her fotoğraf için gerçek piksel RMS hatası."""
    errors = []
    for i in range(len(objpoints)):
        proj, _ = cv2.projectPoints(objpoints[i], rvecs[i], tvecs[i], K, dist)
        # OpenCV 5'te cv2.norm tür uyuşmazlığı verdiği için numpy ile hesaplıyoruz.
        diff = imgpoints[i].reshape(-1, 2) - proj.reshape(-1, 2)
        err = np.sqrt(np.mean(np.sum(diff ** 2, axis=1)))  # piksel RMS
        errors.append(err)
    return np.array(errors)


# -------------------------------------------------------------------- capture
def capture():
    os.makedirs(OUT_DIR, exist_ok=True)
    cap = open_camera()
    count = len(glob.glob(os.path.join(OUT_DIR, "*.png")))
    print(f"SPACE: kaydet | q: çık | hedef: en az {MIN_IMAGES} fotoğraf")
    print("İpucu: tahtayı kenarlara/köşelere götür, eğ, yaklaş-uzaklaş.")

    while True:
        ok, frame = cap.read()
        if not ok:
            print("Kameradan görüntü alınamadı.")
            break
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        found, corners = cv2.findChessboardCorners(
            gray, (COLS, ROWS), cv2.CALIB_CB_FAST_CHECK)

        preview = frame.copy()
        if found:
            cv2.drawChessboardCorners(preview, (COLS, ROWS), corners, found)
        cv2.putText(preview, f"Kaydedilen: {count}/{MIN_IMAGES}", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8,
                    (0, 255, 0) if found else (0, 0, 255), 2)
        cv2.imshow("capture", preview)

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        if key == ord(" ") and found:
            path = os.path.join(OUT_DIR, f"img_{count:02d}.png")
            cv2.imwrite(path, frame)
            count += 1
            print("Kaydedildi:", path)

    cap.release()
    cv2.destroyAllWindows()


# ------------------------------------------------------------------ calibrate
def calibrate(fix_k3=False):
    # fix_k3=True: k3 katsayısı 0'a sabitlenir (daha sade model, az fotoğraf/dar kapsamda aşırı uyumu önler)
    flags = cv2.CALIB_FIX_K3 if fix_k3 else 0
    paths = sorted(glob.glob(os.path.join(OUT_DIR, "*.png")))
    if not paths:
        sys.exit("Hiç fotoğraf yok. Önce: python calibrate_improved.py capture")
    if len(paths) < MIN_IMAGES:
        print(f"Uyarı: {len(paths)} fotoğraf var, {MIN_IMAGES}+ önerilir.")

    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.001)
    objp = object_points()
    names, objpoints, imgpoints = [], [], []
    img_size = None

    for p in paths:
        gray = cv2.cvtColor(cv2.imread(p), cv2.COLOR_BGR2GRAY)
        size = gray.shape[::-1]
        if img_size is None:
            img_size = size
        elif size != img_size:
            print(f"Çözünürlük farklı, atlandı: {p} {size} != {img_size}")
            continue
        found, corners = cv2.findChessboardCorners(gray, (COLS, ROWS), None)
        if not found:
            print("Köşe bulunamadı, atlandı:", p)
            continue
        corners = cv2.cornerSubPix(gray, corners, (11, 11), (-1, -1), criteria)
        names.append(os.path.basename(p))
        objpoints.append(objp)
        imgpoints.append(corners)

    if len(objpoints) < MIN_KEEP:
        sys.exit(f"Geçerli fotoğraf sayısı ({len(objpoints)}) çok az.")

    if img_size != (WIDTH, HEIGHT):
        print(f"Uyarı: Fotoğraflar {img_size[0]}x{img_size[1]}, ayar {WIDTH}x{HEIGHT}.")

    # 1. geçiş: hepsiyle kalibre et
    rms1, K, dist, rvecs, tvecs = cv2.calibrateCamera(
        objpoints, imgpoints, img_size, None, None, flags=flags)
    errs = per_image_errors(objpoints, imgpoints, rvecs, tvecs, K, dist)
    mean1 = float(errs.mean())

    print("\nFotoğraf başına hata (px):")
    for n, e in zip(names, errs):
        print(f"  {n}: {e:.3f}{'   <-- elenecek' if e > ERROR_THRESHOLD_PX else ''}")
    print(f"1. geçiş ortalama hata: {mean1:.3f} px")

    # Kötü fotoğrafları ele (en az MIN_KEEP kalacak şekilde, en kötüden başlayarak)
    keep = [i for i, e in enumerate(errs) if e <= ERROR_THRESHOLD_PX]
    if len(keep) < MIN_KEEP:
        keep = list(np.argsort(errs)[:MIN_KEEP])
        print(f"Çok fotoğraf elenecekti; en iyi {MIN_KEEP} tanesi tutuldu.")
    removed = [names[i] for i in range(len(names)) if i not in keep]

    # 2. geçiş: kalanlarla yeniden kalibre et
    if removed:
        keep = sorted(keep)
        objpoints = [objpoints[i] for i in keep]
        imgpoints = [imgpoints[i] for i in keep]
        used_names = [names[i] for i in keep]
        rms2, K, dist, rvecs, tvecs = cv2.calibrateCamera(
            objpoints, imgpoints, img_size, None, None, flags=flags)
        errs2 = per_image_errors(objpoints, imgpoints, rvecs, tvecs, K, dist)
    else:
        used_names, rms2, errs2 = names, rms1, errs
    mean2 = float(errs2.mean())

    np.savez(OUT_FILE, camera_matrix=K, dist_coeffs=dist,
             image_size=np.array(img_size), rms=rms2, mean_error=mean2)

    report = [
        "KAMERA KALİBRASYONU ÖZETİ",
        f"Çözünürlük: {img_size[0]}x{img_size[1]}",
        f"Tahta: {COLS}x{ROWS} iç köşe, kare kenarı {SQUARE_MM} mm",
        f"Model: {'k3 sabit (0)' if fix_k3 else 'tam model (k1,k2,p1,p2,k3)'}",
        f"Toplanan fotoğraf: {len(paths)}, köşesi bulunan: {len(names)}, "
        f"kullanılan: {len(used_names)}",
        f"Elenen fotoğraflar (> {ERROR_THRESHOLD_PX} px): {removed if removed else 'yok'}",
        f"Ortalama hata, eleme öncesi: {mean1:.3f} px",
        f"Ortalama hata, eleme sonrası: {mean2:.3f} px",
        f"OpenCV RMS: {rms2:.3f}",
        f"Kamera matrisi:\n{np.array2string(K, precision=2, suppress_small=True)}",
        f"Bozulma katsayıları (k1 k2 p1 p2 k3):\n{np.array2string(dist.ravel(), precision=5)}",
    ]
    text = "\n".join(report)
    with open(REPORT_FILE, "w", encoding="utf-8") as f:
        f.write(text + "\n")
    print("\n" + text)
    print(f"\nKaydedildi: {OUT_FILE} ve {REPORT_FILE}")


# ------------------------------------------------------------------ undistort
def load_calibration():
    if not os.path.exists(OUT_FILE):
        sys.exit(f"{OUT_FILE} yok. Önce kalibrasyon yap.")
    data = np.load(OUT_FILE)
    return data["camera_matrix"], data["dist_coeffs"], tuple(int(v) for v in data["image_size"])


def draw_grid(img, step=80):
    """Düz referans çizgileri (ızgara). Gerçek düz kenarlar bu çizgilere paralel kalmalı."""
    h, w = img.shape[:2]
    for x in range(0, w, step):
        cv2.line(img, (x, 0), (x, h), (0, 255, 255), 1)
    for y in range(0, h, step):
        cv2.line(img, (0, y), (w, y), (0, 255, 255), 1)


def make_before_after(frame, K, dist, grid=False):
    h, w = frame.shape[:2]
    # alpha=0: siyah kenarlar kırpılır, yalnızca geçerli piksel kalır
    new_K, roi = cv2.getOptimalNewCameraMatrix(K, dist, (w, h), 0, (w, h))
    fixed = cv2.undistort(frame, K, dist, None, new_K)
    before, after = frame.copy(), fixed.copy()
    if grid:
        draw_grid(before)
        draw_grid(after)
    cv2.putText(before, "ONCE (ham)", (10, 35), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 255), 2)
    cv2.putText(after, "SONRA (duzeltilmis)", (10, 35), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 200, 0), 2)
    return np.hstack([before, after])


def save_before_after(frame, K, dist, grid=False):
    os.makedirs(MEDIA_DIR, exist_ok=True)
    out = make_before_after(frame, K, dist, grid)
    cv2.imwrite(BEFORE_AFTER_FILE, out)
    print("Kaydedildi:", BEFORE_AFTER_FILE)


def undistort(image_path=None):
    K, dist, calib_size = load_calibration()

    if image_path:
        frame = cv2.imread(image_path)
        if frame is None:
            sys.exit(f"Fotoğraf okunamadı: {image_path}")
        if (frame.shape[1], frame.shape[0]) != calib_size:
            sys.exit(f"HATA: Fotoğraf {frame.shape[1]}x{frame.shape[0]}, kalibrasyon {calib_size}.")
        save_before_after(frame, K, dist)
        return

    cap = open_camera()
    if (WIDTH, HEIGHT) != calib_size:
        cap.release()
        sys.exit(f"HATA: Kalibrasyon {calib_size} çözünürlüğünde yapılmış, kamera {WIDTH}x{HEIGHT}.")
    print("SPACE: önce/sonra görselini kaydet | g: ızgara aç/kapat | q: çık")
    grid = False
    print("İpucu: masa kenarı gibi düz çizgilerin görüntü kenarına yakın olduğu bir kare seç.")

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        view = make_before_after(frame, K, dist, grid)
        cv2.imshow("undistort", cv2.resize(view, None, fx=0.5, fy=0.5))
        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        if key == ord("g"):
            grid = not grid
        if key == ord(" "):
            save_before_after(frame, K, dist, grid)

    cap.release()
    cv2.destroyAllWindows()


# ----------------------------------------------------------------------- main
if __name__ == "__main__":
    modes = ("capture", "calibrate", "undistort")
    if len(sys.argv) < 2 or sys.argv[1] not in modes:
        sys.exit("Kullanım: python calibrate_improved.py [capture|calibrate|undistort [foto]]")
    mode = sys.argv[1]
    if mode == "capture":
        capture()
    elif mode == "calibrate":
        calibrate(fix_k3=(len(sys.argv) > 2 and sys.argv[2] == "fixk3"))
    else:
        undistort(sys.argv[2] if len(sys.argv) > 2 else None)
