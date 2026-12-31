"""Contexto de análisis de una página: estado compartido entre módulos (cronómetro, interacción, resultados reutilizables)."""


class Contexto:
    def __init__(self, page, vigilante=None, interaccion=True, listas=None):
        self.page, self.vigilante, self.interaccion, self._memo = page, vigilante, interaccion, {}
        self.nativos_restaurados = 0  # funciones nativas que la página había reemplazado y se restauraron antes del análisis
        self.tiempos = {}  # ms por fase del análisis (axe, módulos, ubicaciones, capturas...)
        self.modulos = {}  # tr_id -> (ms, correcto) de cada módulo propio ejecutado en la página
        self.axe_ok = True
        self.huella = None  # datos de la página para los criterios que comparan varias páginas (se llena al terminar el análisis)
        self.listas = listas  # Listas de detección de la ejecución (ver analisis/listas.py); None = solo las distribuidas

    def debe_saltar(self):
        """True si se debe abandonar el análisis pendiente (tiempo excedido o solicitud del usuario)."""
        return bool(self.vigilante and self.vigilante.revisar())

    def memo(self, clave, calcular):
        """Calcula una vez por página y reutiliza (p. ej. el recorrido de teclado, que varios criterios comparten)."""
        if clave not in self._memo:
            self._memo[clave] = calcular()
        return self._memo[clave]

    def teclado(self):
        from bot_accesibilidad.analisis import teclado
        return self.memo("teclado", lambda: teclado.recorrer(self.page, self))
