"""
lane_tracker.py : HSV renk uzayı ile renkli şerit takibi, sapma ölçümü ve komut simülasyonu.

Kullanım:
    python lane_tracker.py          -> SARI şerit ile başlar
    python lane_tracker.py mavi     -> MAVI şerit ile başlar

Tuşlar:
    c : şerit rengini değiştir
    b : ışık bonusunu aç/kapat
    m : ikili maske penceresini aç/kapat
    s : ekran görüntüsünü media/ klasörüne kaydet
    q : çık
"""
import json
import math
import os
import sys
import time

import cv2
import numpy as np

from agv_karar import Decider
from calibrate import CAMERA_INDEX, HEIGHT, WIDTH

# ---- AYARLAR -------------------------------------------------------------
ROI_TOP_RATIO = 0.50      # Görüntünün alt %50'sinde (yer düzlemi) şerit ara
MIN_LANE_AREA = 1200      # Küçük renk gürültülerini elemek için minimum piksel alanı
MEDIA_DIR = "media"
HSV_FILE = "hsv_ayar.json"
CALIB_FILE = "calibration.npz"
DEFAULT_H = {"SARI": (16, 38), "MAVI": (95, 132)}   # hsv_ayar.json ayarladıysanız bu değerler kullanılabilir.
# ---------------------------------------------------------------------------


def open_camera(expected_size=(WIDTH, HEIGHT)):
    cap = cv2.VideoCapture(CAMERA_INDEX)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, expected_size[0])
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, expected_size[1])
    cap.set(cv2.CAP_PROP_AUTOFOCUS, 0)
    real = (int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)))
    if real != expected_size:
        print(f"Uyarı: Kamera {expected_size} yerine {real} çözünürlüğünde açıldı.")
    return cap


def load_hsv_settings(path=HSV_FILE):
    """hsv_ayarla.py'nin kaydettiği eşikleri okur. Dosya yoksa boş sözlük döner."""
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"Uyarı: {path} okunamadı ({e}). Varsayılan eşikler kullanılacak.")
        return {}


def get_center_x(width, calib_path=CALIB_FILE):
    """Görüntü merkezi: kalibrasyon dosyası varsa optik merkez cx, yoksa genişlik/2."""
    try:
        if os.path.exists(calib_path):
            data = np.load(calib_path)
            size = tuple(int(v) for v in data["image_size"])
            if size[0] == width:
                return int(round(float(data["camera_matrix"][0, 2])))
    except Exception:
        pass
    return width // 2


def normalize_lighting_clahe(bgr_roi):
    """
    BONUS (ışık değişimi): BGR görüntüyü LAB uzayına çevirip yalnızca L (parlaklık) kanalına
    CLAHE uygular. a ve b (renk) kanalları değişmez, ama HSV'ye dönünce S ve V değerleri
    yine de kayabilir; bu yüzden etkisi ölçülerek doğrulanmalıdır.
    """
    lab = cv2.cvtColor(bgr_roi, cv2.COLOR_BGR2LAB)
    l_ch, a_ch, b_ch = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
    return cv2.cvtColor(cv2.merge([clahe.apply(l_ch), a_ch, b_ch]), cv2.COLOR_LAB2BGR)


def detect_lane(frame, color_name="SARI", adaptive_light=True, hsv_cfg=None, center_x=None):
    """Alt bölgede HSV ile şeridi bulur; sapmayı piksel, normalize ve eğim olarak verir."""
    h, w = frame.shape[:2]
    if center_x is None:
        center_x = w // 2
    roi_y = int(h * ROI_TOP_RATIO)
    roi = frame[roi_y:h, 0:w]

    blurred = cv2.GaussianBlur(roi, (5, 5), 0)
    processed = normalize_lighting_clahe(blurred) if adaptive_light else blurred
    hsv = cv2.cvtColor(processed, cv2.COLOR_BGR2HSV)

    mean_v = float(np.median(hsv[:, :, 2]))
    cfg = (hsv_cfg or {}).get(color_name)
    h_lo, h_hi = (cfg["h_min"], cfg["h_max"]) if cfg else DEFAULT_H[color_name]

    if adaptive_light:
        v_adapt = int(np.clip(mean_v * 0.45, 35, 110))
        if cfg:
            s_min, v_min = cfg["s_min"], min(v_adapt, cfg["v_min"])
        else:
            s_min, v_min = (55 if mean_v < 90 else 75), v_adapt
    else:
        s_min, v_min = (cfg["s_min"], cfg["v_min"]) if cfg else (95, 95)

    lower = np.array([h_lo, s_min, v_min], dtype=np.uint8)
    upper = np.array([h_hi, 255, 255], dtype=np.uint8)
    mask = cv2.inRange(hsv, lower, upper)

    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)    # gürültü noktalarını silme
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)   # şerit içindeki kopuklukları birleştirme

    base = {"found": False, "roi_y": roi_y, "mask": mask, "mean_v": mean_v,
            "v_min": v_min, "s_min": s_min, "center_x": center_x}

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    valid = [c for c in contours if cv2.contourArea(c) >= MIN_LANE_AREA]
    if not valid:
        return base

    largest = max(valid, key=cv2.contourArea)
    M = cv2.moments(largest)
    if M["m00"] == 0:
        return base

    cx = int(M["m10"] / M["m00"])
    cy = int(M["m01"] / M["m00"]) + roi_y
    offset_px = cx - center_x                              # (+) şerit sağda, (-) solda
    offset_norm = float(np.clip(offset_px / (w / 2.0), -1.0, 1.0))

                                                           #(+) = şeridin üst ucu alt ucundan daha sağda
    vx, vy, _, _ = cv2.fitLine(largest.reshape(-1, 2).astype(np.float32),
                               cv2.DIST_L2, 0, 0.01, 0.01).flatten()
    if vy > 0:
        vx, vy = -vx, -vy                                  # yönü yukarı doğru çevir
    tilt_deg = math.degrees(math.atan2(vx, -vy)) if abs(vy) > 1e-6 else 90.0

    contour_full = largest.copy()
    contour_full[:, 0, 1] += roi_y
    base.update({"found": True, "cx": cx, "cy": cy, "offset_px": offset_px,
                 "offset_norm": offset_norm, "tilt_deg": tilt_deg, "contour": contour_full})
    return base


def draw_lane(frame, lane, color_name, adaptive_light, with_text=True):
    h, w = frame.shape[:2]
    roi_y, center_x = lane["roi_y"], lane["center_x"]

    cv2.line(frame, (0, roi_y), (w, roi_y), (200, 200, 200), 1)
    cv2.line(frame, (center_x, roi_y), (center_x, h), (255, 255, 0), 2)

    if lane["found"]:
        cx, cy = lane["cx"], lane["cy"]
        cv2.drawContours(frame, [lane["contour"]], -1, (0, 255, 255), 2)
        cv2.circle(frame, (cx, cy), 7, (0, 0, 255), -1)
        cv2.arrowedLine(frame, (center_x, cy), (cx, cy), (0, 165, 255), 3, tipLength=0.25)

    if not with_text:
        return
    bonus = (f"ACIK (V_ort:{lane['mean_v']:.0f}, V_min:{lane['v_min']}, S_min:{lane['s_min']})"
             if adaptive_light else f"KAPALI (V_min:{lane['v_min']}, S_min:{lane['s_min']})")
    lines = [f"Hedef Serit : {color_name}", f"Isik Bonusu : {bonus}"]
    if lane["found"]:
        dx = lane["offset_px"]
        yon = "SAGDA" if dx > 5 else ("SOLDA" if dx < -5 else "MERKEZDE")
        lines.append(f"Merkez Sapma: {dx:+d} px ({yon})  norm: {lane['offset_norm']:+.2f}")
        lines.append(f"Serit Egimi : {lane['tilt_deg']:+.1f} der")
        color = (0, 255, 0)
    else:
        lines.append("Merkez Sapma: Serit bulunamadi")
        color = (0, 0, 255)
    y = 30
    for ln in lines:
        cv2.putText(frame, ln, (12, y), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 0, 0), 4)
        cv2.putText(frame, ln, (12, y), cv2.FONT_HERSHEY_SIMPLEX, 0.65, color, 2)
        y += 26


def command_color(command):
    if "DUZ" in command:
        return (0, 220, 0)
    if "DUR" in command:
        return (0, 0, 255)
    return (0, 165, 255)


def main():
    lane_color = "MAVI" if (len(sys.argv) > 1 and sys.argv[1].lower() == "mavi") else "SARI"
    adaptive_light, show_mask, saved = True, False, 0
    hsv_cfg = load_hsv_settings()
    print("hsv_ayar.json:", "bulundu, ölçtüğün eşikler kullanılıyor" if hsv_cfg
          else "yok, varsayılan eşikler kullanılıyor (hsv_ayarla.py ile kendi ortamında ölç)")

    cap = open_camera()
    center_x = get_center_x(WIDTH)
    decider = Decider()
    os.makedirs(MEDIA_DIR, exist_ok=True)
    print("c: renk | b: ışık bonusu | m: maske | s: kaydet | q: çık")
    t_prev, fps = time.time(), 0.0

    while True:
        ok, frame = cap.read()
        if not ok:
            print("Kameradan görüntü alınamadı.")
            break

        lane = detect_lane(frame, lane_color, adaptive_light, hsv_cfg, center_x)
        draw_lane(frame, lane, lane_color, adaptive_light)
        dec = decider.update(lane["offset_px"] if lane["found"] else None, None)

        now = time.time()
        fps = 0.9 * fps + 0.1 / max(now - t_prev, 1e-6) if fps else 1.0 / max(now - t_prev, 1e-6)
        t_prev = now
        cv2.putText(frame, dec["command"], (12, frame.shape[0] - 20), cv2.FONT_HERSHEY_SIMPLEX,
                    1.1, (0, 0, 0), 6)
        cv2.putText(frame, dec["command"], (12, frame.shape[0] - 20), cv2.FONT_HERSHEY_SIMPLEX,
                    1.1, command_color(dec["command"]), 3)
        cv2.putText(frame, f"{fps:.0f} FPS", (frame.shape[1] - 110, 28), cv2.FONT_HERSHEY_SIMPLEX,
                    0.65, (255, 255, 255), 2)

        cv2.imshow("lane_tracker - Serit Takibi", frame)
        if show_mask:
            cv2.imshow("Serit Maskesi (ROI)", lane["mask"])

        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), ord("Q")):
            break
        elif key in (ord("c"), ord("C")):
            lane_color = "MAVI" if lane_color == "SARI" else "SARI"
            print("Serit rengi:", lane_color)
        elif key in (ord("b"), ord("B")):
            adaptive_light = not adaptive_light
            print("Isik bonusu:", "ACIK" if adaptive_light else "KAPALI")
        elif key in (ord("m"), ord("M")):
            show_mask = not show_mask
            if not show_mask:
                cv2.destroyWindow("Serit Maskesi (ROI)")
        elif key in (ord("s"), ord("S")):
            path = os.path.join(MEDIA_DIR, f"serit_ornek_{saved:02d}.png")
            cv2.imwrite(path, frame)
            saved += 1
            print("Kaydedildi:", path)

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
