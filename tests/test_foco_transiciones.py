"""Versión 0.1.9: el indicador de foco se mide cuando termina su transición (sin falsos positivos por valores a medias)."""
import pytest

from bot_accesibilidad.analisis.contexto import Contexto
from bot_accesibilidad.analisis.modulos.principio_2_operable.pauta_2_4_navegable import (
    _sombras, apariencia_del_foco, foco_visible)

H = '<!doctype html><html lang="es"><head><meta charset="utf-8"><title>t</title><style>body{margin:8px}a{display:inline-block;margin:8px}%s</style></head><body>'


def _cargar(pagina, servidor, estilos, cuerpo):
    pagina.goto(servidor(H % estilos + cuerpo + "</body></html>", "index.html"))
    return Contexto(pagina)


def _violaciones(hs):
    return sorted(h.selector for h in hs if h.tipo == "violacion")


def _incompletos(hs):
    return sorted(h.selector for h in hs if h.tipo == "incompleto")


def test_una_sombra_de_cero_px_no_es_un_indicador():
    assert _sombras("rgba(0, 0, 0, 0) 0px 0px 0px 0px") == []
    assert _sombras("rgb(0, 0, 0) 0px 0px 0px 3px") == [("rgb(0, 0, 0)", 3.0)]
    assert _sombras("rgb(0, 0, 0) 0px 0px 6px 0px") == [("rgb(0, 0, 0)", 3.0)]


@pytest.mark.navegador
def test_un_indicador_con_transicion_corta_se_mide_al_terminar(pagina, servidor):
    estilos = "a{outline:none;transition:box-shadow .4s} a:focus{box-shadow:0 0 0 3px #000}"
    ctx = _cargar(pagina, servidor, estilos, '<a href="#1" id="a">uno</a> <a href="#2" id="b">dos</a>')
    resultado, hs, _ = apariencia_del_foco(pagina, ctx)
    assert resultado == "sin_infraccion" and not hs  # sin esperar daría «0 px, contraste 1.0:1»
    assert foco_visible(pagina, ctx)[0] == "sin_infraccion"


@pytest.mark.navegador
def test_una_transicion_que_no_termina_a_tiempo_queda_para_revision_y_no_como_infraccion(pagina, servidor):
    estilos = "a{outline:none;transition:box-shadow 3s linear} a:focus{box-shadow:0 0 0 1px #888}"
    ctx = _cargar(pagina, servidor, estilos, '<a href="#1" id="a">uno</a>')
    resultado, hs, sujeto = apariencia_del_foco(pagina, ctx)
    assert resultado == "sin_infraccion" and sujeto and _violaciones(hs) == []  # medir a mitad de camino no prueba nada


@pytest.mark.navegador
def test_un_indicador_fino_sin_transicion_sigue_siendo_infraccion(pagina, servidor):
    estilos = "a{outline:none} a:focus{box-shadow:0 0 0 1px #888}"
    ctx = _cargar(pagina, servidor, estilos, '<a href="#1" id="a">uno</a>')
    resultado, hs, _ = apariencia_del_foco(pagina, ctx)
    assert resultado == "infraccion" and _violaciones(hs) == ["a#a"]
