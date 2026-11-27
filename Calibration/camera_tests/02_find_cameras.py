# find_cameras.py : trouver le numéro de la caméra.
import cv2

# Checks camera indexes 0 to 9. Close Zoom/Teams/other camera apps first.
for index in range(10):
    cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
    if cap.isOpened():
        ok, frame = cap.read()
        if ok:
            h, w = frame.shape[:2]
            print(f"Camera index {index}: available ({w}x{h})")
        else:
            print(f"Camera index {index}: opened but no frame")
        cap.release()
