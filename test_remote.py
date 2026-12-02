from pynput import keyboard

def on_press(key):
    code = getattr(getattr(key, "value", None), "vk", None)
    print("Code de la touche :", code)

listener = keyboard.Listener(on_press=on_press)
listener.start()
listener.join()