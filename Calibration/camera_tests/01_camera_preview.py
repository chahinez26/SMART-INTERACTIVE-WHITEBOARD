# camera_preview.py : afficher le flux caméra.
import cv2

# Try 0 for the built-in webcam; if using Camo, find its index with find_cameras.py.
CAMERA_INDEX = 0

cap = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_DSHOW)
if not cap.isOpened():
    raise RuntimeError(f"Cannot open camera {CAMERA_INDEX}. Try another index.")

print("Live camera preview. Press Q or ESC to close.")
try:
    while True:
        ok, frame = cap.read()
        if not ok:
            print("No frame received.")
            break
        h, w = frame.shape[:2]
        cv2.putText(frame, f"Camera {CAMERA_INDEX}: {w}x{h}", (15, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        cv2.imshow("TEST 1 - Live camera preview", frame)
        if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
            break
finally:
    cap.release()
    cv2.destroyAllWindows()
