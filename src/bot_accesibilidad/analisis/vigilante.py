"""Cronómetro por página: avisa si el análisis tarda y permite saltar los criterios pendientes sin detener el trabajo.

A los TIEMPO_AVISO_PAGINA segundos avisa al usuario, que puede pulsar S para saltar la página (en macOS y Linux, S y Enter);
si no responde, el análisis continúa. A los TIEMPO_MAX_PAGINA segundos los criterios pendientes se omiten solos. Los criterios
omitidos quedan como no evaluables. Las comprobaciones se hacen en los puntos de control de los módulos (cooperativo).
"""
import logging
import sys
import threading
import time

from bot_accesibilidad import config

log = logging.getLogger(__name__)


class EscuchaTecla:
    """Escucha en segundo plano si el usuario pulsa «S»; solo actúa con una terminal interactiva."""

    def __init__(self):
        self._parar, self._pulsada, self._hilo = threading.Event(), threading.Event(), None

    def iniciar(self):
        """Devuelve True si quedó escuchando (hay terminal interactiva)."""
        if not sys.stdin or not sys.stdin.isatty():
            return False
        self._hilo = threading.Thread(target=self._bucle, daemon=True)
        self._hilo.start()
        return True

    def _bucle(self):
        try:
            if sys.platform.startswith("win"):
                import msvcrt
                while not self._parar.is_set():
                    if msvcrt.kbhit() and msvcrt.getwch().lower() == "s":
                        self._pulsada.set()
                        return
                    time.sleep(0.1)
            else:
                import select
                while not self._parar.is_set():
                    if select.select([sys.stdin], [], [], 0.2)[0] and sys.stdin.readline().strip().lower() == "s":
                        self._pulsada.set()
                        return
        except Exception:
            pass

    @property
    def pulsada(self):
        return self._pulsada.is_set()

    def detener(self):
        self._parar.set()


class EscuchaNula:
    """Sin escucha de teclado: se usa cuando varios sitios se evalúan a la vez (no se sabría a qué página se refiere la tecla)."""

    def iniciar(self):
        return False

    pulsada = False

    def detener(self):
        pass


class Vigilante:
    def __init__(self, t_aviso=config.TIEMPO_AVISO_PAGINA, t_max=config.TIEMPO_MAX_PAGINA, reloj=time.monotonic,
                 fabrica_escucha=EscuchaTecla, avisar=log.warning):
        self.t_aviso, self.t_max, self.reloj, self.fabrica, self.avisar = t_aviso, t_max, reloj, fabrica_escucha, avisar
        self.saltar, self.razon, self.avisado, self.escucha, self.url, self.t0 = False, None, False, None, "", reloj()

    def iniciar(self, url):
        self.url, self.t0 = url, self.reloj()

    def revisar(self):
        """Punto de control: devuelve True si hay que abandonar el análisis pendiente de esta página."""
        if self.saltar:
            return True
        t = self.reloj() - self.t0
        if t >= self.t_aviso and not self.avisado:
            self.avisado, self.escucha = True, self.fabrica()
            if self.escucha.iniciar():
                self.avisar(f"El programa se está tardando más de lo esperado en esta página ({self.url}). ¿Deseas saltar esta "
                            "página y continuar con la siguiente? Pulsa S para saltarla (en macOS y Linux, S y Enter); "
                            "si no respondes, el análisis continúa.")
            else:
                self.avisar(f"El análisis de {self.url} lleva más de {self.t_aviso} s; si pasa de {self.t_max} s se omitirán "
                            "los criterios pendientes de esta página.")
        if self.escucha and self.escucha.pulsada:
            self.saltar, self.razon = True, "a pedido del usuario"
        elif t >= self.t_max:
            self.saltar, self.razon = True, f"superó {self.t_max} s"
        if self.saltar:
            self.avisar(f"Se omiten los criterios pendientes de esta página ({self.razon}); quedan como no evaluables.")
        return self.saltar

    def detener(self):
        if self.escucha:
            self.escucha.detener()
