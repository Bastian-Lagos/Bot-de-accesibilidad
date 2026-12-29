"""Verifica que el sistema tenga lo necesario para ejecutar el bot e instala lo que falte.

Usa solo la biblioteca estándar en este archivo, de modo que pueda ejecutarse antes de tener las dependencias.
Uso independiente:  python -m bot_accesibilidad.entorno.verificador
"""
import importlib.util
import subprocess
import sys

from bot_accesibilidad import config
from bot_accesibilidad.rastreo import lanzador
from bot_accesibilidad.analisis import matriz

# módulo -> paquete pip. Versiones mínimas (las antiguas exigen compilar dependencias en Python nuevos).
DEPENDENCIAS = {"playwright": "playwright>=1.56", "reportlab": "reportlab>=4.2", "PIL": "pillow>=10", "openpyxl": "openpyxl>=3.1"}
if sys.version_info < (3, 11):  # tomllib viene con Python 3.11; antes se usa el paquete equivalente
    DEPENDENCIAS["tomli"] = "tomli>=2"


def _ejecutar(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def _paquetes(log):
    for modulo, paquete in DEPENDENCIAS.items():
        if importlib.util.find_spec(modulo):
            continue
        log(f"Falta {modulo}: instalando {paquete}...")
        r = _ejecutar([sys.executable, "-m", "pip", "install", paquete])
        if r.returncode != 0:
            log(f"No se pudo instalar {paquete}:\n{(r.stderr or r.stdout).strip()[-400:]}")
            log(f"Su versión de Python es {sys.version.split()[0]}. Si el error menciona 'greenlet' o 'Failed building wheel',")
            log("pip está intentando compilar una dependencia: actualice pip (python -m pip install --upgrade pip) y repita;")
            log("si persiste, use Python 3.12 o 3.13 de 64 bits (python.org) en un entorno virtual nuevo.")
            return False
    return True


def _navegador_funciona():
    try:
        from playwright.sync_api import sync_playwright
        pw = sync_playwright().start()
        try:
            lanzador.lanzar(pw).close()
        finally:
            pw.stop()
        return True
    except Exception:
        return False


def _navegador(log):
    if _navegador_funciona():
        return True
    log("Falta el navegador de Playwright: instalando Chromium (puede tardar)...")
    r = _ejecutar([sys.executable, "-m", "playwright", "install", "chromium"])
    if r.returncode != 0 or not _navegador_funciona():
        log(f"No se pudo instalar o iniciar Chromium:\n{(r.stderr or r.stdout).strip()[-400:]}")
        log("En Linux puede requerir dependencias del sistema: python -m playwright install-deps chromium")
        return False
    return True


def _archivos(log):
    ok = True
    for ruta in (config.RUTA_MATRIZ, config.RUTA_AXE, config.RUTA_AXE_ES):
        if not ruta.is_file():
            log(f"Falta el archivo de datos {ruta}")
            ok = False
    if ok:
        try:
            matriz.verificar_axe(config.RUTA_AXE)
            matriz.verificar_axe_es(config.RUTA_AXE_ES)
        except ValueError as e:
            log(str(e))
            ok = False
    return ok


def asegurar_entorno(log=print):
    """Devuelve True si todo está listo (instalando lo que falte)."""
    return _paquetes(log) and _navegador(log) and _archivos(log)


if __name__ == "__main__":
    if asegurar_entorno():
        print("Entorno listo: dependencias, navegador y archivos de datos verificados.")
        sys.exit(0)
    sys.exit(1)
