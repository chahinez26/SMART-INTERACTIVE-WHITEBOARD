import cv2
import numpy as np


def rgb_to_hsv(image_rgb):
    return cv2.cvtColor(image_rgb, cv2.COLOR_RGB2HSV)


def rgb_to_bgr(image_rgb):
    return cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR)


def rgb_to_grayscale(image_rgb):
    return cv2.cvtColor(image_rgb, cv2.COLOR_RGB2GRAY)

def rgb_to_YCRCb(image_rgb):
    return cv2.cvtColor(image_rgb, cv2.COLOR_RGB2YCrCb)

