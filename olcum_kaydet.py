"""
olcum_kaydet.py : QR mesafe ölçümlerini 30 kare üzerinden alır, ortalama ve standart sapmayı
                  olcum_tablosu.csv dosyasına ekler.

Kullanım:
    python olcum_kaydet.py istenilen değer(x)                   -> gerçek mesafe x cm, calibration.npz
    python olcum_kaydet.py ozet                                 -> tabloyu ve fx doğrulamasını yazdır

Tuşlar (kamera penceresi): SPACE = 30 karelik ölçümü başlat | q = çık
"""
import csv
import datetime
import os
import sys

import cv2
import numpy as np

from qr_pose import (MAX_REPROJ_PX, QR_BOYUT_MM, load_calibration, make_detector,
                     open_camera, pose_from_corners)

CSV_FILE = "olcum_tablosu.csv"
N_FRAMES = 30
FIELDS = ["tarih_saat", "kalibrasyon", "gercek_cm", "n", "z_ort_cm", "z_std_cm",
          "mesafe_ort_cm", "mesafe_std_cm", "hata_cm", "hata_yuzde", "yan_kayma_cm",
          "yaw_ort_der", "reproj_ort_px", "not"]


def stats_from_samples(samples, gercek_cm, calib_name):
    """samples: pose_from_corners sonuçlarının listesi. CSV satırı (sözlük) döner."""
    z = np.array([s["depth_mm"] for s in samples]) / 10.0
    d = np.array([s["distance_mm"] for s in samples]) / 10.0
    lat = np.array([s["lateral_mm"] for s in samples]) / 10.0
    yaw = np.array([s["yaw_deg"] for s in samples])
    rp = np.array([s["reproj_px"] for s in samples])
    n = len(samples)
    z_ort = float(z.mean())
    return {
        "tarih_saat": datetime.datetime.now().strftime("%d.%m.%Y %H:%M"),
        "kalibrasyon": calib_name, "gercek_cm": f"{gercek_cm:.1f}", "n": n,
        "z_ort_cm": f"{z_ort:.2f}", "z_std_cm": f"{z.std(ddof=1) if n > 1 else 0:.3f}",
        "mesafe_ort_cm": f"{d.mean():.2f}", "mesafe_std_cm": f"{d.std(ddof=1) if n > 1 else 0:.3f}",
        "hata_cm": f"{z_ort - gercek_cm:+.2f}", "hata_yuzde": f"{(z_ort - gercek_cm) / gercek_cm * 100:+.2f}",
        "yan_kayma_cm": f"{lat.mean():+.1f}", "yaw_ort_der": f"{yaw.mean():+.1f}",
        "reproj_ort_px": f"{rp.mean():.2f}", "not": "",
    }


def append_row(row, path=CSV_FILE):
    new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in FIELDS})


def _f(x):
    try:
        return float(str(x).replace(",", ".").replace("+", ""))
    except ValueError:
        return None


def summarize(path=CSV_FILE):
    """Her kalibrasyon için hata özeti ve fx doğrulaması yazdırır."""
    if not os.path.exists(path):
        sys.exit(f"{path} yok. Önce ölçüm al: python olcum_kaydet.py <gercek_cm>")
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    groups = {}
    for r in rows:
        groups.setdefault(r["kalibrasyon"], []).append(r)

    for calib, rs in groups.items():
        rs.sort(key=lambda r: _f(r["gercek_cm"]) or 0)
        print(f"\n=== {calib} ===")
        print(f"{'gercek':>7} {'Z_ort':>7} {'Z_std':>6} {'hata_cm':>8} {'hata_%':>7} {'n':>3}")
        ratios, perc = [], []
        for r in rs:
            g, z = _f(r["gercek_cm"]), _f(r["z_ort_cm"])
            if g is None or z is None:
                continue
            hc, hp = z - g, (z - g) / g * 100
            ratios.append(g / z)
            perc.append(hp)
            std = _f(r["z_std_cm"])
            print(f"{g:7.1f} {z:7.2f} {('%.3f' % std) if std is not None else '   -':>6} "
                  f"{hc:+8.2f} {hp:+7.2f} {r['n'] or '-':>3}")
        if perc:
            print(f"  ölçüm sayısı: {len(perc)} | ortalama |hata|: %{np.mean(np.abs(perc)):.2f} "
                  f"| en büyük |hata|: %{np.max(np.abs(perc)):.2f}")
        if os.path.exists(calib) and ratios:
            fx = float(np.load(calib)["camera_matrix"][0, 0])
            r_mean = float(np.mean(ratios))
            print(f"  fx (kalibrasyon): {fx:.1f} | cetvele göre fx_etkin ≈ {fx * r_mean:.1f} "
                  f"(Z fx ile orantılı: fx_etkin = fx × ortalama(gercek/Z))")
    print("\nNot: 3-4 ölçümle sonuç kesin değildir; 6-8 mesafe ve her mesafede 30 kare önerilir.")


def collect(gercek_cm, calib_file):
    K, dist, calib_size = load_calibration(calib_file)
    cap = open_camera(calib_size)
    detector = make_detector()
    name = os.path.basename(calib_file)
    samples, collecting = [], False
    print(f"Gerçek mesafe: {gercek_cm} cm | kalibrasyon: {name} | QR: {QR_BOYUT_MM} mm")
    print("QR'ı yerine koy, SPACE ile 30 karelik ölçümü başlat. q: çık")

    while True:
        ok, frame = cap.read()
        if not ok:
            print("Kameradan görüntü alınamadı.")
            break
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        _, pts, _ = detector.detectAndDecode(gray)
        pose = None
        if pts is not None and np.asarray(pts).size >= 8:
            corners = np.asarray(pts, dtype=np.float32).reshape(4, 2)
            pose = pose_from_corners(corners, K, dist, QR_BOYUT_MM)
            cv2.polylines(frame, [corners.astype(int).reshape(-1, 1, 2)], True, (0, 255, 0), 2)
        good = pose is not None and pose["reproj_px"] <= MAX_REPROJ_PX

        if collecting and good:
            samples.append(pose)

        lines = [f"Gercek: {gercek_cm} cm | {name}"]
        if good:
            lines.append(f"Z: {pose['depth_mm'] / 10:.2f} cm | Mesafe: {pose['distance_mm'] / 10:.2f} cm")
        else:
            lines.append("QR yok / guvenilmez")
        lines.append(f"Olcum: {len(samples)}/{N_FRAMES}" if collecting else "SPACE: olcumu baslat")
        y = 28
        for ln in lines:
            cv2.putText(frame, ln, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 4)
            cv2.putText(frame, ln, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                        (0, 255, 0) if good else (0, 0, 255), 2)
            y += 28
        cv2.imshow("olcum_kaydet", frame)

        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), ord("Q")):
            break
        if key == ord(" ") and not collecting:
            collecting, samples = True, []
        if collecting and len(samples) >= N_FRAMES:
            row = stats_from_samples(samples, gercek_cm, name)
            append_row(row)
            print("Kaydedildi:", {k: row[k] for k in ("gercek_cm", "n", "z_ort_cm", "z_std_cm",
                                                       "hata_cm", "hata_yuzde", "yan_kayma_cm")})
            break

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Kullanım: python olcum_kaydet.py <gercek_cm> [kalibrasyon.npz]  |  python olcum_kaydet.py ozet")
    if sys.argv[1].lower() == "ozet":
        summarize()
    else:
        collect(float(sys.argv[1].replace(",", ".")),
                sys.argv[2] if len(sys.argv) > 2 else "calibration.npz")
