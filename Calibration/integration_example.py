"""
Small example showing how Member 2 and Member 3 can use Member 1's module.

Member 2 supplies marker_x and marker_y in CAMERA IMAGE coordinates.
Member 1 converts them into APPLICATION CANVAS coordinates.
Member 3 / main application uses the returned canvas position.
"""

from calibration import load_calibration, camera_to_canvas

CALIBRATION = load_calibration("calibration_data.json")


def get_application_pointer(marker_x, marker_y):
    """
    Args:
        marker_x, marker_y: marker centre detected by Member 2
                            in camera-frame pixels.

    Returns:
        (canvas_x, canvas_y), or None if outside the canvas.
    """
    return camera_to_canvas(marker_x, marker_y, CALIBRATION)


if __name__ == "__main__":
    # Example only: replace these values with Member 2's real detection output.
    marker_x, marker_y = 620, 350

    pointer = get_application_pointer(marker_x, marker_y)
    if pointer is None:
        print("Marker is outside the calibrated canvas.")
    else:
        print("Application pointer position:", pointer)
