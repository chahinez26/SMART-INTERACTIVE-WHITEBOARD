import json
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parent / "config.json"


def read_config():
    """Lire et retourner toutes les valeurs de config.json."""
    with open(CONFIG_PATH, "r", encoding="utf-8") as file:
        return json.load(file)


def get_config_value(key):
    """Récupérer la valeur d'un paramètre."""
    config = read_config()
    return config.get(key)


def update_config(updates):
    """Mettre à jour les paramètres dans config.json."""
    config = read_config()

    for key, value in updates.items():
        if key not in config:
            raise KeyError(f"Paramètre inconnu : {key}")

        config[key] = value

    with open(CONFIG_PATH, "w", encoding="utf-8") as file:
        json.dump(config, file, indent=4, ensure_ascii=False)

    return config
