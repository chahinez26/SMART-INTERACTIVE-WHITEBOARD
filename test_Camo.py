import cv2
import time

print("Opening Camo camera...")

cap = cv2.VideoCapture(1, cv2.CAP_DSHOW)

print("Opened:", cap.isOpened())

if not cap.isOpened():
    raise RuntimeError("Camo camera cannot be opened")

print("Backend:", cap.getBackendName())

# Laisser le temps au flux de démarrer
time.sleep(3)

for i in range(50):

    success, frame = cap.read()

    if success and frame is not None:

        mean = frame.mean()
        maximum = frame.max()

        print(
            f"Frame {i}: "
            f"Mean={mean:.2f} | Max={maximum}"
        )

        if mean > 1:
            cv2.imwrite("camo_test.png", frame)

    else:
        print(f"Frame {i}: Read failed")

    time.sleep(0.1)

cap.release()

print("Camera released.")