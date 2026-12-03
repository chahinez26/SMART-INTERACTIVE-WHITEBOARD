"""
detection_skin.py  --  Détection de la main par couleur de peau (YCrCb)

Même interface que detection.py et detection_hand.py :
    detector = SkinDetector()
    pos = detector.detect(frame)   # frame BGR (480, 640, 3)
                                   # pos : (x, y) du bout du doigt en pixels caméra, ou None
    detector.found                 # True/False pour le voyant vert/rouge
    detector.state                 # TRACKING / HOLDING / LOST / BAD_FRAME
    detector.last_mask             # masque booléen de la peau (vue caméra/masque)

Pipeline :
    BGR -> YCrCb (NumPy) -> seuillage peau -> [différence avec le fond] -> ROI
        -> ouverture/fermeture -> plus grande composante -> bout du doigt
        -> stabilisation (lissage, tolérance à la perte, rejet des sauts)

Pourquoi YCrCb : la luminosité est dans Y, la couleur dans Cr/Cb. La peau de
toutes les carnations se regroupe dans une petite zone du plan (Cr, Cb), ce qui
rend le seuillage plus robuste qu'en RGB.

Test autonome : python detection_skin.py
    c = calibrer la peau sur le carré central   b = mémoriser le fond (sans main)
    s = sauvegarder dans config.json            q = quitter
"""

import json
import math
import os
import numpy as np

CONFIG_PATH = "config.json"
CONFIG_KEY = "detection_skin"

DEFAULT_PARAMS = {
    "y_low": 40,   "y_high": 255,
    "cr_low": 133, "cr_high": 173,     # valeurs classiques (Chai & Ngan) : à régler
    "cb_low": 77,  "cb_high": 127,
    "kernel": 5,           # taille du noyau morphologique (impair)
    "min_area": 400,       # surface minimale de la main (pixels)
    "bg_threshold": 25,    # écart minimal au fond pour être « nouveau » (si fond mémorisé)
    "tip_mode": "entry",   # "entry" | "top" | "centroid"
    "alpha": 0.5,          # lissage exponentiel
    "max_lost": 5,         # frames où l'on garde la dernière position
    "max_jump": 200.0,     # saut maximal accepté (pixels / frame)
    "roi": None,           # (x0, y0, x1, y1) zone utile, ex. la zone du tableau
}

TRACKING, HOLDING, LOST, BAD_FRAME = "TRACKING", "HOLDING", "LOST", "BAD_FRAME"


# ----------------------------------------------------------------------
# 1. Conversion BGR -> YCrCb (NumPy, norme ITU-R BT.601 comme OpenCV)
# ----------------------------------------------------------------------
def bgr_to_ycrcb(img):
    """Y = 0.299R + 0.587G + 0.114B ; Cr = (R-Y)*0.713 + 128 ; Cb = (B-Y)*0.564 + 128."""
    b = img[..., 0].astype(np.float32)
    g = img[..., 1].astype(np.float32)
    r = img[..., 2].astype(np.float32)
    y = 0.299 * r + 0.587 * g + 0.114 * b
    cr = (r - y) * 0.713 + 128.0
    cb = (b - y) * 0.564 + 128.0
    out = np.stack([y, cr, cb], axis=2)
    return np.clip(out, 0, 255).astype(np.uint8)


# ----------------------------------------------------------------------
# 2. Masque de peau
# ----------------------------------------------------------------------
def skin_mask(ycrcb, lo, hi):
    """Masque booléen : lo <= (Y, Cr, Cb) <= hi sur les trois canaux."""
    y, cr, cb = ycrcb[..., 0], ycrcb[..., 1], ycrcb[..., 2]
    return ((y >= lo[0]) & (y <= hi[0]) &
            (cr >= lo[1]) & (cr <= hi[1]) &
            (cb >= lo[2]) & (cb <= hi[2]))


# ----------------------------------------------------------------------
# 3. Morphologie binaire (NumPy)
# ----------------------------------------------------------------------
def erode(mask, k=3):
    p = k // 2
    pad = np.pad(mask, p, mode="constant", constant_values=False)
    h, w = mask.shape
    out = np.ones_like(mask)
    for dy in range(k):
        for dx in range(k):
            out &= pad[dy:dy + h, dx:dx + w]
    return out


def dilate(mask, k=3):
    p = k // 2
    pad = np.pad(mask, p, mode="constant", constant_values=False)
    h, w = mask.shape
    out = np.zeros_like(mask)
    for dy in range(k):
        for dx in range(k):
            out |= pad[dy:dy + h, dx:dx + w]
    return out


def clean_mask(mask, k=5):
    """Ouverture (enlève les points isolés) puis fermeture (rebouche les trous)."""
    m = dilate(erode(mask, k), k)
    return erode(dilate(m, k), k)


# ----------------------------------------------------------------------
# 4. Plus grande composante connexe (la main)
# ----------------------------------------------------------------------
def largest_blob(mask, min_area):
    """
    Garde seulement la plus grande région connexe (8-connexité) : la main.
    Utilise cv2.connectedComponentsWithStats (étiquetage de composantes connexes).
    Renvoie un masque booléen, ou None si aucune région n'atteint min_area.
    """
    import cv2
    n, labels, stats, _ = cv2.connectedComponentsWithStats(
        mask.astype(np.uint8), connectivity=8)
    if n <= 1:
        return None
    areas = stats[1:, cv2.CC_STAT_AREA]
    k = int(np.argmax(areas)) + 1
    if areas[k - 1] < min_area:
        return None
    return labels == k


# ----------------------------------------------------------------------
# 5. Bout du doigt
# ----------------------------------------------------------------------
def fingertip(blob, mode="entry", band=0.05):
    """
    Position du bout du doigt dans la région 'blob' (masque booléen).

    "entry"    : le bras entre dans l'image par un bord ; le bout du doigt est le point
                 de la main le plus éloigné de cette entrée (fonctionne bras venant de
                 la gauche, de la droite ou du bas). Sans contact avec un bord : "top".
    "top"      : point le plus haut (main venant du bas).
    "centroid" : centre de gravité de la main (simple mais moins précis).

    On moyenne les pixels les plus extrêmes (bande de 'band' = 5 % de la distance)
    au lieu d'un seul pixel, ce qui réduit le bruit.
    """
    ys, xs = np.nonzero(blob)
    if xs.size == 0:
        return None
    h, w = blob.shape

    if mode == "centroid":
        return float(xs.mean()), float(ys.mean())

    if mode == "entry":
        border = (xs <= 2) | (xs >= w - 3) | (ys <= 2) | (ys >= h - 3)
        if border.any():
            ex, ey = xs[border].mean(), ys[border].mean()
            d = (xs - ex) ** 2 + (ys - ey) ** 2
            sel = d >= (1.0 - band) ** 2 * d.max()
            return float(xs[sel].mean()), float(ys[sel].mean())
        mode = "top"      # pas de contact avec un bord

    # mode "top"
    ymin = ys.min()
    sel = ys <= ymin + max(3, int(band * (ys.max() - ymin + 1)))
    return float(xs[sel].mean()), float(ys[sel].mean())


# ----------------------------------------------------------------------
# 6. Stabilisation
# ----------------------------------------------------------------------
class PointerStabilizer:
    """Lissage exponentiel + tolérance à la perte + rejet des sauts isolés."""

    def __init__(self, alpha=0.5, max_lost=5, max_jump=200.0, confirm=3):
        self.alpha, self.max_lost = alpha, max_lost
        self.max_jump, self.confirm = max_jump, confirm
        self.reset()

    def reset(self):
        self.pos, self.lost, self._outliers = None, 0, 0

    def update(self, raw):
        if raw is None:
            self._outliers = 0
            self.lost += 1
            if self.pos is not None and self.lost <= self.max_lost:
                return self.pos, HOLDING
            self.pos = None
            return None, LOST
        self.lost = 0
        if self.pos is None:
            self.pos = raw
            return self.pos, TRACKING
        if math.hypot(raw[0] - self.pos[0], raw[1] - self.pos[1]) > self.max_jump:
            self._outliers += 1
            if self._outliers < self.confirm:
                return self.pos, HOLDING
            self.pos, self._outliers = raw, 0
            return self.pos, TRACKING
        self._outliers = 0
        a = self.alpha
        self.pos = (a * raw[0] + (1 - a) * self.pos[0],
                    a * raw[1] + (1 - a) * self.pos[1])
        return self.pos, TRACKING


def validate_frame(frame):
    return (isinstance(frame, np.ndarray) and frame.ndim == 3 and frame.shape[2] == 3
            and frame.dtype == np.uint8 and frame.shape[0] > 0 and frame.shape[1] > 0)


# ----------------------------------------------------------------------
# 7. Détecteur complet
# ----------------------------------------------------------------------
class SkinDetector:
    def __init__(self, config_path=CONFIG_PATH, **overrides):
        self.config_path = config_path
        self.params = dict(DEFAULT_PARAMS)
        self.load()
        self.params.update(overrides)
        self.stab = PointerStabilizer(self.params["alpha"], self.params["max_lost"],
                                      self.params["max_jump"])
        self.found = False
        self.state = LOST
        self.last_mask = None          # masque de peau nettoyé
        self.last_blob = None          # la main seule (plus grande région)
        self.last_landmarks = None     # compat. : liste vide (pas de landmarks ici)
        self._background = None        # image de fond (float32) ou None

    # --- paramètres ---
    @property
    def lo(self):
        p = self.params
        return (p["y_low"], p["cr_low"], p["cb_low"])

    @property
    def hi(self):
        p = self.params
        return (p["y_high"], p["cr_high"], p["cb_high"])

    def set_params(self, **kw):
        self.params.update(kw)
        self.stab.alpha = self.params["alpha"]
        self.stab.max_lost = self.params["max_lost"]
        self.stab.max_jump = self.params["max_jump"]

    def load(self):
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    self.params.update(json.load(f).get(CONFIG_KEY, {}))
            except (json.JSONDecodeError, OSError):
                pass

    def save(self):
        """Écrit la clé 'detection_skin' sans toucher aux clés des autres membres."""
        cfg = {}
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
            except (json.JSONDecodeError, OSError):
                cfg = {}
        cfg[CONFIG_KEY] = self.params
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)

    # --- aides à la calibration de la peau ---
    def set_background(self, frame):
        """Mémorise le fond SANS main : seuls les pixels qui changent seront retenus."""
        if validate_frame(frame):
            self._background = frame.astype(np.float32)

    def clear_background(self):
        self._background = None

    def calibrate_from_patch(self, frame, box, k=2.5):
        """
        Règle Y/Cr/Cb à partir d'un carré (x0, y0, x1, y1) posé sur la peau :
        plage = moyenne +/- k * écart-type de chaque canal.
        """
        x0, y0, x1, y1 = box
        patch = bgr_to_ycrcb(frame)[y0:y1, x0:x1].reshape(-1, 3).astype(np.float32)
        if patch.shape[0] < 20:
            return False
        m, s = patch.mean(axis=0), patch.std(axis=0)
        lo = np.clip(m - k * np.maximum(s, 3.0), 0, 255).astype(int)
        hi = np.clip(m + k * np.maximum(s, 3.0), 0, 255).astype(int)
        self.set_params(y_low=int(lo[0]), y_high=int(hi[0]),
                        cr_low=int(lo[1]), cr_high=int(hi[1]),
                        cb_low=int(lo[2]), cb_high=int(hi[2]))
        return True

    # --- détection ---
    def compute_mask(self, frame):
        mask = skin_mask(bgr_to_ycrcb(frame), self.lo, self.hi)

        if self._background is not None and self._background.shape == frame.shape:
            diff = np.abs(frame.astype(np.float32) - self._background).max(axis=2)
            mask &= diff > self.params["bg_threshold"]

        roi = self.params["roi"]
        if roi is not None:
            x0, y0, x1, y1 = roi
            keep = np.zeros_like(mask)
            keep[y0:y1, x0:x1] = True
            mask &= keep

        return clean_mask(mask, int(self.params["kernel"]))

    def _raw_measure(self, frame):
        mask = self.compute_mask(frame)
        self.last_mask = mask
        self.last_blob = largest_blob(mask, int(self.params["min_area"]))
        if self.last_blob is None:
            return None
        return fingertip(self.last_blob, self.params["tip_mode"])

    def detect(self, frame):
        """frame BGR -> (x, y) du bout du doigt en pixels caméra, ou None. Ne plante jamais."""
        if not validate_frame(frame):
            self.state, self.found = BAD_FRAME, False
            return None
        pos, self.state = self.stab.update(self._raw_measure(frame))
        self.found = self.state in (TRACKING, HOLDING)
        return pos

    def detect_screen(self, frame, calib):
        """Directement en pixels écran (calib.to_screen de la membre 1)."""
        pos = self.detect(frame)
        return None if pos is None else calib.to_screen(*pos)

    def close(self):
        pass      # même interface que HandDetector


# ----------------------------------------------------------------------
# Test autonome
# ----------------------------------------------------------------------
if __name__ == "__main__":
    import cv2

    det = SkinDetector()
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    if not cap.isOpened():
        raise SystemExit("Impossible d'ouvrir la caméra.")

    win = "Skin detection (camera | masque)"
    cv2.namedWindow(win)
    for name, maxv in [("y_low", 255), ("cr_low", 255), ("cr_high", 255),
                       ("cb_low", 255), ("cb_high", 255)]:
        cv2.createTrackbar(name, win, int(det.params[name]), maxv,
                           lambda v, n=name: det.set_params(**{n: v}))
    BOX = (270, 190, 370, 290)      # carré de calibration au centre

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        pos = det.detect(frame)

        view = frame.copy()
        cv2.rectangle(view, BOX[:2], BOX[2:], (255, 255, 0), 1)
        if pos is not None:
            cv2.circle(view, (int(pos[0]), int(pos[1])), 10, (0, 0, 255), 2)
        color = {TRACKING: (0, 255, 0), HOLDING: (0, 165, 255)}.get(det.state, (0, 0, 255))
        cv2.circle(view, (20, 20), 10, color, -1)
        cv2.putText(view, det.state, (40, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

        m = det.last_mask if det.last_mask is not None else np.zeros(frame.shape[:2], bool)
        mask_img = cv2.cvtColor((m * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
        cv2.imshow(win, np.hstack([view, mask_img]))

        k = cv2.waitKey(1) & 0xFF
        if k == ord("q"):
            break
        elif cv2.getWindowProperty(
            win, cv2.WND_PROP_VISIBLE
        ) < 1:
            print("Camera window closed.")
            break
        elif k == ord("c"):
            if det.calibrate_from_patch(frame, BOX):
                print("Peau calibrée :", det.lo, det.hi)
        elif k == ord("b"):
            det.set_background(frame); print("Fond mémorisé (sans main).")
        elif k == ord("n"):
            det.clear_background(); print("Fond effacé.")
        elif k == ord("s"):
            det.save(); print("Sauvegardé dans", det.config_path)

    cap.release()
    cv2.destroyAllWindows()
