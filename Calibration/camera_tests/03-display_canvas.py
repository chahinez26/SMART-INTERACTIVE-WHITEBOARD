import cv2
import numpy as np

W, H = 1280, 720
WINDOW = "TEST 2 - Whiteboard canvas"

# White simulated application canvas with a thin black boundary.
canvas = np.full((H, W, 3), 255, dtype=np.uint8)
cv2.rectangle(canvas, (2, 2), (W - 3, H - 3), (0, 0, 0), 3)
cv2.putText(canvas, "SIMULATED WHITEBOARD CANVAS", (W//2 - 220, H//2),
            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (120, 120, 120), 2)
cv2.putText(canvas, "Drag this window to the TV; press F for full screen; Q to quit.",
            (W//2 - 330, H//2 + 35), cv2.FONT_HERSHEY_SIMPLEX,
            0.48, (120, 120, 120), 1)

cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
cv2.resizeWindow(WINDOW, W, H)
print("Drag this window onto the TV. Press F for full screen, Q to quit.")
fullscreen = False

while True:
    cv2.imshow(WINDOW, canvas)
    key = cv2.waitKey(30) & 0xFF
    if key in (ord("q"), 27):
        break
    if cv2.getWindowProperty(
                "TEST 2 - Whiteboard canvas", cv2.WND_PROP_VISIBLE
            ) < 1:
                print("Camera window closed.")
                break
    if key in (ord("f"), ord("F")):
        fullscreen = not fullscreen
        mode = cv2.WINDOW_FULLSCREEN if fullscreen else cv2.WINDOW_NORMAL
        cv2.setWindowProperty(WINDOW, cv2.WND_PROP_FULLSCREEN, mode)

cv2.destroyAllWindows()
