"""
hsv_ayarla.py : Şerit rengi için HSV eşiklerini kendi ortamında ölçüp hsv_ayar.json dosyasına kaydeder.

Kullanım:
    python hsv_ayarla.py          -> SARI için başlar
    python hsv_ayarla.py mavi     -> MAVI için başlar

Nasıl kullanılır:
    1) Bandı kameraya göster.
    2) 'a' tuşu: tıkladığın noktalardan önerilen eşikleri kaydırıcılara uygular.
    3) Kaydırıcıları elle ince ayarla.
    4) 'w' tuşu: eşikleri hsv_ayar.json dosyasına kaydeder.

Tuşlar:
    a : tıklanan örneklerden eşik öner      r : örnekleri sıfırla
    c : renk değiştir (SARI <-> MAVI)       w : hsv_ayar.json'a kaydet
    q : çık
"""
import json
import os
import sys

import cv2
import numpy as np

from calibrate import CAMERA_INDEX, HEIGHT, WIDTH

HSV_FILE = "hsv_ayar.json"
DEFAULTS = {
    "SARI": {"h_min": 16, "h_max": 38, "s_min": 95, "v_min": 95},
    "MAVI": {"h_min": 95, "h_max": 132, "s_min": 95, "v_min": 95},
}
PATCH = 5        
WIN = "hsv_ayarla"


def suggest_range(h_vals, s_vals, v_vals, margin_h=3, margin_s=20, margin_v=30):
    """Örnek piksellerin HSV dağılımından eşik önerir (uç değerlere karşı yüzdelik kullanır)."""
    h_vals, s_vals, v_vals = (np.asarray(x, dtype=float) for x in (h_vals, s_vals, v_vals))
    return {
        "h_min": int(max(0, np.floor(np.percentile(h_vals, 2)) - margin_h)),
        "h_max": int(min(179, np.ceil(np.percentile(h_vals, 98)) + margin_h)),
        "s_min": int(max(20, np.percentile(s_vals, 5) - margin_s)),
        "v_min": int(max(20, np.percentile(v_vals, 5) - margin_v)),
    }


def load_config(path=HSV_FILE):
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def save_config(color, values, path=HSV_FILE):
    cfg = load_config(path)
    cfg[color] = {k: int(v) for k, v in values.items()}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    return cfg


def main():
    color = "MAVI" if (len(sys.argv) > 1 and sys.argv[1].lower() == "mavi") else "SARI"
    samples = []          
    state = {"hsv": None}

    cap = cv2.VideoCapture(CAMERA_INDEX)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, HEIGHT)
    cap.set(cv2.CAP_PROP_AUTOFOCUS, 0)

    cv2.namedWindow(WIN)
    for name, maxv in (("H min", 179), ("H max", 179), ("S min", 255), ("V min", 255)):
        cv2.createTrackbar(name, WIN, 0, maxv, lambda _: None)

    def apply_values(vals):
        cv2.setTrackbarPos("H min", WIN, vals["h_min"])
        cv2.setTrackbarPos("H max", WIN, vals["h_max"])
        cv2.setTrackbarPos("S min", WIN, vals["s_min"])
        cv2.setTrackbarPos("V min", WIN, vals["v_min"])

    def current_values():
        return {"h_min": cv2.getTrackbarPos("H min", WIN), "h_max": cv2.getTrackbarPos("H max", WIN),
                "s_min": cv2.getTrackbarPos("S min", WIN), "v_min": cv2.getTrackbarPos("V min", WIN)}

    def start_values(c):
        return load_config().get(c, DEFAULTS[c])

    def on_mouse(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN and state["hsv"] is not None:
            hsv = state["hsv"]
            patch = hsv[max(0, y - PATCH):y + PATCH + 1, max(0, x - PATCH):x + PATCH + 1].reshape(-1, 3)
            samples.extend(patch.tolist())
            med = np.median(patch, axis=0).astype(int)
            print(f"Örnek eklendi ({x},{y}): H={med[0]} S={med[1]} V={med[2]}  | toplam {len(samples)} piksel")

    cv2.setMouseCallback(WIN, on_mouse)
    apply_values(start_values(color))
    print(f"Renk: {color}. Bandın üstüne tıkla, 'a' ile öneri al, 'w' ile kaydet, 'q' çık.")

    while True:
        ok, frame = cap.read()
        if not ok:
            print("Kameradan görüntü alınamadı.")
            break
        blurred = cv2.GaussianBlur(frame, (5, 5), 0)
        hsv = cv2.cvtColor(blurred, cv2.COLOR_BGR2HSV)
        state["hsv"] = hsv

        v = current_values()
        lower = np.array([v["h_min"], v["s_min"], v["v_min"]], dtype=np.uint8)
        upper = np.array([v["h_max"], 255, 255], dtype=np.uint8)
        mask = cv2.inRange(hsv, lower, upper)
        coverage = 100.0 * np.count_nonzero(mask) / mask.size

        view = frame.copy()
        view[mask > 0] = (0, 255, 0)                       # eşleşen pikselleri yeşil boya
        view = cv2.addWeighted(frame, 0.5, view, 0.5, 0)
        info = [f"Renk: {color}  H:{v['h_min']}-{v['h_max']}  S>={v['s_min']}  V>={v['v_min']}",
                f"Maske doluluk: %{coverage:.1f}  | Ornek piksel: {len(samples)}"]
        y = 28
        for ln in info:
            cv2.putText(view, ln, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 0, 0), 4)
            cv2.putText(view, ln, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2)
            y += 26
        cv2.imshow(WIN, view)
        cv2.imshow("Maske (beyaz = secilen)", mask)

        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), ord("Q")):
            break
        elif key in (ord("a"), ord("A")):
            if len(samples) < 20:
                print("Önce bandın üstüne birkaç kez tıkla (en az 3-4 nokta).")
            else:
                arr = np.array(samples)
                sug = suggest_range(arr[:, 0], arr[:, 1], arr[:, 2])
                apply_values(sug)
                print("Önerilen eşikler uygulandı:", sug)
        elif key in (ord("r"), ord("R")):
            samples.clear()
            print("Örnekler sıfırlandı.")
        elif key in (ord("c"), ord("C")):
            color = "MAVI" if color == "SARI" else "SARI"
            samples.clear()
            apply_values(start_values(color))
            print("Renk:", color)
        elif key in (ord("w"), ord("W")):
            save_config(color, current_values())
            print(f"Kaydedildi: {HSV_FILE} ({color}: {current_values()})")

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
