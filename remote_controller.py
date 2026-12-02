from pynput import keyboard, mouse


class RemoteController:

    def __init__(self):

        self.mouse_controller = mouse.Controller()
        self.listener = None
        self.pressed_keys = set()

    def on_press(self, key):

        if key in self.pressed_keys:
            return

        self.pressed_keys.add(key)

        # NEXT = clic gauche
        if key == keyboard.Key.right:

            self.mouse_controller.click(mouse.Button.left)
            print("NEXT: LEFT CLICK")

        # PREVIOUS = clic droit
        elif key == keyboard.Key.left:

            self.mouse_controller.click(mouse.Button.right)
            print("PREVIOUS: RIGHT CLICK")

    def on_release(self, key):

        self.pressed_keys.discard(key)

    def start(self):

        if self.listener is not None:
            return

        self.listener = keyboard.Listener(
            on_press=self.on_press,
            on_release=self.on_release
        )

        self.listener.start()

        print("Remote controller started")

    def stop(self):

        if self.listener is not None:

            self.listener.stop()
            self.listener = None

        self.pressed_keys.clear()

        print("Remote controller stopped")