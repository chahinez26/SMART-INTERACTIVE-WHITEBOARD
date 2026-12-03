"""
detection.py  --  Membre 2 : détection du pointeur (marqueur coloré)

Interface convenue avec l'équipe :
    detector = Detector()
    pos = detector.detect(frame)   # frame : image BGR (480, 640, 3)
                                   # pos   : (x, y) en pixels caméra, ou None

Pipeline : BGR -> HSV -> masque -> suppression du bruit -> centroïde -> lissage

Échelle HSV (convention OpenCV 8 bits) : H in [0,179], S in [0,255], V in [0,255].
Les étapes de base sont réimplémentées avec NumPy (pas de boucles pixel par pixel).
"""

import json
import os
import numpy as np

CONFIG_PATH = "config.json"

# Valeurs par défaut : marqueur VERT (à régler avec les sliders selon la lumière)
DEFAULT_PARAMS = {
    "h_low": 170, "h_high": 10,     # le rouge « boucle » autour de 0
    "s_low": 120, "s_high": 255,
    "v_low": 70,  "v_high": 255,
    "kernel": 3,          # taille du noyau morphologique (impair)
    "min_area": 30,       # nb minimal de pixels blancs pour accepter la détection
    "alpha": 0.5,         # lissage exponentiel (1 = aucun lissage)
    "max_lost": 5,        # nb de frames où on garde la dernière position
}


# ----------------------------------------------------------------------
# 1. Conversions de couleur (NumPy pur)
# ----------------------------------------------------------------------
def bgr_to_gray(img):
    """BGR -> niveaux de gris (luminance : 0.299 R + 0.587 G + 0.114 B)."""
    b = img[..., 0].astype(np.float32)
    g = img[..., 1].astype(np.float32)
    r = img[..., 2].astype(np.float32)
    return (0.299 * r + 0.587 * g + 0.114 * b).astype(np.uint8)


def bgr_to_hsv(img):
    """
    BGR -> HSV (échelle OpenCV : H 0-179, S 0-255, V 0-255).
    V = max(R,G,B) ; S = (max-min)/max ; H = angle sur le cercle des teintes.
    """
    x = img.astype(np.float32) / 255.0
    b, g, r = x[..., 0], x[..., 1], x[..., 2]

    v = np.max(x, axis=2)
    c = v - np.min(x, axis=2)                      # chroma
    s = np.where(v > 0, c / np.maximum(v, 1e-8), 0.0)

    c_safe = np.maximum(c, 1e-8)
    h = np.zeros_like(v)
    mr = (v == r) & (c > 0)
    mg = (v == g) & (c > 0) & ~mr
    mb = (v == b) & (c > 0) & ~mr & ~mg
    h[mr] = (((g - b) / c_safe)[mr]) % 6.0
    h[mg] = ((b - r) / c_safe)[mg] + 2.0
    h[mb] = ((r - g) / c_safe)[mb] + 4.0
    h = h * 60.0                                   # degrés 0-360

    out = np.empty(img.shape, dtype=np.uint8)
    out[..., 0] = (h / 2.0).astype(np.uint8)       # 0-179
    out[..., 1] = (s * 255.0).astype(np.uint8)
    out[..., 2] = (v * 255.0).astype(np.uint8)
    return out


# ----------------------------------------------------------------------
# 2. Masque (seuillage)
# ----------------------------------------------------------------------
def make_mask(hsv, lo, hi):
    """
    Masque booléen (H, W) : True où lo <= pixel <= hi (sur H, S et V).
    Si lo[0] > hi[0], la teinte « boucle » (cas du rouge : 170..10).
    """
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    if lo[0] <= hi[0]:
        mh = (h >= lo[0]) & (h <= hi[0])
    else:
        mh = (h >= lo[0]) | (h <= hi[0])
    ms = (s >= lo[1]) & (s <= hi[1])
    mv = (v >= lo[2]) & (v <= hi[2])
    return mh & ms & mv


def apply_mask(img, mask):
    """Garde les pixels de img où mask est True, le reste devient noir."""
    out = np.zeros_like(img)
    out[mask] = img[mask]
    return out


# ----------------------------------------------------------------------
# 3. Suppression du bruit (morphologie binaire, NumPy)
# ----------------------------------------------------------------------
def erode(mask, k=3):
    """Érosion : un pixel reste True seulement si tout son voisinage k×k l'est."""
    p = k // 2
    pad = np.pad(mask, p, mode="constant", constant_values=False)
    h, w = mask.shape
    out = np.ones_like(mask)
    for dy in range(k):
        for dx in range(k):
            out &= pad[dy:dy + h, dx:dx + w]
    return out


def dilate(mask, k=3):
    """Dilatation : un pixel devient True si au moins un voisin k×k l'est."""
    p = k // 2
    pad = np.pad(mask, p, mode="constant", constant_values=False)
    h, w = mask.shape
    out = np.zeros_like(mask)
    for dy in range(k):
        for dx in range(k):
            out |= pad[dy:dy + h, dx:dx + w]
    return out


def remove_noise(mask, k=3):
    """Ouverture (érosion puis dilatation) : supprime les petits points isolés."""
    return dilate(erode(mask, k), k)


def clean_mask(mask, k=3):
    """Ouverture puis fermeture : enlève le bruit et rebouche les petits trous."""
    m = remove_noise(mask, k)
    return erode(dilate(m, k), k)


# ----------------------------------------------------------------------
# 4. Centroïde
# ----------------------------------------------------------------------
def centroid(mask, min_area=30):
    """
    Centre de gravité des pixels True : (mean(x), mean(y)).
    Renvoie None si la surface est trop petite (pas de marqueur).
    """
    ys, xs = np.nonzero(mask)
    if xs.size < min_area:
        return None
    return float(xs.mean()), float(ys.mean())


# ----------------------------------------------------------------------
# 5. Détecteur complet avec stabilisation
# ----------------------------------------------------------------------
class Detector:
    """
    Utilisation (main.py) :
        detector = Detector()
        pos = detector.detect(frame)      # (x, y) ou None
    Pour l'interface (Membre 4) : detector.last_mask, detector.found, set_params().
    """

    def __init__(self, config_path=CONFIG_PATH):
        self.config_path = config_path
        self.params = dict(DEFAULT_PARAMS)
        self.load()
        self.last_mask = None     # dernier masque (vue caméra/masque)
        self.found = False        # état pour le voyant vert/rouge
        self._smooth = None       # dernière position lissée
        self._lost = 0            # frames consécutives sans détection

    # --- paramètres ---------------------------------------------------
    @property
    def lo(self):
        p = self.params
        return (p["h_low"], p["s_low"], p["v_low"])

    @property
    def hi(self):
        p = self.params
        return (p["h_high"], p["s_high"], p["v_high"])

    def set_params(self, **kw):
        self.params.update(kw)

    def load(self):
        """Lit la clé « detection » de config.json (sans toucher au reste)."""
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    self.params.update(json.load(f).get("detection", {}))
            except (json.JSONDecodeError, OSError):
                pass

    def save(self):
        """Écrit la clé « detection » en conservant les clés des autres membres."""
        cfg = {}
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
            except (json.JSONDecodeError, OSError):
                cfg = {}
        cfg["detection"] = self.params
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)

    # --- détection ----------------------------------------------------
    def compute_mask(self, frame):
        hsv = bgr_to_hsv(frame)
        mask = make_mask(hsv, self.lo, self.hi)
        return clean_mask(mask, int(self.params["kernel"]))

    def detect(self, frame):
        """frame BGR -> (x, y) en pixels caméra, ou None si pas de marqueur."""
        mask = self.compute_mask(frame)
        self.last_mask = mask
        raw = centroid(mask, int(self.params["min_area"]))

        if raw is None:
            # Marqueur perdu : on garde la dernière position quelques frames
            self._lost += 1
            if self._smooth is not None and self._lost <= self.params["max_lost"]:
                self.found = True
                return self._smooth
            self._smooth = None
            self.found = False
            return None

        self._lost = 0
        self.found = True
        a = self.params["alpha"]
        if self._smooth is None:
            self._smooth = raw
        else:   # lissage exponentiel : réduit le tremblement du pointeur
            self._smooth = (a * raw[0] + (1 - a) * self._smooth[0],
                            a * raw[1] + (1 - a) * self._smooth[1])
        return self._smooth


# ----------------------------------------------------------------------
# 6. Test autonome + sliders de seuils (python detection.py)
#    Touches : s = sauvegarder dans config.json, q = quitter
#    Clic gauche sur l'image : affiche la valeur HSV du pixel (aide au réglage)
# ----------------------------------------------------------------------
if __name__ == "__main__":
    import cv2

    det = Detector()
    print("Paramètres actifs :", det.params)
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    win = "Detection (camera | masque)"
    cv2.namedWindow(win)
    for name, maxv in [("h_low", 179), ("h_high", 179), ("s_low", 255),
                       ("s_high", 255), ("v_low", 255), ("v_high", 255)]:
        cv2.createTrackbar(name, win, int(det.params[name]), maxv,
                           lambda val, n=name: det.set_params(**{n: val}))

    state = {"frame": None}

    def on_mouse(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN and state["frame"] is not None \
                and x < 640 and y < 480:
            print("HSV du pixel", (x, y), "=", bgr_to_hsv(state["frame"])[y, x])

    cv2.setMouseCallback(win, on_mouse)

    while True:
        ok, frame = cap.read()
        if not ok:
            break
        state["frame"] = frame
        pos = det.detect(frame)

        view = frame.copy()
        if pos is not None:
            cv2.circle(view, (int(pos[0]), int(pos[1])), 8, (0, 0, 255), 2)
        color = (0, 255, 0) if det.found else (0, 0, 255)
        cv2.circle(view, (20, 20), 10, color, -1)

        mask_img = cv2.cvtColor((det.last_mask * 255).astype(np.uint8),
                                cv2.COLOR_GRAY2BGR)
        cv2.imshow(win, np.hstack([view, mask_img]))

        k = cv2.waitKey(1) & 0xFF
        if k == ord("q"):
            break
        if cv2.getWindowProperty(
            win, cv2.WND_PROP_VISIBLE
        ) < 1:
            print("Camera window closed.")
            break
        if k == ord("s"):
            det.save()
            print("Parametres sauvegardes :", det.params)

    cap.release()
    cv2.destroyAllWindows()