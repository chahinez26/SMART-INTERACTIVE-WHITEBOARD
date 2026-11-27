"""
Reusable homography utilities for the Smart Interactive Whiteboard.

Coordinate convention:
    camera_to_canvas(x, y) receives a point in CAMERA IMAGE pixels
    and returns the corresponding point in APPLICATION CANVAS pixels.

The homography is valid only for the camera/projector/board arrangement
and camera resolution used during calibration.
"""

import json
from pathlib import Path

import cv2
import numpy as np


def compute_homography(camera_points, canvas_points):
    """
    Compute camera -> canvas homography from four corresponding points.

    Both arguments must have shape (4, 2), ordered consistently:
    top-left, top-right, bottom-right, bottom-left.
    """
    src = np.asarray(camera_points, dtype=np.float32)
    dst = np.asarray(canvas_points, dtype=np.float32)

    if src.shape != (4, 2) or dst.shape != (4, 2):
        raise ValueError("camera_points and canvas_points must both have shape (4, 2).")

    if abs(cv2.contourArea(src.reshape(-1, 1, 2))) < 1.0:
        raise ValueError("The four camera points are degenerate or almost collinear.")

    H = cv2.getPerspectiveTransform(src, dst)

    if not np.isfinite(H).all():
        raise ValueError("Homography contains invalid values.")

    return H


def transform_point(H, x, y):
    """Transform one camera-image point into application-canvas coordinates."""
    point = np.array([[[float(x), float(y)]]], dtype=np.float32)
    mapped = cv2.perspectiveTransform(point, np.asarray(H, dtype=np.float64))
    X, Y = mapped[0, 0]

    if not np.isfinite([X, Y]).all():
        return None

    return float(X), float(Y)


def save_calibration(path, H, camera_size, canvas_size, camera_points=None):
    """Save calibration data as readable JSON."""
    data = {
        "homography_camera_to_canvas": np.asarray(H).tolist(),
        "camera_width": int(camera_size[0]),
        "camera_height": int(camera_size[1]),
        "canvas_width": int(canvas_size[0]),
        "canvas_height": int(canvas_size[1]),
        "camera_points": (
            np.asarray(camera_points).tolist() if camera_points is not None else None
        )
    }

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)


def load_calibration(path):
    """Load H and metadata. Returns a dictionary."""
    path = Path(path)

    if not path.exists():
        raise FileNotFoundError(
            f"Calibration file not found: {path}. Run calibrate_four_points.py first."
        )

    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    H = np.asarray(data["homography_camera_to_canvas"], dtype=np.float64)
    if H.shape != (3, 3):
        raise ValueError("Invalid homography matrix in calibration file.")

    data["H"] = H
    return data


def camera_to_canvas(x, y, calibration):
    """
    Convenience function for teammates.
    calibration can be the dictionary returned by load_calibration().
    Returns (X, Y), or None if the point is invalid/outside the canvas.
    """
    result = transform_point(calibration["H"], x, y)
    if result is None:
        return None

    X, Y = result
    width = calibration["canvas_width"]
    height = calibration["canvas_height"]

    if not (0 <= X < width and 0 <= Y < height):
        return None

    return int(round(X)), int(round(Y))
