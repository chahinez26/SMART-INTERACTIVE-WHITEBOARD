import cv2
import numpy as np


def mean_filter(img, kernel_size=3):
    return cv2.blur(img, (kernel_size, kernel_size))

def median_filter(img, kernel_size=3):
    return cv2.medianBlur(img, kernel_size)


def gaussian_filter(img, kernel_size=7, sigma=1.4):
    return cv2.GaussianBlur(
        img,
        (kernel_size, kernel_size),
        sigma
    )

def gradient(img, norm=True):

    if img.ndim == 3:
        img = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)

    img = img.astype(np.float32)

    gradx = np.zeros_like(img)
    grady = np.zeros_like(img)

    gradx[:, 1:] = img[:, 1:] - img[:, :-1]
    grady[1:, :] = img[1:, :] - img[:-1, :]

    grad = np.sqrt(gradx**2 + grady**2)

    if norm:
        grad = cv2.normalize(
            grad, None, 0, 255, cv2.NORM_MINMAX
        )
    else:
        grad = np.clip(grad, 0, 255)

    return grad.astype(np.uint8)

def sobel(img, norm=True):
    if img.ndim == 3:
        gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    else:
        gray = img

    gx = cv2.Sobel(
        gray, cv2.CV_32F, 1, 0, ksize=3
    )

    gy = cv2.Sobel(
        gray, cv2.CV_32F, 0, 1, ksize=3
    )

    magnitude = cv2.magnitude(gx, gy)

    if norm:
        magnitude = cv2.normalize(
            magnitude,
            None,
            0,
            255,
            cv2.NORM_MINMAX
        )
    else:
        magnitude = np.clip(magnitude, 0, 255)

    return magnitude.astype(np.uint8)


def laplacian_sharpening(img):
    kernel = np.array([
        [0, -1, 0],
        [-1, 4, -1],
        [0, -1, 0]
    ], dtype=np.float32)

    lap = cv2.filter2D(
        img,
        cv2.CV_32F,
        kernel
    )

    result = img.astype(np.float32) + lap

    result = np.clip(result, 0, 255)

    return img.astype(np.float32),result.astype(np.uint8)


def sharpening_filter(img):
    kernel = np.array([
        [0, -1, 0],
        [-1, 5, -1],
        [0, -1, 0]
    ], dtype=np.float32)

    return cv2.filter2D(
        img,
        cv2.CV_8U,
        kernel
    )