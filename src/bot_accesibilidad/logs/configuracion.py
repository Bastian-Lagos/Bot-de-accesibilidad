"""Configuración central del registro de actividad (archivo y consola)."""
import logging
import threading
from pathlib import Path

RAIZ = "bot_accesibilidad"
sitio_actual = threading.local()  # sitio que evalúa el hilo actual (solo se usa cuando hay varios sitios a la vez)


class FiltroSitio(logging.Filter):
    """Antepone [sitio] a cada mensaje cuando varios sitios se evalúan a la vez, para saber a cuál pertenece."""

    def filter(self, record):
        nombre = getattr(sitio_actual, "nombre", None)
        if nombre and not getattr(record, "_con_sitio", False):
            record.msg, record._con_sitio = f"[{nombre}] {str(record.msg).lstrip()}", True
        return True


def configurar(carpeta, fecha, progreso=None):
    """Crea registro_<fecha>.log en la carpeta de salida y deja la salida por consola (sin pisar la barra de progreso).
    Devuelve la ruta del archivo."""
    from bot_accesibilidad.progreso import ManejadorConsola
    log = logging.getLogger(RAIZ)
    log.setLevel(logging.INFO)
    log.handlers.clear()
    log.propagate = False
    archivo = Path(carpeta) / f"registro_{fecha}.log"
    fh = logging.FileHandler(archivo, encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    ch = ManejadorConsola(progreso)
    ch.setFormatter(logging.Formatter("%(message)s"))
    filtro = FiltroSitio()  # en los manejadores: los filtros de un logger no alcanzan a los mensajes de sus hijos
    fh.addFilter(filtro)
    ch.addFilter(filtro)
    log.addHandler(fh)
    log.addHandler(ch)
    return archivo
