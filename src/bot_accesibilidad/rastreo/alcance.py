"""Delimitación del alcance del recorrido: hosts, dominios, patrones de dirección y validez de URLs."""
import re
from urllib.parse import urldefrag, urlparse


def host(u):
    return (urlparse(u).hostname or "").lower()


def sin_www(h):
    return h[4:] if h.startswith("www.") else h


def normalizar(u):
    p = urlparse(urldefrag(u)[0])
    return p._replace(scheme=p.scheme.lower(), netloc=p.netloc.lower()).geturl()


def clasificar(h, principales, base):
    """Clasifica un host como principal, derivado (subdominio del dominio base) o externo."""
    if sin_www(h) in {sin_www(p) for p in principales}:
        return "principal"
    return "derivado" if h.endswith("." + base) else "externo"


def patron_url(u):
    """Plantilla de una dirección: reemplaza los segmentos variables (números, identificadores, textos con
    tres o más dígitos seguidos o slugs largos de artículos) por {v} y conserva solo los nombres de los parámetros de consulta.
    Dos direcciones con la misma plantilla se consideran del mismo tipo de página."""
    p = urlparse(u)
    segs = []
    for seg in (x for x in p.path.split("/") if x):
        palabras = [w for w in re.split(r"[-_]", seg) if w]
        variable = (re.fullmatch(r"[0-9a-fA-F-]{8,}", seg) or re.search(r"\d{3,}", seg) or len(palabras) >= 4)
        segs.append("{v}" if variable else seg.lower())
    consulta = "&".join(sorted({q.split("=")[0] for q in p.query.split("&") if q}))
    return "/" + "/".join(segs) + ("?" + consulta if consulta else "")


def accion_destructiva(u):
    """True si abrir la dirección con GET podría ejecutar una acción (cerrar sesión, eliminar, dar de baja): el bot no la visita."""
    from bot_accesibilidad import config
    p = urlparse(u)
    consulta = p.query.lower()
    if any(c in consulta for c in config.CONSULTAS_ACCION):
        return True
    for seg in (x.lower() for x in p.path.split("/") if x):
        base = seg.rsplit(".", 1)[0] if "." in seg else seg
        if base in config.SEGMENTOS_ACCION or base.startswith(tuple(s + sep for s in config.SEGMENTOS_ACCION for sep in ("-", "_"))):
            return True
    return False


def url_valida(u):
    p = urlparse(u)
    return p.scheme in ("http", "https") and bool(p.hostname)
