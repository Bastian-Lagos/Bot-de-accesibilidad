"""robots.txt: lectura con el mismo navegador del recorrido e interpretación de sus reglas."""
import logging
import time
from urllib.robotparser import RobotFileParser

from bot_accesibilidad import config
from bot_accesibilidad.rastreo import lanzador

log = logging.getLogger(__name__)


class ReglasRobots:
    """Interpreta un robots.txt. texto=None significa sin restricciones (o modo restrictivo, que se maneja aparte)."""

    def __init__(self, texto, modo, detalle):
        self.rp, self.delay, self.modo, self.detalle = RobotFileParser(), None, modo, detalle
        if texto is None:
            self.rp.allow_all = True
        else:
            self.rp.parse(texto.splitlines())
            self.rp.modified()
            self.delay = self.rp.crawl_delay(config.UA)

    def permite(self, url):
        return self.rp.can_fetch(config.UA, url)


def leer_robots(browser, netloc, esquema, clave, limitador):
    """Obtiene robots.txt con el mismo navegador (misma identificación y certificados que el resto del recorrido).
    4xx = sin restricciones; 429, 5xx o falla de red (tras reintentos) = modo restrictivo.
    Devuelve (texto o None, modo, detalle)."""
    detalle = "sin respuesta"
    for intento in range(config.REINTENTOS + 1):
        limitador.esperar(clave, config.RETARDO_MIN)
        ctx = browser.new_context(user_agent=config.UA, **lanzador.OPCIONES_CONTEXTO)
        try:
            resp = ctx.new_page().goto(f"{esquema}://{netloc}/robots.txt", wait_until="domcontentloaded", timeout=config.TIMEOUT_NAV)
            c = resp.status
            if c == 200:
                if "html" in resp.headers.get("content-type", ""):
                    return None, "normal", "la respuesta no es un robots.txt válido (HTML): sin restricciones"
                return resp.text(), "normal", "leído correctamente"
            if c != 429 and c < 500:
                return None, "normal", f"respuesta HTTP {c}: se considera sin restricciones"
            detalle = f"respuesta HTTP {c}"
        except Exception as e:
            detalle = str(e).splitlines()[0][:120]
            if "ERR_NAME_NOT_RESOLVED" in detalle:
                break
        finally:
            ctx.close()
        time.sleep(config.RETARDO_MIN * 2 ** intento)
    return None, "restrictivo", detalle
