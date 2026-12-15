"""
agv_demo.py : QR konumu + şerit sapması + kural tabanlı komut, tek ekranda (ekran kaydı için).

Kullanım:
    python agv_demo.py                               -> SARI şerit, calibration.npz
    python agv_demo.py mavi                          -> MAVI şerit
    python agv_demo.py sari calibration_kagit_tam.npz

Tuşlar:
    c : şerit rengi (SARI <-> MAVI)     b : ışık bonusu aç/kapat     m : maske penceresi
    v : ekran videosunu kaydet/durdur (media/agv_demo_XX.mp4)
    s : ekran görüntüsü (media/)        q : çık

Ekranda:
    Sol üst  : şerit bilgisi (sapma px, normalize, eğim)
    Sağ üst  : QR bilgisi (derinlik, mesafe, yön, duruş)
    Alt bant : KOMUT (şerit sapmasına göre) ve DURUM (QR derinliğine göre)

DİKKAT: Karar mekanizması bir SİMÜLASYONDUR, gerçek motorlara bağlı değildir.
"""
import math
import os
import sys
import time

import cv2
import numpy as np

from agv_karar import Decider
from lane_tracker import (command_color, detect_lane, draw_lane, get_center_x,
                          load_hsv_settings)
from qr_pose import (MAX_REPROJ_PX, QR_BOYUT_MM, load_calibration, make_detector,
                     open_camera, pose_from_corners)

MEDIA_DIR = "media"


def put_text(img, text, org, color, scale=0.62, thick=2):
    cv2.putText(img, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), thick + 2)
    cv2.putText(img, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, color, thick)


def analyze(frame, K, dist, detector, lane_color, adaptive, hsv_cfg, center_x, decider):
    """Tek kareyi işler: şeridi ve QR'ı bulur, karar verir, ekrana çizer. Sonuçları sözlük olarak döner."""
    h, w = frame.shape[:2]
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)   # çizimlerden önce, temiz görüntü

    # --- Şerit ---
    lane = detect_lane(frame, lane_color, adaptive, hsv_cfg, center_x)
    draw_lane(frame, lane, lane_color, adaptive, with_text=False)

    # --- QR ---
    text, pts, _ = detector.detectAndDecode(gray)
    pose, corners = None, None
    if pts is not None and np.asarray(pts).size >= 8:
        corners = np.asarray(pts, dtype=np.float32).reshape(4, 2)
        pose = pose_from_corners(corners, K, dist, QR_BOYUT_MM)
        cv2.polylines(frame, [corners.astype(int).reshape(-1, 1, 2)], True, (0, 255, 0), 2)
        if pose is not None:
            try:
                cv2.drawFrameAxes(frame, K, dist, pose["rvec"], pose["tvec"], QR_BOYUT_MM / 2)
            except Exception:
                pass

    qr_ok = pose is not None and pose["reproj_px"] <= MAX_REPROJ_PX
    depth_cm = pose["depth_mm"] / 10.0 if qr_ok else None

    # --- Karar ---
    dec = decider.update(lane["offset_px"] if lane["found"] else None, depth_cm)

    # --- Metinler: sol üst (şerit) ---
    y = 28
    if lane["found"]:
        isik_txt = "ACIK" if adaptive else "KAPALI"
        lines = [f"SERIT ({lane_color}) | Isik Bonusu: {isik_txt}",
                 f"Sapma : {lane['offset_px']:+d} px  (norm {lane['offset_norm']:+.2f})",
                 f"Egim  : {lane['tilt_deg']:+.1f} der"]
        col = (0, 255, 0)
    else:
        lines, col = [f"SERIT ({lane_color})", "Serit bulunamadi"], (0, 0, 255)
    for ln in lines:
        put_text(frame, ln, (10, y), col)
        y += 25

    # --- Sağ üst (QR) ---
    x0 = w - 330
    y = 28
    if pose is not None:
        col = (0, 255, 0) if qr_ok else (0, 0, 255)
        lines = ["QR",
                 f"Icerik    : {text if text else '(okunamadi)'}",
                 f"Derinlik Z: {pose['depth_mm'] / 10:.1f} cm",
                 f"Mesafe    : {pose['distance_mm'] / 10:.1f} cm",
                 f"Yon acisi : {pose['bearing_deg']:+.1f} der",
                 f"Durus yaw : {pose['yaw_deg']:+.1f} der"]
        if not qr_ok:
            lines.append("UYARI: guvenilmez")
    else:
        lines, col = ["QR", "QR bulunamadi"], (0, 0, 255)
    for ln in lines:
        put_text(frame, ln, (x0, y), col)
        y += 25

    # --- Alt bant: komut ve durum ---
    band_h = 78
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, h - band_h), (w, h), (30, 30, 30), -1)
    cv2.addWeighted(overlay, 0.65, frame, 0.35, 0, frame)
    put_text(frame, dec["command"], (14, h - 44), command_color(dec["command"]), 0.95, 3)
    status_col = (0, 0, 255) if dec["close"] else (200, 200, 200)
    put_text(frame, dec["status"], (14, h - 12), status_col, 0.8, 2)

    return {"lane": lane, "pose": pose, "qr_ok": qr_ok, "decision": dec, "qr_text": text}


def main():
    args = [a for a in sys.argv[1:]]
    lane_color = "MAVI" if any(a.lower() == "mavi" for a in args) else "SARI"
    calib_file = next((a for a in args if a.lower().endswith(".npz")), "calibration.npz")

    K, dist, calib_size = load_calibration(calib_file)
    print(f"Kalibrasyon: {calib_file} | fx={K[0, 0]:.1f} | QR: {QR_BOYUT_MM} mm")
    hsv_cfg = load_hsv_settings()
    cap = open_camera(calib_size)
    detector = make_detector()
    center_x = get_center_x(calib_size[0])
    decider = Decider()
    os.makedirs(MEDIA_DIR, exist_ok=True)

    adaptive, show_mask, saved, vids = True, False, 0, 0
    writer, t_prev, fps = None, time.time(), 0.0
    print("c: renk | b: ışık | m: maske | v: video kaydı | s: görüntü | q: çık")

    while True:
        ok, frame = cap.read()
        if not ok:
            print("Kameradan görüntü alınamadı.")
            break
        res = analyze(frame, K, dist, detector, lane_color, adaptive, hsv_cfg, center_x, decider)

        now = time.time()
        inst = 1.0 / max(now - t_prev, 1e-6)
        fps = inst if fps == 0 else 0.9 * fps + 0.1 * inst
        t_prev = now
        put_text(frame, f"{fps:.0f} FPS" + ("  [KAYIT]" if writer else ""),
                 (frame.shape[1] // 2 - 70, 28), (0, 0, 255) if writer else (255, 255, 255))

        if writer is not None:
            writer.write(frame)
        cv2.imshow("agv_demo", frame)
        if show_mask:
            cv2.imshow("Serit Maskesi (ROI)", res["lane"]["mask"])

        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), ord("Q")):
            break
        elif key in (ord("c"), ord("C")):
            lane_color = "MAVI" if lane_color == "SARI" else "SARI"
        elif key in (ord("b"), ord("B")):
            adaptive = not adaptive
            print("Isik bonusu:", "ACIK" if adaptive else "KAPALI")
        elif key in (ord("m"), ord("M")):
            show_mask = not show_mask
            if not show_mask:
                cv2.destroyWindow("Serit Maskesi (ROI)")
        elif key in (ord("s"), ord("S")):
            path = os.path.join(MEDIA_DIR, f"agv_demo_{saved:02d}.png")
            cv2.imwrite(path, frame)
            saved += 1
            print("Kaydedildi:", path)
        elif key in (ord("v"), ord("V")):
            if writer is None:
                path = os.path.join(MEDIA_DIR, f"agv_demo_{vids:02d}.mp4")
                rec_fps = max(5, min(30, round(fps or 20)))
                writer = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), rec_fps,
                                         (frame.shape[1], frame.shape[0]))
                vids += 1
                print(f"Video kaydı başladı: {path} ({rec_fps} FPS)")
            else:
                writer.release()
                writer = None
                print("Video kaydı durdu.")

    if writer is not None:
        writer.release()
    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
