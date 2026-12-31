"""Formatos de presentación comunes a los reportes."""
from datetime import datetime


def fecha_legible(fecha):
    """«20261231_014446» (formato de los nombres de archivo) -> «31/12/2026 01:44»; un texto que no calza se devuelve tal cual."""
    try:
        return datetime.strptime(fecha, "%Y%m%d_%H%M%S").strftime("%d/%m/%Y %H:%M")
    except (TypeError, ValueError):
        return str(fecha)
