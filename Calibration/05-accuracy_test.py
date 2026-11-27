"""
Independent nine-point calibration accuracy test.

This test evaluates the mapping using nine known test locations.
It does NOT recalibrate H.

How to use:
1. Your application/projector must display a 3x3 grid of clearly visible
   crosses at the positions defined below.
2. The camera must see the projected crosses.
3. Run this script.
4. Click the nine crosses in the camera image in row-major order:
    1-top-left 
    2-top-centre
    3-top-right
    4-middle-left
    5-centre
    6-middle-right,
    7-bottom-left, 
    8-bottom-centre, 
    9-bottom-right.
5. The script maps each camera click to canvas coordinates and compares
   it with the expected canvas position.

This is a manual geometric validation of the camera-to-canvas mapping.
For a full end-to-end pointer test, compare the member-2 detected marker
coordinates with the expected target coordinates instead of clicking.
"""

import json
from pathlib import Path

import cv2
import numpy as np

from calibration import load_calibration, transform_point


CONFIG_PATH = Path("Calibration\config.json")
with CONFIG_PATH.open("r", encoding="utf-8") as f:
    CONFIG = json.load(f)

CALIBRATION_PATH = CONFIG["calibration_file"]
WINDOW = "Nine-Point Accuracy Test"

calibration = load_calibration(CALIBRATION_PATH)
H = calibration["H"]
W = calibration["canvas_width"]
HGT = calibration["canvas_height"]

# Nine test positions: 10%, 50%, and 90% of the canvas width/height.
fractions = [(0.10, 0.10), (0.50, 0.10), (0.90, 0.10),
             (0.10, 0.50), (0.50, 0.50), (0.90, 0.50),
             (0.10, 0.90), (0.50, 0.90), (0.90, 0.90)]

expected_points = np.array(
    [[fx * (W - 1), fy * (HGT - 1)] for fx, fy in fractions],
    dtype=np.float64
)

clicked_points = []
frame = None


def mouse_callback(event, x, y, flags, userdata):
    if event == cv2.EVENT_LBUTTONDOWN and len(clicked_points) < 9:
        clicked_points.append((x, y))
        print(f"Camera test point {len(clicked_points)}: ({x}, {y})")


def main():
    global frame

    cap = cv2.VideoCapture(CONFIG["camera_index"])
    if not cap.isOpened():
        raise RuntimeError("Cannot open camera. Check config.json.")

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, CONFIG["camera_width"])
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CONFIG["camera_height"])

    print("\nDisplay the nine test crosses on the projected canvas.")
    print("Click their camera-image positions in row-major order.")
    print("Press R to restart the selections, Q/ESC to quit.")

    cv2.namedWindow(WINDOW, cv2.WINDOW_AUTOSIZE)
    cv2.setMouseCallback(WINDOW, mouse_callback)

    try:
        while True:
            ok, live = cap.read()
            if not ok:
                print("Could not read camera.")
                break

            display = live.copy()
            for i, p in enumerate(clicked_points):
                cv2.circle(display, p, 7, (0, 255, 0), -1)
                cv2.putText(display, str(i + 1), (p[0] + 8, p[1] - 8),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

            text = f"Click test crosses: {len(clicked_points)}/9 | R: reset | Q: quit"
            cv2.putText(display, text, (10, 28), cv2.FONT_HERSHEY_SIMPLEX,
                        0.65, (255, 255, 255), 2)
            cv2.imshow(WINDOW, display)

            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            elif key in (ord("r"), ord("R")):
                clicked_points.clear()

            if len(clicked_points) == 9:
                errors = []
                print("\n--- ACCURACY RESULTS ---")
                for i, (cx, cy) in enumerate(clicked_points):
                    mapped = transform_point(H, cx, cy)
                    expected = expected_points[i]
                    error = float(np.linalg.norm(np.array(mapped) - expected))
                    errors.append(error)

                    print(
                        f"Point {i+1}: expected=({expected[0]:.1f}, {expected[1]:.1f}), "
                        f"mapped=({mapped[0]:.1f}, {mapped[1]:.1f}), "
                        f"error={error:.2f} canvas pixels"
                    )

                print(f"\nMean error: {np.mean(errors):.2f} canvas pixels")
                print(f"Maximum error: {np.max(errors):.2f} canvas pixels")
                print("\nPress any key in the image window to finish.")
                cv2.waitKey(0)
                break

    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
