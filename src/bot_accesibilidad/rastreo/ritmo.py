"""Límite de tasa: espaciado mínimo entre navegaciones a un mismo sitio."""
import time


class LimitadorRitmo:
    def __init__(self):
        self.ultimo, self.separacion_min = {}, {}

    def esperar(self, clave, retardo):
        """Bloquea hasta que hayan pasado `retardo` segundos desde la navegación anterior a la misma clave (sitio)."""
        previo = self.ultimo.get(clave)
        falta = retardo - (time.time() - (previo or 0))
        if falta > 0:
            time.sleep(falta)
        ahora = time.time()
        if previo is not None:  # separación real, para comprobar que se respeta el mínimo
            self.separacion_min[clave] = min(self.separacion_min.get(clave, float("inf")), ahora - previo)
        self.ultimo[clave] = ahora
