"""Límite de tasa: espaciado mínimo entre navegaciones a un mismo sitio (seguro para varios hilos)."""
import threading
import time


class LimitadorRitmo:
    def __init__(self):
        self.ultimo, self.separacion_min, self._cerrojo = {}, {}, threading.Lock()

    def esperar(self, clave, retardo):
        """Bloquea hasta que hayan pasado `retardo` segundos desde la navegación anterior a la misma clave (sitio).
        Devuelve lo esperado (s). Con varios hilos, cada uno reserva su turno y espera fuera del cerrojo."""
        with self._cerrojo:
            previo = self.ultimo.get(clave)
            ahora = time.time()
            turno = max(ahora, (previo or 0) + retardo)  # instante en que puede navegar
            if previo is not None:  # separación real, para comprobar que se respeta el mínimo
                self.separacion_min[clave] = min(self.separacion_min.get(clave, float("inf")), turno - previo)
            self.ultimo[clave] = turno
        esperado = max(0.0, turno - ahora)
        if esperado > 0:
            time.sleep(esperado)
        return esperado
