"""
agv_karar.py : Kural tabanlı karar mekanizması (SİMÜLASYON).

Görüntü işlemeden gelen iki sayıyı komut metnine çevirir:
    - şerit sapması (piksel)  -> KOMUT: DUZ ILERLE / SAGA DON / SOLA DON
    - QR derinliği (cm)       -> DURUM: PALETE YAKLASILDI - YAVASLA / DUR

DİKKAT: Bu bir simülasyondur. Gerçek bir motor sürücüsüne bağlı değildir, sadece ekrana komut yazar.

Kurallar:
    Sapma  >  +30 px  -> SAGA DON
    Sapma  <  -30 px  -> SOLA DON
    |Sapma| <= 30 px  -> DUZ ILERLE
    Şerit yok         -> SERIT YOK - DUR        (güvenlik için eklendi)
    QR derinliği < 25 cm -> YAVASLA / DUR       (28 cm üstüne çıkınca kalkar)

İki küçük ekleme, komutların titremesini önlemek içindir:
    - Onay (CONFIRM_FRAMES): yeni komut üst üste 3 kare gelirse geçerli olur.
    - Histerezis: 25 cm'de uyarı açılır, 28 cm'nin üstüne çıkınca kapanır
      (sınır değerde sürekli açılıp kapanmasın).

Test:  python agv_karar.py
"""

DEADBAND_PX = 30          # bu değerin içinde "düz ilerle"
STOP_ENTER_CM = 25.0      # bunun altına inince yaklaşma uyarısı açılır
STOP_EXIT_CM = 28.0       # bunun üstüne çıkınca uyarı kapanır (histerezis)
CONFIRM_FRAMES = 3        # komut değişimi için gereken ardışık kare sayısı


def lane_command(offset_px, deadband_px=DEADBAND_PX):
    """Tek karelik ham kural. offset_px: (+) şerit görüntü merkezinin sağında."""
    if offset_px is None:
        return "SERIT YOK - DUR"
    if offset_px > deadband_px:
        return "SAGA DON"
    if offset_px < -deadband_px:
        return "SOLA DON"
    return "DUZ ILERLE"


class Decider:
    """Kareden kareye komut durumunu tutar (onay + histerezis)."""

    def __init__(self, deadband_px=DEADBAND_PX, stop_enter_cm=STOP_ENTER_CM,
                 stop_exit_cm=STOP_EXIT_CM, confirm_frames=CONFIRM_FRAMES):
        self.deadband_px = deadband_px
        self.stop_enter_cm = stop_enter_cm
        self.stop_exit_cm = stop_exit_cm
        self.confirm_frames = max(1, confirm_frames)
        self.cmd = None          # şu an geçerli komut
        self._pending = None     # onay bekleyen komut
        self._count = 0
        self.close = False       # palete yaklaşıldı mı

    def update(self, offset_px, qr_depth_cm):
        """offset_px: şerit sapması (px) ya da None. qr_depth_cm: QR derinliği (cm) ya da None."""
        raw = lane_command(offset_px, self.deadband_px)

        if self.cmd is None or raw == self.cmd:
            if self.cmd is None:
                self.cmd = raw
            self._pending, self._count = None, 0
        elif raw == self._pending:
            self._count += 1
            if self._count >= self.confirm_frames:
                self.cmd, self._pending, self._count = raw, None, 0
        else:
            self._pending, self._count = raw, 1
            if self.confirm_frames <= 1:
                self.cmd, self._pending, self._count = raw, None, 0

        if qr_depth_cm is not None:        # QR görünmüyorsa son durum korunur
            if not self.close and qr_depth_cm < self.stop_enter_cm:
                self.close = True
            elif self.close and qr_depth_cm > self.stop_exit_cm:
                self.close = False

        return {
            "command": "KOMUT: " + self.cmd,
            "status": "DURUM: PALETE YAKLASILDI - YAVASLA / DUR" if self.close else "DURUM: NORMAL",
            "raw_command": raw,
            "close": self.close,
        }


if __name__ == "__main__":
    # Kendi kendine test: kuralların doğru çalıştığını kontrol eder
    assert lane_command(0) == "DUZ ILERLE"
    assert lane_command(30) == "DUZ ILERLE" and lane_command(-30) == "DUZ ILERLE"
    assert lane_command(31) == "SAGA DON" and lane_command(-31) == "SOLA DON"
    assert lane_command(None) == "SERIT YOK - DUR"

    d = Decider()
    assert d.update(0, None)["command"] == "KOMUT: DUZ ILERLE"          # ilk komut hemen geçerli
    assert d.update(80, None)["command"] == "KOMUT: DUZ ILERLE"          # 1. kare: henüz onaylanmadı
    assert d.update(80, None)["command"] == "KOMUT: DUZ ILERLE"          # 2. kare
    assert d.update(80, None)["command"] == "KOMUT: SAGA DON"            # 3. kare: onaylandı
    assert d.update(0, None)["command"] == "KOMUT: SAGA DON"             # tek kare titreme komutu bozmaz

    d = Decider()
    d.update(0, 40)
    assert d.update(0, 24.9)["close"] is True        # 25 cm altı: uyarı açılır
    assert d.update(0, 26.5)["close"] is True        # 25-28 arası: açık kalır (histerezis)
    assert d.update(0, 28.5)["close"] is False       # 28 cm üstü: kapanır
    assert d.update(0, None)["close"] is False       # QR yok: durum korunur
    print("agv_karar.py: tüm testler geçti")
