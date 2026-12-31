"""Barra de progreso de la ejecución en la terminal.

El progreso es una estimación: el bot no sabe cuántas páginas tendrá cada sitio hasta recorrerlo. Por eso, mientras un sitio sigue
descubriendo páginas o subdominios, su avance no pasa del 80 %; llega al 100 % solo cuando el sitio termina. El avance total es el
promedio de los sitios, y nunca retrocede. Sin terminal interactiva (archivo, tubería, pruebas) no dibuja nada.
"""
import contextlib
import logging
import sys
import threading
import time

TOPE_EN_CURSO = 0.8  # fracción máxima de un sitio mientras puede seguir encontrando páginas


class ProgresoNulo:
    """Sustituto sin efecto, para ejecuciones sin barra y para las pruebas."""

    def iniciar(self, sitios): pass
    def sitio_iniciado(self, nombre): pass
    def sitio_avance(self, nombre, hechas, pendientes, limite): pass
    def sitio_terminado(self, nombre): pass
    def terminar(self): pass
    def limpiar(self): pass
    def dibujar(self): pass

    @contextlib.contextmanager
    def pausa(self):
        yield


class Progreso(ProgresoNulo):
    def __init__(self, salida=None, ancho=24, intervalo=0.5):
        self.salida, self.ancho, self.intervalo = salida or sys.stdout, ancho, intervalo
        self.cerrojo = threading.RLock()
        self.sitios, self.activos, self.fraccion, self.paginas = [], {}, {}, {}
        self.t0, self.mostrada, self.parar, self.hilo, self.visible = time.monotonic(), 0, threading.Event(), None, False
        try:
            "█░".encode(getattr(self.salida, "encoding", None) or "ascii")
            self.lleno, self.vacio = "█", "░"
        except (UnicodeEncodeError, LookupError):
            self.lleno, self.vacio = "#", "-"

    @staticmethod
    def disponible(salida=None):
        salida = salida or sys.stdout
        return bool(getattr(salida, "isatty", lambda: False)())

    # ------------------------------------------------------------------ estado
    def iniciar(self, sitios):
        with self.cerrojo:
            self.sitios, self.t0, self.visible = list(sitios), time.monotonic(), True
            self.fraccion = {n: 0.0 for n in self.sitios}
            self.paginas = {n: 0 for n in self.sitios}
        self.hilo = threading.Thread(target=self._bucle, daemon=True)
        self.hilo.start()

    def sitio_iniciado(self, nombre):
        with self.cerrojo:
            self.activos[nombre] = (0, 0)
            self.fraccion.setdefault(nombre, 0.0)

    def sitio_avance(self, nombre, hechas, pendientes, limite):
        """hechas: páginas evaluadas; pendientes: páginas y subdominios ya descubiertos y aún sin visitar; limite: máximo del sitio."""
        with self.cerrojo:
            objetivo = max(1, min(limite, hechas + pendientes))
            f = TOPE_EN_CURSO * min(1.0, hechas / objetivo)
            self.fraccion[nombre] = max(self.fraccion.get(nombre, 0.0), min(f, TOPE_EN_CURSO))  # nunca retrocede
            self.activos[nombre] = (hechas, objetivo)
            self.paginas[nombre] = hechas

    def sitio_terminado(self, nombre):
        with self.cerrojo:
            self.fraccion[nombre] = 1.0
            self.activos.pop(nombre, None)

    def total(self):
        with self.cerrojo:
            return sum(self.fraccion.values()) / len(self.fraccion) if self.fraccion else 0.0

    # ------------------------------------------------------------------ dibujo
    def linea(self):
        with self.cerrojo:
            f = self.total()
            llenos = int(round(f * self.ancho))
            hechos = sum(1 for v in self.fraccion.values() if v >= 1.0)
            seg = int(time.monotonic() - self.t0)
            activos = list(self.activos.items())
            texto = f"[{self.lleno * llenos}{self.vacio * (self.ancho - llenos)}] {100 * f:3.0f} % · sitios {hechos}/{len(self.fraccion)} · " \
                    f"páginas {sum(self.paginas.values())} · {seg // 60:02d}:{seg % 60:02d}"
            if activos:
                nombre, (h, o) = activos[0]
                texto += f" · {nombre[:28]} " + (f"{h}/{o}" if o else "iniciando") + (f" (+{len(activos) - 1})" if len(activos) > 1 else "")
            return texto

    def dibujar(self):
        with self.cerrojo:
            if not self.visible:
                return
            linea = self.linea()
            self.salida.write("\r" + linea + " " * max(0, self.mostrada - len(linea)))
            self.salida.flush()
            self.mostrada = len(linea)

    def limpiar(self):
        """Borra la línea de la barra para escribir un mensaje encima."""
        with self.cerrojo:
            if self.visible and self.mostrada:
                self.salida.write("\r" + " " * self.mostrada + "\r")
                self.mostrada = 0

    @contextlib.contextmanager
    def pausa(self):
        """Oculta la barra mientras se le hace una pregunta al usuario."""
        with self.cerrojo:
            self.limpiar()
            antes, self.visible = self.visible, False
        try:
            yield
        finally:
            with self.cerrojo:
                self.visible = antes
                self.dibujar()

    def _bucle(self):
        while not self.parar.wait(self.intervalo):
            self.dibujar()

    def terminar(self):
        self.parar.set()
        with self.cerrojo:
            if self.visible:
                self.fraccion = {n: (1.0 if v >= TOPE_EN_CURSO and n not in self.activos else v) for n, v in self.fraccion.items()}
                self.dibujar()
                self.salida.write("\n")
                self.salida.flush()
            self.visible, self.mostrada = False, 0


class ManejadorConsola(logging.StreamHandler):
    """Escribe el registro en la consola sin pisar la barra de progreso (la borra, escribe y la vuelve a dibujar)."""

    def __init__(self, progreso=None, stream=None):
        super().__init__(stream)
        self.progreso = progreso or ProgresoNulo()

    def emit(self, record):
        with self.lock:
            self.progreso.limpiar()
            super().emit(record)
            self.progreso.dibujar()
