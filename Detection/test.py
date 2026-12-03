import cv2
import time

CAMERA_INDEX = 1

backends = [
    ("DEFAULT", cv2.CAP_ANY),
    ("DIRECTSHOW", cv2.CAP_DSHOW),
    ("MEDIA FOUNDATION", cv2.CAP_MSMF)
]

for name, backend in backends:

    print(f"\n========== {name} ==========")

    cap = cv2.VideoCapture(CAMERA_INDEX, backend)

    print("Opened:", cap.isOpened())

    if not cap.isOpened():
        cap.release()
        continue

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

    time.sleep(2)

    for i in range(30):
        success, frame = cap.read()

        if success and frame is not None:
            mean = frame.mean()
            maximum = frame.max()

            if i % 10 == 0:
                print(
                    f"Frame {i}: Mean={mean:.2f}, "
                    f"Max={maximum}"
                )

            if mean > 1:
                cv2.imshow(name, frame)
                cv2.waitKey(1)

    cap.release()
    cv2.destroyAllWindows()

print("\nTest terminé.")