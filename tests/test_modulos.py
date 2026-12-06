import collections

import pytest

from bot_accesibilidad import config
from bot_accesibilidad.analisis import axe, matriz as matriz_mod, modulos
from bot_accesibilidad.analisis.consolidacion import analizar_pagina
from bot_accesibilidad.analisis.modulos.principio_1_perceptible.pauta_1_4_distinguible import reflujo
from bot_accesibilidad.analisis.modulos.principio_2_operable.pauta_2_5_modalidades_de_entrada import tamano_objetivo
from tests.conftest import GIF

MATRIZ, _ = matriz_mod.cargar_matriz(config.RUTA_MATRIZ)
AXE_JS = config.RUTA_AXE.read_text(encoding="utf-8")
CABECERA = '<!doctype html><html lang="es"><head><meta charset="utf-8"><title>t</title><style>body{margin:8px;font-family:sans-serif}%s</style></head><body>'


def _analizar(pagina, servidor, html):
    pagina.goto(servidor(html))
    return analizar_pagina(pagina, MATRIZ, AXE_JS)[0]


# ------------------------------------------------------------------ TR-15 reflujo
@pytest.mark.navegador
def test_reflujo_senala_solo_los_elementos_que_ensanchan_la_pagina(pagina, servidor):
    html = (CABECERA % ".ancho{width:600px;background:#fcc} .fijo{position:fixed;left:0;top:0;width:900px;height:10px}"
            ".cont{overflow-x:auto;width:100%}") + f"""
<h1>Título</h1><p>Texto normal que se adapta al ancho de la ventana.</p>
<div class="ancho" id="culpable">Bloque de 600 px</div>
<div class="fijo">Barra fija (no cuenta)</div>
<div class="cont"><table style="width:900px"><tr><td>tabla dentro de un contenedor desplazable</td></tr></table></div>
<img id="grande" src="{GIF}" width="500" height="20"></body></html>"""
    pagina.goto(servidor(html))
    resultado, hallazgos, sujeto = reflujo(pagina)
    assert resultado == "infraccion" and sujeto is True
    reales = [h for h in hallazgos if h.tipo == "violacion"]
    assert [h.selector for h in reales] == ["div#culpable"]  # no marca toda la página, ni lo fijo, ni lo contenido
    assert "600 px" in reales[0].detalle and "320 px" in reales[0].detalle and reales[0].ubicacion
    assert [h.selector for h in hallazgos if h.tipo == "incompleto"] == ["img#grande"]  # 2D: posible excepción


@pytest.mark.navegador
def test_reflujo_solo_contenido_de_dos_dimensiones_queda_para_revision(pagina, servidor):
    pagina.goto(servidor(CABECERA % "" + '<table style="width:900px"><tr><td>Tabla de datos ancha</td></tr></table></body></html>'))
    resultado, hallazgos, sujeto = reflujo(pagina)
    assert resultado == "sin_infraccion" and sujeto is True and hallazgos[0].tipo == "incompleto"


@pytest.mark.navegador
def test_reflujo_pagina_adaptable_cumple(pagina, servidor):
    pagina.goto(servidor(CABECERA % "img{max-width:100%}" + f'<h1>Hola</h1><p>Texto.</p><img src="{GIF}" width="2000" height="10"></body></html>'))
    assert reflujo(pagina) == ("sin_infraccion", [])


# ------------------------------------------------------------------ TR-37 (axe-core) y TR-60 (módulo propio)
ICONOS = CABECERA % ".ic{display:inline-block;width:16px;height:16px;background:#555}.sep{margin-right:40px}.junto{margin-right:2px}" + """
<p id="s"><a href="#a" class="ic sep" aria-label="a"></a><a href="#b" class="ic sep" aria-label="b"></a><a href="#c" class="ic sep" aria-label="c"></a></p>
<p id="j"><a href="#d" class="ic junto" aria-label="d"></a><a href="#e" class="ic junto" aria-label="e"></a><a href="#f" class="ic junto" aria-label="f"></a></p>
<p>Un enlace <a href="#g">dentro de una frase</a> es corto pero está en el texto.</p></body></html>"""


def test_tr37_no_tiene_modulo_propio_porque_lo_evalua_axe():
    modulos.cargar()
    assert "TR-37" not in modulos.REGISTRO and "TR-60" in modulos.REGISTRO and "TR-15" in modulos.REGISTRO


@pytest.mark.navegador
def test_tr37_aplica_la_excepcion_de_espaciado(pagina, servidor):
    res = _analizar(pagina, servidor, ICONOS)["TR-37"]
    assert res.resultado == "infraccion" and res.fuente == "axe_core"
    marcados = {h.selector for h in res.hallazgos if h.tipo == "violacion"}
    assert marcados == {'a[href="#d"]', 'a[href="#e"]', 'a[href="#f"]'}  # solo los pegados; los separados cumplen
    assert "24" in res.hallazgos[0].detalle  # incluye la medición


@pytest.mark.navegador
def test_tr60_no_tiene_excepcion_de_espaciado_pero_si_de_enlace_en_frase(pagina, servidor):
    pagina.goto(servidor(ICONOS))
    resultado, hallazgos, sujeto = tamano_objetivo(pagina)
    assert resultado == "infraccion" and sujeto is True
    assert len(hallazgos) == 6  # los seis íconos de 16 px; el enlace dentro de la frase queda exento
    assert hallazgos[0].detalle == "Mide 16×16 px; el mínimo es 44×44 px."


@pytest.mark.navegador
def test_tr60_trata_la_etiqueta_como_parte_del_objetivo_y_exime_controles_nativos(pagina, servidor):
    custom = "appearance:none;width:16px;height:16px;border:1px solid #000"
    pagina.goto(servidor(CABECERA % "" + f'<label style="display:block;padding:20px 40px"><input type="checkbox" style="{custom}"> Acepto</label>'
                          '<input type="checkbox" id="nativo"></body></html>'))
    assert tamano_objetivo(pagina)[0] == "sin_infraccion"  # la etiqueta grande es parte del objetivo; el nativo está exento
    pagina.goto(servidor(CABECERA % "" + '<input type="checkbox" id="nativo"></body></html>', "nativo.html"))
    assert tamano_objetivo(pagina) == ("no_aplicable", [])  # solo controles dibujados por el navegador: no hay objetivos que medir
    pagina.goto(servidor(CABECERA % "" + f'<input type="checkbox" id="sin" style="{custom}"></body></html>', "sin.html"))
    assert tamano_objetivo(pagina)[0] == "infraccion"  # personalizado y sin etiqueta: se mide


# ------------------------------------------------------------------ contraste AA (TR-13) y AAA (TR-58)
@pytest.mark.navegador
def test_un_texto_puede_cumplir_aa_y_fallar_aaa_y_el_hallazgo_trae_la_medicion(pagina, servidor):
    res = _analizar(pagina, servidor, CABECERA % ".a{color:#767676}.b{color:#999}" +
                    '<p class="a">Contraste 4,54:1</p><p class="b">Contraste 2,85:1</p></body></html>')
    assert [h.selector for h in res["TR-13"].hallazgos if h.tipo == "violacion"] == [".b"]  # AA: solo el #999
    aaa = {h.selector: h for h in res["TR-58"].hallazgos if h.tipo == "violacion"}
    assert set(aaa) == {".a", ".b"}  # AAA (7:1): también el #767676 (que a simple vista se lee bien) y el #999 (que ya falla AA)
    assert "#767676" in aaa[".a"].detalle and "7:1" in aaa[".a"].detalle
    assert "AAA" in aaa[".b"].detalle and "#999999" in aaa[".b"].detalle


# ------------------------------------------------------------------ explicaciones para no expertos
@pytest.mark.navegador
def test_todo_criterio_evaluable_tiene_explicacion_en_lenguaje_simple(pagina):
    pagina.set_content("<html lang=es><body></body></html>")
    pagina.evaluate(AXE_JS)
    reglas = pagina.evaluate("()=>axe.getRules().map(r=>({tags:r.tags}))")
    por_wcag = collections.defaultdict(list)
    for m in MATRIZ:
        por_wcag[m["wcag"]].append(m["id"])
    evaluables = {tr for r in reglas if set(r["tags"]) & set(axe.AXE_TAGS) and "deprecated" not in r["tags"]
                  for w in axe.wcag_de_tags(r["tags"]) for tr in por_wcag.get(w, [])}
    evaluables |= {t for ts in axe.MAPEO_EXTRA.values() for t in ts} | {"TR-50"}
    modulos.cargar()
    evaluables |= set(modulos.REGISTRO)
    sin_texto = sorted(evaluables - set(matriz_mod.cargar_explicaciones(config.RUTA_EXPLICACIONES)))
    assert sin_texto == [], f"faltan explicaciones para {sin_texto}"


def test_la_medicion_se_muestra_sin_la_frase_introductoria_de_axe():
    en = "Fix any of the following: Element has insufficient color contrast of 2.84 (foreground color: #999999)"
    es = "Corregir cualquiera de las siguientes incidencias: El elemento tiene un contraste de color insuficiente de 2.84"
    assert axe._detalle("color-contrast", en).startswith("Element has")
    assert axe._detalle("color-contrast", es).startswith("El elemento tiene")
    assert axe._detalle("image-alt", es) is None  # solo las reglas con medición útil
