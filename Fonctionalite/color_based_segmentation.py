import cv2
import numpy as np

def select_color(color):
    colors = {
        "Green": (
            np.array([35, 50, 50]),
            np.array([85, 255, 255])
        ),

        "Blue": (
            np.array([90, 50, 50]),
            np.array([130, 255, 255])
        ),

        "Yellow": (
            np.array([20, 50, 50]),
            np.array([35, 255, 255])
        ),

        "Red": (
            np.array([0, 50, 50]),
            np.array([10, 255, 255])
        )
    }

    if color not in colors:
        raise ValueError(f"Couleur non supportée : {color}")

    return colors[color]


def generate_mask(img, lower, upper, color_space="RGB"):

    if color_space == "RGB":
        img_hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV)
    elif color_space == "BGR":
        img_hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    else:
        img_hsv = img
    mask = cv2.inRange(
        img_hsv,
        lower,
        upper
    )

    return mask

def apply_mask(img, mask):
    result = np.zeros_like(img)
    result[mask > 0] = img[mask > 0]

    return result