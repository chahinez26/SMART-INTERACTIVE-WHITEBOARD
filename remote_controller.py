from pynput import keyboard
from PyQt6.QtCore import QObject, pyqtSignal
import json
import os


class RemoteController(QObject):

    next_pressed = pyqtSignal()
    next_released = pyqtSignal()
    previous_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)

        self.pressed_keys = set()
        self.listener = None

        # Lire directement config.json
        config_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "Calibration",
            "config.json"
        )

        with open(config_path, "r", encoding="utf-8") as file:
            config = json.load(file)

        # Codes virtuels Windows
        self.NEXT_CODE = int(config.get("remote_next_code", 34))
        self.PREVIOUS_CODE = int(config.get("remote_previous_code", 33))

        print("[REMOTE] NEXT CODE:", self.NEXT_CODE)
        print("[REMOTE] PREVIOUS CODE:", self.PREVIOUS_CODE)

    def on_press(self, key):

        code = getattr(getattr(key, "value", None), "vk", None)

        print("[DEBUG PRESS]", repr(key), "| CODE =", code)

        if key in self.pressed_keys:
            return

        self.pressed_keys.add(key)

        if code == self.NEXT_CODE:
            print("[REMOTE] NEXT PRESSED")
            self.next_pressed.emit()

        elif code == self.PREVIOUS_CODE:
            print("[REMOTE] PREVIOUS PRESSED")
            self.previous_requested.emit()

    def on_release(self, key):

        code = getattr(getattr(key, "value", None), "vk", None)

        print("[DEBUG RELEASE]", repr(key), "| CODE =", code)

        self.pressed_keys.discard(key)

        if code == self.NEXT_CODE:
            print("[REMOTE] NEXT RELEASED")
            self.next_released.emit()

    def start(self):

        self.listener = keyboard.Listener(
            on_press=self.on_press,
            on_release=self.on_release
        )

        self.listener.start()

        print("[REMOTE] Remote Control Started")

    def stop(self):

        if self.listener:
            self.listener.stop()
            self.listener = None

        self.pressed_keys.clear()

        print("[REMOTE] Remote Control Stopped")