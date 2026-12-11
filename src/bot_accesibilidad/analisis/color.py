"""Colores y razón de contraste según la fórmula de WCAG (luminancia relativa)."""
import re


def parse(texto):
    """'rgb(1, 2, 3)' o 'rgba(1, 2, 3, 0.5)' -> (r, g, b, a); None si no se puede interpretar."""
    if not texto or not texto.startswith("rgb"):
        return None
    n = re.findall(r"[\d.]+", texto)
    if len(n) < 3:
        return None
    return float(n[0]), float(n[1]), float(n[2]), float(n[3]) if len(n) > 3 else 1.0


def mezclar(color, fondo):
    """Compone un color con transparencia sobre un fondo opaco (r, g, b)."""
    r, g, b, a = color
    return tuple(c * a + f * (1 - a) for c, f in zip((r, g, b), fondo))


def luminancia(rgb):
    def canal(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (canal(c) for c in rgb[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contraste(c1, c2):
    """Razón de contraste de 1:1 a 21:1 entre dos colores opacos (r, g, b)."""
    l1, l2 = sorted((luminancia(c1), luminancia(c2)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)
