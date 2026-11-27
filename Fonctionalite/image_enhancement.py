import cv2
import numpy as np


def adjust_brightness_contrast(image, brightness=0, contrast=1.0):

    result = image.astype(np.float32)
    # formule de cour
    result = contrast * result + brightness
    result = np.clip(result, 0, 255)

    return result.astype(np.uint8)


def normalize_image(image):

    # RGB -> Grayscale
    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)

    # Min-Max Normalization
    g_min = gray.min()
    g_max = gray.max()

    if g_max == g_min:
        gray_norm = np.zeros_like(gray)
    else:
        gray_norm = (
            (gray.astype(np.float32) - g_min)
            / (g_max - g_min) * 255
        ).astype(np.uint8)

    # Grayscale -> RGB pour l'affichage dans le Whiteboard
    result_rgb = cv2.cvtColor(gray_norm, cv2.COLOR_GRAY2RGB)

    return result_rgb


# --------------------------------------------------
# 3. Histogram Equalization
# --------------------------------------------------

def equalize_histogram(image):

    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    gray_equ = cv2.equalizeHist(gray)
    result_rgb = cv2.cvtColor(gray_equ, cv2.COLOR_GRAY2RGB)

    return result_rgb


def apply_clahe(image, clip_limit=2.0, tile_grid_size=(8, 8)):
    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
    clahe = cv2.createCLAHE(
        clipLimit=clip_limit,
        tileGridSize=tile_grid_size
    )
    gray_clahe = clahe.apply(gray)
    result_rgb = cv2.cvtColor(gray_clahe, cv2.COLOR_GRAY2RGB)

    return result_rgb