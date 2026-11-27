"""
Interactive four-point homography calibration.

Instructions:
1. Start the camera.
2. Make sure the projected application canvas is visible to the camera.
3. Press SPACE to freeze a camera frame.
4. Click the four projected-canvas corners in this order:
       1. Top-left
       2. Top-right
       3. Bottom-right
       4. Bottom-left
5. Press ENTER to calculate and save the homography.
6. Press R to clear the selected points.
7. Press SPACE again to return to the live camera.
8. Press Q or ESC to quit.

Important:
- Click the OUTER corners of the projected application canvas.
- Do not click the corners of the camera window.
- The camera must remain in the same position after calibration.
"""

import json
from pathlib import Path

import cv2
import numpy as np

from calibration import compute_homography, save_calibration


CONFIG_PATH = Path(r"Calibration\config.json")
with CONFIG_PATH.open("r", encoding="utf-8") as f:
    CONFIG = json.load(f)

CAMERA_INDEX = CONFIG["camera_index"]
CANVAS_WIDTH = CONFIG["canvas_width"]
CANVAS_HEIGHT = CONFIG["canvas_height"]
CAMERA_WIDTH = CONFIG["camera_width"]
CAMERA_HEIGHT = CONFIG["camera_height"]
OUTPUT_PATH = CONFIG["calibration_file"]
WINDOW = CONFIG["window_name"]

POINT_NAMES = ["Top-left", "Top-right", "Bottom-right", "Bottom-left"]
camera_points = []
frozen_frame = None
is_frozen = False


def mouse_callback(event, x, y, flags, userdata):
    global camera_points

    if event == cv2.EVENT_LBUTTONDOWN and is_frozen:
        if len(camera_points) < 4:
            camera_points.append((x, y))
            print(f"{POINT_NAMES[len(camera_points)-1]} selected: ({x}, {y})")


def draw_interface(frame):
    display = frame.copy()

    for i, point in enumerate(camera_points):
        cv2.circle(display, point, 7, (0, 255, 0), -1)
        cv2.putText(
            display, str(i + 1), (point[0] + 10, point[1] - 10),
            cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2
        )

    if not is_frozen:
        message = "LIVE: press SPACE to freeze the image"
    elif len(camera_points) < 4:
        message = f"Click {POINT_NAMES[len(camera_points)]} ({len(camera_points)}/4)"
    else:
        message = "4 points selected: press ENTER to save, R to redo"

    cv2.rectangle(display, (0, 0), (display.shape[1], 38), (25, 25, 25), -1)
    cv2.putText(display, message, (12, 26), cv2.FONT_HERSHEY_SIMPLEX,
                0.65, (255, 255, 255), 2)
    return display


def main():
    global frozen_frame, is_frozen, camera_points

    cap = cv2.VideoCapture(CAMERA_INDEX)
    if not cap.isOpened():
        raise RuntimeError(
            f"Cannot open camera index {CAMERA_INDEX}. Check config.json or camera connection."
        )

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)

    cv2.namedWindow(WINDOW, cv2.WINDOW_AUTOSIZE)
    cv2.setMouseCallback(WINDOW, mouse_callback)

    print("\n--- FOUR-POINT CALIBRATION ---")
    print("Keep the projected canvas visible.")
    print("SPACE: freeze/live | R: reset points | ENTER: save | Q/ESC: quit")

    try:
        while True:
            if not is_frozen:
                ok, frame = cap.read()
                if not ok:
                    print("Could not read a camera frame.")
                    break
                current = frame
            else:
                current = frozen_frame

            cv2.imshow(WINDOW, draw_interface(current))
            key = cv2.waitKey(1) & 0xFF

            if key in (ord("q"), 27):
                break

            elif key == ord(" "):
                if not is_frozen:
                    frozen_frame = current.copy()
                    is_frozen = True
                    camera_points = []
                else:
                    is_frozen = False
                    frozen_frame = None
                    camera_points = []

            elif key in (ord("r"), ord("R")):
                camera_points = []

            elif key in (10, 13) and is_frozen:
                if len(camera_points) != 4:
                    print("Select exactly four points before pressing ENTER.")
                    continue

                canvas_points = np.array([
                    [0, 0],
                    [CANVAS_WIDTH - 1, 0],
                    [CANVAS_WIDTH - 1, CANVAS_HEIGHT - 1],
                    [0, CANVAS_HEIGHT - 1]
                ], dtype=np.float32)

                try:
                    H = compute_homography(camera_points, canvas_points)
                    h, w = frozen_frame.shape[:2]

                    save_calibration(
                        OUTPUT_PATH,
                        H,
                        camera_size=(w, h),
                        canvas_size=(CANVAS_WIDTH, CANVAS_HEIGHT),
                        camera_points=camera_points
                    )

                    print("\nCalibration saved successfully!")
                    print("Homography matrix H (camera -> canvas):")
                    print(H)
                    print(f"Saved to: {OUTPUT_PATH}")
                    print("You can now use camera_to_canvas() in your application.")
                    break

                except (ValueError, cv2.error) as error:
                    print(f"Calibration failed: {error}")
                    print("Press R and select the four corners again.")

    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
