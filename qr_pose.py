"""
qr_pose.py : QR kodu bulur, kameraya uzaklığını ve açılarını hesaplar.

Kullanım:
    python qr_pose.py                              -> calibration.npz ile çalışır
    python qr_pose.py calibration_tablet_tam.npz   -> başka bir kalibrasyonla (karşılaştırma için)

Tuşlar:
    s : ekran görüntüsünü media/ klasörüne kaydet
    q : çık

Ekranda gösterilenler:
    Mesafe : kamera merceğinden QR merkezine doğrusal uzaklık (cm)
    Derinlik (Z) : QR'ın kameraya dik uzaklığı (cm). QR görüntü ortasındaysa Mesafe ile aynıdır.
    Yan kayma : QR merkezi kamera eksenine göre sağda (+) / solda (-) kaç cm
    Yon acisi : QR'a doğru bakış yönü. 0 = QR tam karşıda, + = QR kameranın sağında
    Durus (yaw) : QR düzleminin yatayda dönüklüğü. 0 = QR kameraya tam dönük,
                  + = QR'ın yüzü kameranın sağına bakıyor
    Egim (pitch) : QR düzleminin dikeyde eğimi. + = QR'ın yüzü aşağı bakıyor
    Hata (px) : QR köşelerinin yeniden izdüşüm hatası. Büyükse sonuca güvenme.
"""
import math
import os
import sys

import cv2
import numpy as np

from calibrate import CAMERA_INDEX, HEIGHT, WIDTH

#ayarlar
QR_BOYUT_MM = 96.0        
MAX_REPROJ_PX = 3.0     
CALIB_FILE = sys.argv[1] if len(sys.argv) > 1 else "calibration.npz"
MEDIA_DIR = "media"

def load_calibration(path):
    if not os.path.exists(path):
        sys.exit(f"{path} bulunamadı. Önce kalibrasyonu yap ya da dosya adını kontrol et.")
    data = np.load(path)
    size = tuple(int(v) for v in data["image_size"])
    return data["camera_matrix"], data["dist_coeffs"], size


def open_camera(expected_size):
    cap = cv2.VideoCapture(CAMERA_INDEX)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, HEIGHT)
    cap.set(cv2.CAP_PROP_AUTOFOCUS, 0) 
    real = (int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)))
    if real != expected_size:
        cap.release()
        sys.exit(f"HATA: Kamera {real} veriyor ama kalibrasyon {expected_size} çözünürlüğünde yapılmış.")
    return cap


def make_detector():
    if hasattr(cv2, "QRCodeDetectorAruco"):
        return cv2.QRCodeDetectorAruco()
    return cv2.QRCodeDetector()


def order_corners(pts):
    """4 köşeyi [sol-üst, sağ-üst, sağ-alt, sol-alt] sırasına dizer (saat yönünde, sol-üstten başlar).
    Köşeleri QR merkezine göre açılarına göre sıralar. QR düzlemde ne kadar dönmüş olursa olsun çalışır."""
    pts = np.asarray(pts, dtype=np.float32).reshape(4, 2)
    center = pts.mean(axis=0)
    ang = np.arctan2(pts[:, 1] - center[1], pts[:, 0] - center[0])  # görüntüde y aşağı: artan açı = saat yönü
    pts = pts[np.argsort(ang)]
    start = int(np.argmin(pts.sum(axis=1)))                           # x+y en küçük = sol-üst
    return np.roll(pts, -start, axis=0)


def qr_object_points(size_mm):
    """QR'ın 3B köşe noktaları (mm). OpenCV ekseni: +X sağ, +Y aşağı, +Z ileri."""
    h = size_mm / 2.0
    return np.array([[-h, -h, 0], [h, -h, 0], [h, h, 0], [-h, h, 0]], np.float32)


def pose_from_corners(corners, K, dist, size_mm):
    """4 köşe pikselinden QR'ın kameraya göre konumunu ve duruşunu hesaplar."""
    obj = qr_object_points(size_mm)
    corners = order_corners(corners)

    # SOLVEPNP_ITERATIVE: simülasyonda (0.3 px gürültü) IPPE_SQUARE'e göre yüze dönük QR'da yaw/pitch
    # hatası yaklaşık yarı yarıya düşük çıktı; mesafe ikisinde de aynı.
    ok, rvec, tvec = cv2.solvePnP(obj, corners, K, dist, flags=cv2.SOLVEPNP_ITERATIVE)
    if not ok or tvec[2][0] <= 0:
        return None

    proj, _ = cv2.projectPoints(obj, rvec, tvec, K, dist)
    err = float(np.sqrt(np.mean(np.sum((proj.reshape(-1, 2) - corners) ** 2, axis=1))))

    R, _ = cv2.Rodrigues(rvec)
    n = R[:, 2]          # bu eksen düzeninde n, QR'ın İÇİNE (kameradan uzağa) bakar
    t = tvec.reshape(3)
    return {
        "distance_mm": float(np.linalg.norm(t)),
        "depth_mm": float(t[2]),
        "lateral_mm": float(t[0]),
        "bearing_deg": math.degrees(math.atan2(t[0], t[2])),
        "yaw_deg": -math.degrees(math.atan2(n[0], n[2])),    # + = QR'ın yüzü kameranın sağına bakıyor
        "pitch_deg": -math.degrees(math.atan2(n[1], n[2])),  # + = QR'ın yüzü aşağı bakıyor
        "reproj_px": err,
        "rvec": rvec,
        "tvec": tvec,
    }


def draw_result(frame, text, corners, pose, K, dist, calib_name):
    pts = corners.astype(int).reshape(-1, 1, 2)
    cv2.polylines(frame, [pts], True, (0, 255, 0), 2)
    for i, p in enumerate(corners.astype(int)):
        cv2.circle(frame, tuple(p), 4, (0, 0, 255), -1)

    lines = [f"Icerik: {text if text else '(okunamadi)'}"]
    color = (0, 255, 0)
    if pose is not None:
        if pose["reproj_px"] > MAX_REPROJ_PX:
            color = (0, 0, 255)
            lines.append("UYARI: sonuc guvenilmez")
        lines += [
            f"Mesafe     : {pose['distance_mm'] / 10:.1f} cm",
            f"Derinlik Z : {pose['depth_mm'] / 10:.1f} cm",
            f"Yan kayma  : {pose['lateral_mm'] / 10:+.1f} cm",
            f"Yon acisi  : {pose['bearing_deg']:+.1f} der",
            f"Durus yaw  : {pose['yaw_deg']:+.1f} der",
            f"Egim pitch : {pose['pitch_deg']:+.1f} der",
            f"Kose hatasi: {pose['reproj_px']:.2f} px",
        ]
        try:
            cv2.drawFrameAxes(frame, K, dist, pose["rvec"], pose["tvec"], QR_BOYUT_MM / 2)
        except Exception:
            pass
    lines.append(f"Kalibrasyon: {calib_name} | QR: {QR_BOYUT_MM:.0f} mm")

    y = 28
    for ln in lines:
        cv2.putText(frame, ln, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 0, 0), 4)
        cv2.putText(frame, ln, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.65, color, 2)
        y += 26


def main():
    K, dist, calib_size = load_calibration(CALIB_FILE)
    print(f"Kalibrasyon: {CALIB_FILE} | fx={K[0, 0]:.1f} fy={K[1, 1]:.1f} | QR boyutu: {QR_BOYUT_MM} mm")
    cap = open_camera(calib_size)
    detector = make_detector()
    os.makedirs(MEDIA_DIR, exist_ok=True)
    saved = 0
    print("s: görüntüyü kaydet | q: çık")

    while True:
        ok, frame = cap.read()
        if not ok:
            print("Kameradan görüntü alınamadı.")
            break
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        text, pts, _ = detector.detectAndDecode(gray)

        if pts is not None and np.asarray(pts).size >= 8:
            corners = np.asarray(pts, dtype=np.float32).reshape(4, 2)
            pose = pose_from_corners(corners, K, dist, QR_BOYUT_MM)
            draw_result(frame, text, corners, pose, K, dist, os.path.basename(CALIB_FILE))
        else:
            cv2.putText(frame, "QR bulunamadi", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)

        cv2.imshow("qr_pose", frame)
        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), ord("Q")):
            break
        if key in (ord("s"), ord("S")):
            path = os.path.join(MEDIA_DIR, f"qr_ornek_{saved:02d}.png")
            cv2.imwrite(path, frame)
            saved += 1
            print("Kaydedildi:", path)

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
