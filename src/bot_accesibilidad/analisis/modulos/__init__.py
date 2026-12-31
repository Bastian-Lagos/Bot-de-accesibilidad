"""Registro de módulos propios de evaluación (criterios que axe-core no cubre).

Cada criterio es una función `(page, ctx=None)` decorada con @criterio("TR-n") dentro de un archivo por pauta SENADIS, agrupado en una
carpeta por principio WCAG. Agregar un módulo no exige tocar el núcleo: basta crear la función en el archivo de su pauta
(o crear el archivo si no existe); se descubre automáticamente. Ver docs/arquitectura.md.
"""
import importlib
import logging
import pkgutil
import time

log = logging.getLogger(__name__)
REGISTRO = {}  # tr_id -> (fase, función)
_cargado = False


def criterio(tr_id, fase="escritorio"):
    """Registra la función como módulo del criterio. fase: 'escritorio' (ventana normal), 'final' (altera la página) o
    'sitio' (compara las páginas ya evaluadas: recibe `(paginas, vista)` y devuelve {url: (resultado, [hallazgos][, requiere_revision])})."""
    def deco(funcion):
        REGISTRO[tr_id] = (fase, funcion)
        return funcion
    return deco


def cargar():
    global _cargado
    if not _cargado:
        for m in pkgutil.walk_packages(__path__, __name__ + "."):
            importlib.import_module(m.name)
        _cargado = True


def ejecutar(page, fase, ctx=None):
    """Ejecuta los módulos de la fase. Devuelve ({tr_id: (resultado, [hallazgos][, requiere_revision])}, errores)."""
    cargar()
    resultados, errores = {}, []
    for tr, (f, funcion) in sorted(REGISTRO.items()):
        if f != fase:
            continue
        if ctx is not None and ctx.debe_saltar():  # tiempo excedido o el usuario pidió saltar: los criterios pendientes quedan no evaluables
            errores.append(f"módulo {tr} omitido en {page.url}: se saltó el análisis pendiente de la página")
            continue
        t0, bien = time.perf_counter(), True
        try:
            resultados[tr] = funcion(page, ctx)
        except Exception as e:  # el criterio queda no evaluable y la ejecución continúa
            bien = False
            msg = f"módulo {tr} falló en {page.url}: {str(e).splitlines()[0][:200]}"
            log.warning("  " + msg)
            errores.append(msg)
        if ctx is not None:
            ctx.modulos[tr] = (int((time.perf_counter() - t0) * 1000), bien)
    return resultados, errores


def ejecutar_sitio(paginas, vista):
    """Ejecuta los módulos de fase 'sitio' con las páginas evaluadas (PaginaEvaluada con su huella) y las listas del sitio.
    Devuelve ({tr_id: {url: (resultado, [hallazgos][, requiere_revision])}}, errores)."""
    cargar()
    cambios, errores = {}, []
    for tr, (f, funcion) in sorted(REGISTRO.items()):
        if f != "sitio":
            continue
        try:
            salida = funcion(paginas, vista)
        except Exception as e:  # el criterio queda sin evaluar y los demás continúan
            msg = f"módulo {tr} falló al comparar las páginas: {str(e).splitlines()[0][:200] if str(e) else type(e).__name__}"
            log.warning("  " + msg)
            errores.append(msg)
            continue
        if salida:
            cambios[tr] = salida
    return cambios, errores
