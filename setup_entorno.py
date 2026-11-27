#!/usr/bin/env python3
"""Verifica que el sistema tenga lo necesario para ejecutar el bot e instala lo que falte.

Usa solo la biblioteca estándar, de modo que pueda ejecutarse antes de tener las dependencias.
Uso independiente:  python setup_entorno.py
"""
import importlib.util
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).parent
# módulo -> paquete pip. Versiones mínimas (las antiguas exigen compilar dependencias en Python nuevos).
# Cuando todo funcione, fije las versiones reales con:  pip freeze > requirements.txt
DEPENDENCIAS = {"playwright": "playwright>=1.56", "reportlab": "reportlab>=4.2"}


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
            pw.chromium.launch(headless=True).close()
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
    import evaluador  # solo usa la biblioteca estándar
    ok = True
    for nombre in ("matriz_trazabilidad.csv", "axe.min.js", "axe_es.json"):
        if not (AQUI / nombre).is_file():
            log(f"Falta el archivo {nombre} en {AQUI}")
            ok = False
    if ok:
        try:
            evaluador.verificar_axe(AQUI / "axe.min.js")
            evaluador.verificar_axe_es(AQUI / "axe_es.json")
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
