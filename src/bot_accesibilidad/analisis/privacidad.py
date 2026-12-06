"""Limpieza de datos que no deben almacenarse."""
import re

from bot_accesibilidad.config import MAX_FRAGMENTO


def limpiar_html(h):
    """Nunca persistir valores de campos de formulario; recorta el fragmento al máximo permitido."""
    h = re.sub(r'(\svalue\s*=\s*)("[^"]*"|\'[^\']*\')', r'\1"[valor omitido]"', h or "")
    return h[:MAX_FRAGMENTO]
