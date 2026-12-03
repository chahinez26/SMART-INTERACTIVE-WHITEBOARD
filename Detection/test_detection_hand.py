"""
Tests de robustesse de detection_hand.py

    python test_detection_hand.py          -> tests automatiques (sans caméra)
    python test_detection_hand.py --cam    -> mesures réelles pour le rapport
                                              (FPS, taux de détection, tremblement)
"""
import sys
import time
import numpy as np
from Detection.detection_hand import (validate_frame, PointerStabilizer,
                            TRACKING, HOLDING, LOST)


def check(name, cond):
    print(("[OK]   " if cond else "[FAIL] ") + name)
    return cond


def test_validate_frame():
    ok = True
    ok &= check("frame valide (480,640,3) uint8", validate_frame(np.zeros((480, 640, 3), np.uint8)))
    ok &= check("None refusé", not validate_frame(None))
    ok &= check("image grise refusée", not validate_frame(np.zeros((480, 640), np.uint8)))
    ok &= check("float refusé", not validate_frame(np.zeros((480, 640, 3), np.float32)))
    ok &= check("image vide refusée", not validate_frame(np.zeros((0, 640, 3), np.uint8)))
    return ok


def test_stabilizer():
    ok = True
    s = PointerStabilizer(alpha=0.5, max_lost=3, max_jump=100, confirm=3)

    pos, st = s.update((100, 100))
    ok &= check("1re mesure -> TRACKING", st == TRACKING and pos == (100, 100))

    pos, st = s.update((110, 100))
    ok &= check("lissage : 105 (moyenne)", st == TRACKING and abs(pos[0] - 105) < 1e-6)

    # perte brève : HOLDING pendant max_lost frames puis LOST
    states = [s.update(None)[1] for _ in range(5)]
    ok &= check("perte : 3x HOLDING puis LOST", states == [HOLDING] * 3 + [LOST] * 2)
    ok &= check("après LOST : pas de position", s.update(None)[0] is None)

    # retour de la main
    pos, st = s.update((200, 200))
    ok &= check("retour de la main -> TRACKING", st == TRACKING and pos == (200, 200))

    # saut isolé ignoré
    pos, st = s.update((600, 50))
    ok &= check("saut isolé ignoré (HOLDING)", st == HOLDING and pos == (200, 200))
    pos, st = s.update((205, 200))
    ok &= check("retour normal après saut isolé", st == TRACKING and pos[0] < 210)

    # vrai déplacement rapide : accepté après 'confirm' frames
    for _ in range(2):
        s.update((600, 50))
    pos, st = s.update((600, 50))
    ok &= check("déplacement rapide confirmé après 3 frames", st == TRACKING and pos == (600, 50))
    return ok


def test_jitter_reduction():
    """Le lissage doit réduire l'écart-type d'une mesure bruitée (simulation)."""
    rng = np.random.default_rng(0)
    raw = [(320 + rng.normal(0, 4), 240 + rng.normal(0, 4)) for _ in range(500)]
    s = PointerStabilizer(alpha=0.5)
    out = [s.update(r)[0] for r in raw]
    std_raw = np.std([r[0] for r in raw])
    std_out = np.std([o[0] for o in out])
    print(f"       écart-type simulé : brut {std_raw:.2f} px -> lissé {std_out:.2f} px")
    return check("lissage réduit le tremblement", std_out < std_raw)


def test_detector_robustness():
    try:
        from Detection.detection_hand import HandDetector
        det = HandDetector()
    except ImportError as e:
        print("[SKIP] HandDetector (MediaPipe indisponible) :", e)
        return True
    ok = True
    ok &= check("frame None -> None sans crash", det.detect(None) is None)
    ok &= check("image grise -> None sans crash", det.detect(np.zeros((480, 640), np.uint8)) is None)
    blank = np.zeros((480, 640, 3), np.uint8)
    ok &= check("image noire (pas de main) -> None", det.detect(blank) is None)
    noise = np.random.default_rng(1).integers(0, 255, (480, 640, 3), dtype=np.uint8)
    det.detect(noise)   # ne doit pas lever d'exception
    ok &= check("bruit aléatoire -> pas de crash", True)
    det.close()
    return ok


def live_measure(seconds=15):
    """Mesures pour le rapport. Garde la main IMMOBILE devant la caméra les 15 s."""
    import cv2
    from Detection.detection_hand import HandDetector
    det = HandDetector()
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    n = found = 0
    pts, times = [], []
    t_end = time.time() + seconds
    print(f"Mesure pendant {seconds}s : tiens l'index immobile devant la caméra...")
    while time.time() < t_end:
        ok, frame = cap.read()
        if not ok:
            continue
        t0 = time.perf_counter()
        pos = det.detect(frame)
        times.append(time.perf_counter() - t0)
        n += 1
        if det.state == TRACKING:
            found += 1
            pts.append(pos)
    cap.release()
    det.close()
    if n == 0:
        print("Aucune image lue.")
        return
    print(f"Images traitées      : {n}")
    print(f"Taux de détection    : {100 * found / n:.1f} %")
    print(f"Temps moyen detect() : {1000 * np.mean(times):.1f} ms  (~{1 / np.mean(times):.0f} FPS max)")
    if len(pts) > 10:
        a = np.array(pts)
        print(f"Tremblement (écart-type) : x {a[:, 0].std():.2f} px, y {a[:, 1].std():.2f} px")


if __name__ == "__main__":
    if "--cam" in sys.argv:
        live_measure()
    else:
        results = [test_validate_frame(), test_stabilizer(),
                   test_jitter_reduction(), test_detector_robustness()]
        print("\nTOUS LES TESTS PASSENT" if all(results) else "\nDES TESTS ONT ECHOUE")
