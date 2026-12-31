"""Interfaz de línea de comandos: argumentos y preguntas al usuario."""
import argparse
import sys
import threading

from bot_accesibilidad import config
from bot_accesibilidad.entradas import ErrorParametro
from bot_accesibilidad.progreso import ProgresoNulo


class Interaccion:
    """Preguntas al usuario. Sin terminal interactivo se aplican valores por defecto seguros."""

    def __init__(self, a):
        self.a = a
        self.interactivo = sys.stdin.isatty()
        self.progreso, self.pregunta = ProgresoNulo(), threading.Lock()

    def avisar(self, texto):
        print(texto)

    def preguntar(self, texto):
        """Pregunta sí/no (sin valor por defecto) hasta obtener una respuesta válida."""
        print(texto)
        while True:
            try:
                r = input("¿Acepta? [s/n]: ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                return False
            if r in ("s", "si", "sí", "y", "yes"):
                return True
            if r in ("n", "no"):
                return False

    def confirmar_bd(self, mensaje):
        """Permiso para crear o actualizar la base de datos (--crear-bd lo da por concedido)."""
        if self.a.crear_bd:
            return True
        if not self.interactivo:
            print(f"{mensaje}\nSin terminal interactivo: use --crear-bd para autorizarlo.")
            return False
        try:
            return input(f"{mensaje} [S/n]: ").strip().lower() in ("", "s", "si", "sí", "y", "yes")
        except (EOFError, KeyboardInterrupt):
            return False

    def elegir_imagenes(self):
        if self.a.imagenes:
            return self.a.imagenes == "si"
        if not self.interactivo:
            return False
        try:
            r = input("¿Incluir capturas de pantalla de los elementos con infracción (1 por criterio y sitio)?\n"
                      "Aumenta el tamaño de la salida [s/N]: ")
        except (EOFError, KeyboardInterrupt):
            return False
        return r.strip().lower() in ("s", "si", "sí", "y", "yes")

    def elegir_reportes(self):
        if self.a.reportes:
            return self.a.reportes
        if not self.interactivo:
            return "ambos"
        print("\n¿Qué reportes desea generar?\n  1) Un solo reporte unificado con los resultados de todos los sitios"
              "\n  2) Un reporte individual por cada sitio\n  3) Ambos")
        opciones = {"1": "unificado", "2": "individual", "3": "ambos"}
        while True:
            try:
                r = input("Opción [3]: ").strip().lower() or "3"
            except (EOFError, KeyboardInterrupt):
                return "ambos"
            r = opciones.get(r, r)
            if r in ("unificado", "individual", "ambos"):
                return r
            print("Opción no válida. Escriba 1, 2 o 3.")

    def confirmar_redireccion(self, destino):
        """Exige escribir CONTINUAR para evaluar otro dominio; sin terminal interactivo se cancela."""
        if not self.interactivo:
            return False
        with self.progreso.pausa(), self.pregunta:  # una sola pregunta a la vez, con la barra oculta
            return input(f"⚠ La dirección inicial redirige a otro dominio: {destino}\n  Escriba CONTINUAR para evaluarlo: ").strip() == "CONTINUAR"


def construir_parser():
    ap = argparse.ArgumentParser(prog="bot-accesibilidad", description="Bot de evaluación de accesibilidad web gubernamental")
    ap.add_argument("--version", action="version", version=f"%(prog)s {config.VERSION}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    ev = sub.add_parser("evaluar", help="evalúa uno o más sitios (sin sitios ni --lista: los 10 sitios por defecto)")
    ev.add_argument("urls", nargs="*", help="direcciones iniciales (http/https)")
    ev.add_argument("--lista", help="archivo CSV (url,nombre) o TXT con los sitios")
    ev.add_argument("--max-paginas", type=int, default=10)
    ev.add_argument("--max-subdominios", type=int, default=4)
    ev.add_argument("--max-minutos-sitio", type=int, default=config.MINUTOS_MAX_SITIO,
                    help="tiempo máximo de evaluación de cada sitio, en minutos; al agotarse se entregan las páginas ya evaluadas")
    ev.add_argument("--paralelo", type=int, default=None, metavar="N",
                    help="sitios que se evalúan a la vez (1 a 4; cada uno usa su propio navegador). Por defecto: automático, hasta 3 según la cantidad de sitios")
    ev.add_argument("--sin-barra", action="store_true", help="no muestra la barra de progreso (solo las líneas de registro)")
    ev.add_argument("--max-por-patron", type=int, default=1,
                    help="páginas a evaluar por cada tipo de dirección (p. ej. /articulos/{v}); por defecto 1")
    ev.add_argument("--reportes", choices=["unificado", "individual", "ambos"],
                    help="tipo de reporte a generar; si se omite, se pregunta al finalizar")
    ev.add_argument("--imagenes", choices=["si", "no"],
                    help="incluir capturas de pantalla de las infracciones (1 por criterio y sitio); si se omite, se pregunta al iniciar")
    ev.add_argument("--metricas", choices=["si", "no"],
                    help="guardar métricas de funcionamiento del bot; si se omite se usa la decisión guardada en .env")
    ev.add_argument("--sin-interaccion", action="store_true",
                    help="no simula teclado ni puntero en las páginas (más rápido); los criterios que lo requieren quedan no evaluables")
    ev.add_argument("--crear-bd", action="store_true",
                    help="autoriza crear o actualizar la base de datos sin preguntar (necesario sin terminal interactivo)")
    ev.add_argument("--listas", help="archivo TOML con listas de detección propias (por defecto, listas_personalizadas.toml si existe); ver docs/listas_deteccion.md")
    ev.add_argument("--salida", default="salida")
    rv = sub.add_parser("revisar", help="lee una hoja de revisión manual llena, recalcula el puntaje y registra la comparación")
    rv.add_argument("archivo", help="hoja de cálculo (.xlsx) generada en la carpeta revision_manual")
    rv.add_argument("--bd", help="base de datos de la ejecución (por defecto se busca resultados.sqlite junto a las carpetas de reportes)")
    rv.add_argument("--salida", help="carpeta del archivo comparativo (por defecto, la del archivo de entrada)")
    rv.add_argument("--crear-bd", action="store_true", help="autoriza actualizar la estructura de la base de datos si hace falta")
    return ap


def main(argv=None):
    from bot_accesibilidad.ejecucion import ejecutar
    a = construir_parser().parse_args(argv)  # argparse devuelve código 2 ante parámetros inválidos
    if a.cmd == "revisar":
        from bot_accesibilidad.reportes.revision.comando import ejecutar as revisar
        return revisar(a)
    try:
        return ejecutar(a, Interaccion(a))
    except ErrorParametro as e:
        print(f"Error de parámetros: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
