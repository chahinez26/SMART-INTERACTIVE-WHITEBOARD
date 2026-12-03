"""
detection_hand.py  --  Détection de la main avec MediaPipe Hands (version 2)

Même interface que detection.py :
    detector = HandDetector()
    pos = detector.detect(frame)            # (x, y) pixels caméra, ou None
    X_Y = detector.detect_screen(frame, calib)   # (X, Y) pixels écran, ou None
    detector.found / detector.state         # pour le voyant vert/rouge

Pointeur = bout de l'index (landmark 8 sur les 21 points de la main).

Structure :
    validate_frame()      vérifie l'image reçue (jamais de crash dans la boucle)
    PointerStabilizer     lissage + gestion de la perte + rejet des sauts (sans MediaPipe)
    HandDetector          MediaPipe + validation des coordonnées + stabilisation

Installation : pip install mediapipe==0.10.14 opencv-python numpy
"""

import math
import numpy as np

INDEX_TIP = 8      # bout de l'index
INDEX_PIP = 6      # articulation du milieu de l'index
WRIST = 0          # poignet

# États du suivi (affichés par l'interface)
TRACKING = "TRACKING"   # main détectée dans cette frame
HOLDING = "HOLDING"     # main perdue très récemment : on garde la dernière position
LOST = "LOST"           # main perdue : pas de pointeur
BAD_FRAME = "BAD_FRAME" # image invalide reçue de la caméra


# ----------------------------------------------------------------------
# 1. Vérification de l'image
# ----------------------------------------------------------------------
def validate_frame(frame):
    """
    True si frame est une image BGR exploitable : ndarray uint8 (H, W, 3), non vide.
    Une caméra qui échoue renvoie None : on évite alors un crash.
    """
    return (isinstance(frame, np.ndarray)
            and frame.ndim == 3
            and frame.shape[2] == 3
            and frame.dtype == np.uint8
            and frame.shape[0] > 0 and frame.shape[1] > 0)


# ----------------------------------------------------------------------
# 2. Stabilisation (indépendante de MediaPipe, donc testable seule)
# ----------------------------------------------------------------------
class PointerStabilizer:
    """
    Reçoit une mesure brute (x, y) ou None à chaque frame et renvoie
    (position_stable ou None, état).

    - lissage exponentiel (alpha)           -> réduit le tremblement
    - tolérance à la perte (max_lost)       -> comble les disparitions brèves
    - rejet des sauts (max_jump, confirm)   -> ignore une mesure aberrante isolée
    """

    def __init__(self, alpha=0.5, max_lost=5, max_jump=200.0, confirm=3):
        self.alpha = alpha
        self.max_lost = max_lost
        self.max_jump = max_jump      # saut maximal accepté (pixels / frame)
        self.confirm = confirm        # nb de frames pour accepter un vrai déplacement rapide
        self.reset()

    def reset(self):
        self.pos = None
        self.lost = 0
        self._outliers = 0
        self._candidate = None

    def update(self, raw):
        # --- pas de mesure ---
        if raw is None:
            self._outliers = 0
            self.lost += 1
            if self.pos is not None and self.lost <= self.max_lost:
                return self.pos, HOLDING
            self.pos = None
            return None, LOST

        self.lost = 0

        # --- première mesure ---
        if self.pos is None:
            self.pos = raw
            self._outliers = 0
            return self.pos, TRACKING

        # --- saut suspect ---
        dist = math.hypot(raw[0] - self.pos[0], raw[1] - self.pos[1])
        if dist > self.max_jump:
            self._outliers += 1
            if self._outliers < self.confirm:
                return self.pos, HOLDING          # on ignore pour l'instant
            self.pos = raw                        # déplacement confirmé : on suit
            self._outliers = 0
            return self.pos, TRACKING

        # --- mesure normale : lissage exponentiel ---
        self._outliers = 0
        a = self.alpha
        self.pos = (a * raw[0] + (1 - a) * self.pos[0],
                    a * raw[1] + (1 - a) * self.pos[1])
        return self.pos, TRACKING


# ----------------------------------------------------------------------
# 3. Détecteur de main
# ----------------------------------------------------------------------
class HandDetector:
    def __init__(self, alpha=0.5, max_lost=5, max_jump=200.0,
                 min_detection_confidence=0.6, min_tracking_confidence=0.5,
                 min_hand_score=0.7, require_pointing=False,
                 model_complexity=0):
        """
        min_hand_score   : score de confiance minimal de la main détectée
        require_pointing : si True, n'accepte que l'index tendu (poing = pas de pointeur)
        model_complexity : 0 = rapide (temps réel), 1 = plus précis
        """
        try:
            import mediapipe as mp          # import ici : le reste du fichier reste testable
        except ImportError as e:
            raise ImportError(
                "MediaPipe est indisponible ou en conflit (voir venv). "
                "pip install mediapipe==0.10.14 dans un environnement dédié.") from e

        if not hasattr(mp, "solutions"):
            raise ImportError(
                "Cette version de MediaPipe n'a pas mp.solutions. "
                "Installe mediapipe==0.10.14 dans ton venv.")
        self._hands = mp.solutions.hands.Hands(
            static_image_mode=False,         # mode vidéo : suivi entre les frames
            max_num_hands=1,
            model_complexity=model_complexity,
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )
        self.min_hand_score = min_hand_score
        self.require_pointing = require_pointing
        self.stab = PointerStabilizer(alpha, max_lost, max_jump)

        self.state = LOST
        self.found = False
        self.last_landmarks = None     # 21 points en pixels (affichage)
        self.last_mask = None          # non utilisé ici (compat. detection.py)

    # --- mesure brute ---------------------------------------------------
    def _raw_measure(self, frame):
        """Renvoie (x, y) en pixels, ou None si pas de main fiable."""
        h, w = frame.shape[:2]
        rgb = np.ascontiguousarray(frame[..., ::-1])   # BGR -> RGB
        rgb.flags.writeable = False
        result = self._hands.process(rgb)

        self.last_landmarks = None
        if not result.multi_hand_landmarks:
            return None

        # 1) confiance de la détection
        try:
            score = result.multi_handedness[0].classification[0].score
        except (AttributeError, IndexError, TypeError):
            score = 1.0
        if score < self.min_hand_score:
            return None

        lm = result.multi_hand_landmarks[0].landmark
        pts = [(p.x * w, p.y * h) for p in lm]         # normalisé [0,1] -> pixels

        # 2) bout de l'index : cohérence des coordonnées
        tx, ty = pts[INDEX_TIP]
        if not (-0.05 * w <= tx <= 1.05 * w and -0.05 * h <= ty <= 1.05 * h):
            return None                                 # trop loin hors image
        tx = min(max(tx, 0.0), w - 1.0)                 # on ramène dans l'image
        ty = min(max(ty, 0.0), h - 1.0)

        # 3) geste de pointage (optionnel) : index plus éloigné du poignet que son milieu
        if self.require_pointing:
            d_tip = math.hypot(pts[INDEX_TIP][0] - pts[WRIST][0], pts[INDEX_TIP][1] - pts[WRIST][1])
            d_pip = math.hypot(pts[INDEX_PIP][0] - pts[WRIST][0], pts[INDEX_PIP][1] - pts[WRIST][1])
            if d_tip <= d_pip:
                return None

        self.last_landmarks = pts
        return (tx, ty)

    # --- interface publique --------------------------------------------
    
    def detect(self, frame):
     """
     Reçoit une image BGR.
     Retourne :
        (x_pixel, y_pixel) si une main est détectée.
        None si aucune main n'est détectée ou si l'image est invalide.
     """

     if not validate_frame(frame):
        self.state = BAD_FRAME
        self.found = False
        return None

     raw_position = self._raw_measure(frame)
     pos, state = self.stab.update(raw_position)
     self.state = state
 
     # On ne retourne une position que si la main
     # est réellement détectée dans cette image.
     if state != TRACKING:
        self.found = False
        return None

     self.found = True
     # Conversion en coordonnées entières (pixels)
     return (int(round(pos[0])), int(round(pos[1])))


    def detect_screen(self, frame, calib):
        """
        Intégration avec la calibration (membre 1) :
        convertit directement le pointeur en pixels écran.
        calib doit fournir calib.to_screen(x, y) -> (X, Y).
        """
        pos = self.detect(frame)
        if pos is None:
            return None
        return calib.to_screen(*pos)

    def close(self):
        self._hands.close()


# ----------------------------------------------------------------------
# Démo webcam :  python detection_hand.py   (q = quitter)
# ----------------------------------------------------------------------
if __name__ == "__main__":
    import cv2

    det = HandDetector()
    cap = cv2.VideoCapture(0, cv2.CAP_MSMF)
    print("Camera opened:", cap.isOpened())
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    while True:
        ok, frame = cap.read()
        if ok:
            print(
                "Shape:", frame.shape,
                "| Mean:", frame.mean(),
                "| Min:", frame.min(),
                "| Max:", frame.max()
            )
        if not ok:
            continue
        pos = det.detect(frame)
        if pos is not None:
                print(f"Coordonnées de l'index : x={pos[0]}, y={pos[1]}")
        else:
                print("Aucune main détectée")

        if det.last_landmarks:
            for (x, y) in det.last_landmarks:
                cv2.circle(frame, (int(x), int(y)), 3, (255, 200, 0), -1)
        if pos is not None:
            cv2.circle(frame, (int(pos[0]), int(pos[1])), 10, (0, 0, 255), 2)
        color = {TRACKING: (0, 255, 0), HOLDING: (0, 165, 255)}.get(det.state, (0, 0, 255))
        cv2.circle(frame, (20, 20), 10, color, -1)
        cv2.putText(frame, det.state, (40, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

        cv2.imshow("Hand detection (MediaPipe)", frame)
        
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break
        if cv2.getWindowProperty(
            "Hand detection (MediaPipe)", cv2.WND_PROP_VISIBLE
        ) < 1:
            print("Camera window closed.")
            break

    det.close()
    cap.release()
    cv2.destroyAllWindows()
