"""
serit_olcum.py : Işık değişiminde şerit tespitini SAYIYLA ölçer (Bonus kanıtı).

Şerit rengi için:  --renk mavi   (varsayılan SARI)
Kullanım:
    python serit_olcum.py <etiket> <sabit|adaptif> [--beklenen PX] [--renk mavi]
    python serit_olcum.py ozet
Tuşlar: SPACE = ölçümü başlat | q = çık
"""
import csv
import datetime
import os
import sys

import cv2
import numpy as np

from calibrate import CAMERA_INDEX, HEIGHT, WIDTH
from lane_tracker import detect_lane, get_center_x, load_hsv_settings

CSV_FILE = "serit_olcum.csv"
N_FRAMES = 90
TOL_PX = 40            # beklenen sapmadan bu kadar uzaksa "yanlış yerde" sayılır
FIELDS = ["tarih_saat", "etiket", "mod", "renk", "n_kare", "bulundu_yuzde", "dogru_yuzde",
          "offset_ort_px", "offset_std_px", "ortam_V", "beklenen_px"]


def evaluate(frames, mode, color, hsv_cfg, center_x, expected_px=None):
    """Kare listesini işler; özet sözlüğü döner. (Kamerasız test edilebilsin diye ayrı fonksiyon.)"""
    adaptive = (mode == "adaptif")
    offsets, v_vals = [], []
    for f in frames:
        lane = detect_lane(f, color, adaptive, hsv_cfg, center_x)
        h = f.shape[0]
        roi = f[int(h * 0.5):, :]
        v_vals.append(float(np.median(cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)[:, :, 2])))
        offsets.append(lane["offset_px"] if lane["found"] else None)

    n = len(frames)
    found = [o for o in offsets if o is not None]
    off_mean = float(np.mean(found)) if found else float("nan")
    off_std = float(np.std(found, ddof=1)) if len(found) > 1 else 0.0
    ref = expected_px if expected_px is not None else off_mean
    correct = [o for o in found if abs(o - ref) <= TOL_PX]
    return {
        "n_kare": n, "bulundu_yuzde": 100.0 * len(found) / n,
        "dogru_yuzde": 100.0 * len(correct) / n if not np.isnan(ref) else 0.0,
        "offset_ort_px": off_mean, "offset_std_px": off_std,
        "ortam_V": float(np.mean(v_vals)), "beklenen_px": ref,
    }


def append_row(label, mode, color, res, path=CSV_FILE):
    new = not os.path.exists(path)
    row = {"tarih_saat": datetime.datetime.now().strftime("%d.%m.%Y %H:%M"), "etiket": label,
           "mod": mode, "renk": color, "n_kare": res["n_kare"],
           "bulundu_yuzde": f"{res['bulundu_yuzde']:.1f}", "dogru_yuzde": f"{res['dogru_yuzde']:.1f}",
           "offset_ort_px": f"{res['offset_ort_px']:+.1f}", "offset_std_px": f"{res['offset_std_px']:.1f}",
           "ortam_V": f"{res['ortam_V']:.0f}", "beklenen_px": f"{res['beklenen_px']:+.1f}"}
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)


def summarize(path=CSV_FILE):
    if not os.path.exists(path):
        sys.exit(f"{path} yok. Önce ölçüm al (dosyanın başındaki kullanıma bak).")
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    print(f"{'ortam':<14} {'yontem':<8} {'ortam_V':>7} {'bulundu_%':>10} {'dogru_%':>8} {'offset_ort':>11} {'std':>6}")
    for r in sorted(rows, key=lambda r: (r["etiket"], r["mod"])):
        print(f"{r['etiket']:<14} {r['mod']:<8} {r['ortam_V']:>7} {r['bulundu_yuzde']:>10} "
              f"{r['dogru_yuzde']:>8} {r['offset_ort_px']:>11} {r['offset_std_px']:>6}")
    print(f"\n(dogru_% = sapması beklenen değerden +-{TOL_PX} px içinde olan karelerin oranı)")


def collect(label, mode, color, expected):
    cap = cv2.VideoCapture(CAMERA_INDEX)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, HEIGHT)
    cap.set(cv2.CAP_PROP_AUTOFOCUS, 0)
    hsv_cfg, center_x = load_hsv_settings(), get_center_x(WIDTH)
    adaptive = (mode == "adaptif")
    frames, collecting = [], False
    print(f"Ortam: {label} | yöntem: {mode} | renk: {color} | beklenen: {expected}")
    print("Bandı ve kamerayı sabitle. SPACE: 90 karelik ölçümü başlat | q: çık")

    while True:
        ok, frame = cap.read()
        if not ok:
            print("Kameradan görüntü alınamadı.")
            break
        lane = detect_lane(frame, color, adaptive, hsv_cfg, center_x)
        view = frame.copy()
        if lane["found"]:
            cv2.drawContours(view, [lane["contour"]], -1, (0, 255, 255), 2)
        msg = f"{label} | {mode} | " + (f"sapma {lane['offset_px']:+d} px" if lane["found"] else "serit YOK")
        msg2 = f"Olcum: {len(frames)}/{N_FRAMES}" if collecting else "SPACE: olcumu baslat"
        for i, ln in enumerate((msg, msg2)):
            cv2.putText(view, ln, (10, 30 + 28 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 4)
            cv2.putText(view, ln, (10, 30 + 28 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                        (0, 255, 0) if lane["found"] else (0, 0, 255), 2)
        cv2.imshow("serit_olcum", view)

        if collecting:
            frames.append(frame.copy())
        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), ord("Q")):
            break
        if key == ord(" ") and not collecting:
            collecting, frames = True, []
        if collecting and len(frames) >= N_FRAMES:
            res = evaluate(frames, mode, color, hsv_cfg, center_x, expected)
            append_row(label, mode, color, res)
            print(f"\nKaydedildi: bulundu %{res['bulundu_yuzde']:.1f} | doğru %{res['dogru_yuzde']:.1f} | "
                  f"offset ort. {res['offset_ort_px']:+.1f} px (std {res['offset_std_px']:.1f}) | ortam V {res['ortam_V']:.0f}")
            if expected is None:
                print(f"--> Bu değeri not et: sonraki ölçümlerde  --beklenen {res['offset_ort_px']:.0f}")
            break

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    if args[0].lower() == "ozet":
        summarize()
        sys.exit()
    if len(args) < 2 or args[1].lower() not in ("sabit", "adaptif"):
        sys.exit("Kullanım: python serit_olcum.py <etiket> <sabit|adaptif> [--beklenen PX] [--renk mavi]")
    expected = float(args[args.index("--beklenen") + 1]) if "--beklenen" in args else None
    color = "MAVI" if ("--renk" in args and args[args.index("--renk") + 1].lower() == "mavi") else "SARI"
    collect(args[0], args[1].lower(), color, expected)
