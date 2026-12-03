from pynput import keyboard
from pynput import mouse
import time
import time
import cv2
import numpy as np

"""
Code detecte : 2424832  ->  clic = right
Code detecte : 2555904  ->  clic = left
Code detecte : 2555904  ->  clic = left
Code detecte : 2424832  ->  clic = right

"""
# --------------------------------------------------------------------------- #
# Configuration : codes des touches (valeurs de cv2.waitKeyEx sous Windows)
# --------------------------------------------------------------------------- #
# A MODIFIER si le mode test (voir plus bas) affiche d'autres codes.
LEFT_CLICK_KEYS = {2621440,    # Page Down  (bouton Next)
                   2555904}    # Fleche droite (certaines telecommandes)

RIGHT_CLICK_KEYS = {2490368,   # Page Up    (bouton Previous)
                    2424832}   # Fleche gauche (certaines telecommandes)

DEBOUNCE_S = 0.25              # delai minimum entre 2 clics (evite les doubles appuis)
_last_click_time = 0.0         # moment du dernier clic accepte


# --------------------------------------------------------------------------- #
# Fonctions principales
# --------------------------------------------------------------------------- #
def read_key():
    """Lit une touche (non bloquant). Retourne -1 si aucune touche.
    waitKeyEx donne le code COMPLET (waitKey tout court perd les touches speciales
    comme Page Up / Page Down)."""
    return cv2.waitKeyEx(1)


def key_to_click(key):
    """Transforme un code de touche en type de clic : 'left', 'right' ou None."""
    if key in LEFT_CLICK_KEYS:
        return "left"
    if key in RIGHT_CLICK_KEYS:
        return "right"
    return None


def get_click(key, pointer_pos):
    """Retourne (type_de_clic, position) ou None.
    - key         : code de touche lu avec read_key()
    - pointer_pos : position actuelle du pointeur (x, y), ou None si la main n'est pas vue
    """
    global _last_click_time

    kind = key_to_click(key)
    if kind is None or pointer_pos is None:      # pas un bouton de la telecommande / pas de pointeur
        return None

    now = time.time()
    if now - _last_click_time < DEBOUNCE_S:      # trop rapproche du clic precedent -> ignore
        return None
    _last_click_time = now

    return kind, np.asarray(pointer_pos)         # ex: ("left", array([x, y]))


# --------------------------------------------------------------------------- #
# Mode test : affiche les codes des touches pour identifier la telecommande
# --------------------------------------------------------------------------- #
def main():
    print("Appuyez sur les boutons de la telecommande (ou sur le clavier).")
    print("Cliquez d'abord sur la fenetre. Appuyez sur 'q' pour quitter.\n")

    img = np.zeros((200, 500, 3), np.uint8)      # petite fenetre noire (necessaire pour recevoir les touches)
    cv2.putText(img, "Appuyez sur la telecommande", (20, 100),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

    while True:
        cv2.imshow("Test remote", img)
        key = read_key()
        if key == -1:                            # aucune touche pressee
            continue
        if key == ord("q"):
            break
        print(f"Code detecte : {key}  ->  clic = {key_to_click(key)}")

    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()

