"""Configuración central del registro de actividad (archivo y consola)."""
import logging
from pathlib import Path

RAIZ = "bot_accesibilidad"


def configurar(carpeta, fecha):
    """Crea registro_<fecha>.log en la carpeta de salida y deja la salida por consola. Devuelve la ruta del archivo."""
    log = logging.getLogger(RAIZ)
    log.setLevel(logging.INFO)
    log.handlers.clear()
    log.propagate = False
    archivo = Path(carpeta) / f"registro_{fecha}.log"
    fh = logging.FileHandler(archivo, encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    ch = logging.StreamHandler()
    ch.setFormatter(logging.Formatter("%(message)s"))
    log.addHandler(fh)
    log.addHandler(ch)
    return archivo
