"""Análisis de una página: axe-core + módulos propios + ubicaciones + capturas, consolidados por criterio."""
import logging

from bot_accesibilidad.analisis import axe, modulos, ubicacion
from bot_accesibilidad.analisis.modulos import huella
from bot_accesibilidad.analisis.contexto import Contexto
from bot_accesibilidad.analisis.matriz import tiene_manual
from bot_accesibilidad.modelos import ResultadoCriterio

log = logging.getLogger(__name__)


def analizar_pagina(page, matriz, axe_js, axe_es=None, capturador=None, ctx=None):
    """Devuelve ({tr_id: ResultadoCriterio} para los 60 criterios, lista de errores de análisis)."""
    ctx = ctx or Contexto(page)
    res = {m["id"]: ResultadoCriterio() for m in matriz}
    resultados_axe, errores = axe.ejecutar_axe(page, axe_js, axe_es)
    axe.aplicar_resultados(resultados_axe or axe.VACIO, matriz, res)  # sin resultado: criterios no evaluables

    errores += _modulos(page, "escritorio", res, ctx)
    for paso, accion in (("ubicaciones", lambda: ubicacion.describir(page, res)),
                         ("capturas", lambda: capturador.capturar(page, res) if capturador else None)):
        try:
            accion()
        except Exception as e:
            msg = f"paso '{paso}' falló en {page.url}: {str(e).splitlines()[0][:200]}"
            log.warning("  " + msg)
            errores.append(msg)
    errores += _modulos(page, "final", res, ctx)  # los módulos que alteran la página (p. ej. reflujo) van al final
    try:  # datos para los criterios que comparan páginas (los resuelve el sitio al terminar el recorrido)
        ctx.huella = huella.extraer(page, ctx)
    except Exception as e:
        msg = f"huella de la página falló en {page.url}: {str(e).splitlines()[0][:200]}"
        log.warning("  " + msg)
        errores.append(msg)

    for m in matriz:  # componente manual => sujeto a revisión
        x = res[m["id"]]
        if tiene_manual(m["via_verificacion"]) and x.resultado in ("infraccion", "sin_infraccion"):
            x.sujeto = True
    return res, errores


def _modulos(page, fase, res, ctx):
    resultados, errores = modulos.ejecutar(page, fase, ctx)
    for tr, salida in resultados.items():
        r, hs = salida[0], salida[1]
        res[tr].poner(r, "modulo_propio")
        res[tr].hallazgos.extend(hs)
        if len(salida) > 2 and salida[2] and r in ("infraccion", "sin_infraccion"):  # el módulo pide revisión manual
            res[tr].sujeto = True
    return errores
