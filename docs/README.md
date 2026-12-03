# Smart Interactive Whiteboard – Member 1: Calibration

## 1. What this module does

This module estimates a homography that maps points from the camera image
to points in the application's projected canvas.

It implements the agreed approach:

- Four manually selected projected-canvas corners for calibration.
- Save/load the homography.
- Convert camera marker coordinates into canvas coordinates.
- Nine separate test targets for an independent geometric accuracy check.

It does NOT implement marker detection. Member 2 must provide the marker
centre `(x, y)` in camera-image pixel coordinates.

## 2. Requirements

Python 3.9+ recommended.

Install dependencies:

```bash
pip install opencv-python numpy
```

## 3. Project files

- `config.json`: camera index and image/canvas dimensions.
- `calibration.py`: reusable homography, save/load and coordinate conversion.
- `calibrate_four_points.py`: interactive four-corner calibration.
- `accuracy_test.py`: nine-point independent mapping test.
- `integration_example.py`: example for teammates.

## 4. Configure before running

Open `config.json`.

- `camera_index`: usually 0 for the default webcam. Try 1 if another camera is used.
- `canvas_width`, `canvas_height`: the exact application canvas dimensions.
- `camera_width`, `camera_height`: desired camera capture resolution.

The application canvas dimensions must match the coordinate system used by
the drawing/interface module. The camera resolution used later must match
the resolution used for calibration.

## 5. Run calibration

From this folder, run:

```bash
python calibrate_four_points.py
```

Make sure the projector displays the application canvas and the camera sees it.

Controls:

- SPACE: freeze the camera image; SPACE again returns to live mode.
- Left mouse button: select a corner.
- R: clear selected points.
- ENTER: calculate and save H.
- Q or ESC: quit.

Select corners in this exact order:

1. Top-left
2. Top-right
3. Bottom-right
4. Bottom-left

Click the outer corners of the projected application canvas, not the edges
of the camera preview window.

After successful calibration, `calibration_data.json` is created.

## 6. Use the calibration in the main application

```python
from calibration import load_calibration, camera_to_canvas

calibration = load_calibration("calibration_data.json")

# Coordinates returned by Member 2's marker detector:
marker_x, marker_y = 620, 350

canvas_point = camera_to_canvas(marker_x, marker_y, calibration)

if canvas_point is not None:
    canvas_x, canvas_y = canvas_point
    # Send (canvas_x, canvas_y) to the drawing/interface module.
```

Important: `marker_x` and `marker_y` must be measured in the original camera
frame, not in a resized preview window. If the frame is resized before marker
detection, convert its coordinates back to the original frame dimensions
before calling `camera_to_canvas()`.

## 7. Run the nine-point test

The projected application must display nine crosses at these relative
positions (10%, 50%, 90% of width and height):

- (10%, 10%), (50%, 10%), (90%, 10%)
- (10%, 50%), (50%, 50%), (90%, 50%)
- (10%, 90%), (50%, 90%), (90%, 90%)

Run:

```bash
python accuracy_test.py
```

Click the nine visible crosses in the camera image, in row-major order.
The script reports mean and maximum mapping error in canvas pixels.

This test checks the geometric mapping. It is not a complete marker-tracking
test because it uses manual clicks. For an end-to-end test, use Member 2's
detected marker centre at each target instead.

## 8. When must calibration be repeated?

Repeat calibration if:

- The camera moves or changes position.
- The projector moves or changes position.
- The board/canvas position or size changes.
- The camera capture resolution changes.
- The camera zoom/focus or image pipeline changes substantially.

A saved homography does not automatically adapt to physical movement.

## 9. Limitations and practical advice

- Four points determine a homography exactly; their fitting residual is not
  an independent accuracy measurement.
- Select points carefully and keep the camera fixed.
- The four points must form a valid quadrilateral and must not be collinear.
- Keep the whole projected canvas visible in the camera image.
- Avoid strong reflections and very poor lighting.
- The current implementation does not correct lens distortion. Intrinsic
  camera calibration can be added later if necessary.
- The accuracy test assumes the nine crosses are displayed at the specified
  positions and that the camera image is not cropped or resized differently.

## 10. Team interface

Member 2:
    detect(frame) -> (marker_x, marker_y) or None

Member 1:
    camera_to_canvas(marker_x, marker_y, calibration) -> (canvas_x, canvas_y) or None

Member 3 / main application:
    uses the canvas coordinates for drawing, clicking and interaction.
