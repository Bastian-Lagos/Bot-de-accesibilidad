"""Lote 2: presentación y estructura (TR-1, 7, 8, 9, 10, 11, 14, 16, 17 y 54)."""
import pytest

from bot_accesibilidad.analisis.modulos.principio_1_perceptible.pauta_1_1_contenido_no_textual import alternativa_con_valor_inutil
from bot_accesibilidad.analisis.modulos.principio_1_perceptible.pauta_1_3_adaptable import (
    caracteristicas_sensoriales, estructura_solo_visual, orden_de_lectura, orientacion)
from bot_accesibilidad.analisis.modulos.principio_1_perceptible.pauta_1_4_distinguible import (
    contraste_de_componentes, espaciado_del_texto, imagenes_de_texto, texto_ampliado, uso_del_color)

H = '<!doctype html><html lang="es"><head><meta charset="utf-8"><title>t</title><style>body{margin:8px;font:16px sans-serif}%s</style></head><body>'
PIXEL = "data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw=="


def _cargar(pagina, servidor, cuerpo, estilos=""):
    pagina.goto(servidor(H % estilos + cuerpo + "</body></html>"))


def _tipos(hs):
    return sorted((h.tipo, h.selector.split(" > ")[-1]) for h in hs)


# ------------------------------------------------------------------ TR-1
def test_tr1_nombre_de_archivo_es_infraccion_y_en_noticias_queda_a_revision(pagina, servidor):
    img = lambda alt, extra="": f'<img src="{PIXEL}" width="60" height="60" alt="{alt}" {extra}>'
    _cargar(pagina, servidor,
            img("IMG_0231.jpg", 'id="a"') + '<a href="#x">' + img("imagen", 'id="b"') + "</a>" + img("imagen", 'id="c"') +
            img("Alcalde inaugura el puente", 'id="d"') + '<section class="noticias">' + img("DSC_1234.png", 'id="e"') + "</section>" +
            f'<img src="{PIXEL}" width="5" height="5" alt="foto" id="f">')
    r, hs, *_ = alternativa_con_valor_inutil(pagina)
    assert r == "infraccion"
    assert _tipos(hs) == [("incompleto", "img#c"), ("incompleto", "img#e"), ("violacion", "img#a"), ("violacion", "img#b")]


def test_tr1_sin_imagenes_con_alt_no_aplica(pagina, servidor):
    _cargar(pagina, servidor, "<p>hola</p>")
    assert alternativa_con_valor_inutil(pagina)[0] == "no_aplicable"


# ------------------------------------------------------------------ TR-7
def test_tr7_titulo_falso_y_lista_falsa(pagina, servidor):
    _cargar(pagina, servidor,
            '<div id="t" style="font-size:28px">Servicios al ciudadano</div><p>Texto largo del párrafo que sigue al título falso, con punto final.</p>'
            '<h2>Título real</h2><div id="l"><p>• uno</p><p>• dos</p><p>• tres</p></div><ul><li>• nada</li></ul>')
    r, hs, sujeto = estructura_solo_visual(pagina)
    assert r == "sin_infraccion" and sujeto
    assert sorted(h.descripcion.split(":")[0].split(" ")[0] for h in hs) == ["Lista", "Texto"]
    assert any(h.selector.endswith("div#t") for h in hs) and not any("h2" in h.selector for h in hs)


def test_tr7_el_umbral_de_texto_corto_se_puede_ajustar(pagina, servidor, tmp_path):
    from bot_accesibilidad import config
    from bot_accesibilidad.analisis import listas
    from bot_accesibilidad.analisis.contexto import Contexto
    _cargar(pagina, servidor, '<div id="t" style="font-size:28px">Servicios al ciudadano de la comuna</div><p>Sigue un párrafo de texto normal.</p>')
    assert estructura_solo_visual(pagina)[1]
    propio = tmp_path / "p.toml"
    propio.write_text('[[umbral]]\nid = "largo_max_texto_corto"\nambito = "127.0.0.1"\nvalor = 10\n', encoding="utf-8")
    ctx = Contexto(pagina, listas=listas.cargar(config.RUTA_LISTAS, propio, config.RUTA_UMBRALES))
    assert estructura_solo_visual(pagina, ctx)[1] == []


# ------------------------------------------------------------------ TR-8 y TR-9
def test_tr8_orden_visual_distinto_del_codigo(pagina, servidor):
    _cargar(pagina, servidor, '<div id="a" class="f"><p style="order:2">Segundo en código</p><p style="order:1">Primero en pantalla</p></div>'
                              '<div id="b" class="f"><p>Uno</p><p>Dos</p></div>', ".f{display:flex;flex-direction:column}")
    r, hs, sujeto = orden_de_lectura(pagina)
    assert r == "sin_infraccion" and sujeto and [h.selector.split(" > ")[-1] for h in hs] == ["div#a"]


def test_tr9_instruccion_con_color_o_ubicacion(pagina, servidor):
    _cargar(pagina, servidor, '<p id="a">Haga clic en el botón verde para continuar con su trámite.</p><p>Haga clic en Enviar.</p><p>El botón verde es bonito.</p>')
    r, hs, sujeto = caracteristicas_sensoriales(pagina)
    assert sujeto and [h.selector.split(" > ")[-1] for h in hs] == ["p#a"]


# ------------------------------------------------------------------ TR-10
def test_tr10_aviso_de_girar_el_dispositivo(pagina, servidor):
    _cargar(pagina, servidor, '<div id="g">Por favor gire su dispositivo</div><main>Contenido principal de la página</main>',
            "#g{display:none}@media (orientation:portrait){#g{display:block}main{display:none}}")
    r, hs, *_ = orientacion(pagina)
    assert r == "infraccion" and hs[0].tipo == "violacion" and pagina.viewport_size == {"width": 1280, "height": 720}


def test_tr10_pagina_normal_cumple(pagina, servidor):
    _cargar(pagina, servidor, "<main>Contenido principal de la página</main>")
    assert orientacion(pagina)[0] == "sin_infraccion"


def test_tr10_bloqueo_de_orientacion_queda_a_revision(pagina, servidor):
    _cargar(pagina, servidor, "<main>Contenido principal</main><script>try{screen.orientation.lock('landscape')}catch(e){}</script>")
    r, hs, *_ = orientacion(pagina)
    assert r == "sin_infraccion" and [h.tipo for h in hs] == ["incompleto"]


# ------------------------------------------------------------------ TR-11
def test_tr11_control_sin_texto_solo_con_color(pagina, servidor):
    _cargar(pagina, servidor, '<a id="r" href="#r" style="display:inline-block;width:20px;height:20px;background:#c00"></a>'
                              '<a id="i" href="#i" style="display:inline-block;width:20px;height:20px;background:#0a0" aria-label="Verde"></a>'
                              '<a href="#t">Con texto</a>')
    r, hs, sujeto = uso_del_color(pagina)
    assert sujeto and [h.selector.split(" > ")[-1] for h in hs] == ["a#r"]


# ------------------------------------------------------------------ TR-14 y TR-17
RECORTE = '<div id="c" style="height:40px;overflow:hidden;width:%s">%s</div>'
TEXTO = "Este es un texto bastante largo que al ampliarlo necesita más de una línea para mostrarse completo en la pantalla del usuario. " * 2


def test_tr14_texto_que_se_corta_al_ampliar(pagina, servidor):
    _cargar(pagina, servidor, RECORTE % ("100%", "Texto corto que cabe") + (RECORTE % ("100%", TEXTO)).replace('id="c"', 'id="d"'))
    r, hs, *_ = texto_ampliado(pagina)
    assert r == "infraccion" and [h.selector.split(" > ")[-1] for h in hs] == ["div#d"] and pagina.viewport_size == {"width": 1280, "height": 720}


def test_tr14_pagina_sin_recortes_cumple(pagina, servidor):
    _cargar(pagina, servidor, "<p>Texto normal que crece sin problema.</p>")
    assert texto_ampliado(pagina)[0] == "sin_infraccion"


def test_tr17_espaciado_que_corta_texto_y_se_restituye(pagina, servidor):
    _cargar(pagina, servidor, '<div id="d" style="height:22px;overflow:hidden;line-height:1;width:280px">Una frase corta que cabe aquí</div>')
    r, hs, *_ = espaciado_del_texto(pagina)
    assert r == "infraccion" and hs[0].selector.endswith("div#d")
    assert pagina.evaluate("() => getComputedStyle(document.getElementById('d')).lineHeight") == "16px"  # la hoja temporal se quitó


# ------------------------------------------------------------------ TR-16
def test_tr16_borde_claro_y_fondo_resuelto_por_los_padres(pagina, servidor):
    _cargar(pagina, servidor, '<input id="a" aria-label="a" style="border:1px solid #ddd">'
                              '<div style="background:#222"><div><input id="b" aria-label="b" style="border:1px solid #fff;background:transparent"></div></div>'
                              '<input id="c" aria-label="c" style="border:1px solid #444">')
    r, hs, sujeto = contraste_de_componentes(pagina)
    assert r == "infraccion" and sujeto and _tipos(hs) == [("violacion", "input#a")]


def test_tr16_campo_sin_limite_y_sobre_imagen_quedan_a_revision(pagina, servidor):
    _cargar(pagina, servidor, '<input id="a" aria-label="a" style="border:0;background:transparent">'
                              f'<div style="background:url({PIXEL})"><input id="b" aria-label="b" style="border:1px solid #888"></div>')
    r, hs, _ = contraste_de_componentes(pagina)
    assert r == "sin_infraccion" and _tipos(hs) == [("incompleto", "input#a"), ("incompleto", "input#b")]


# ------------------------------------------------------------------ TR-54
def test_tr54_imagen_de_texto_y_reemplazo_con_fondo(pagina, servidor):
    _cargar(pagina, servidor,
            f'<img id="a" src="{PIXEL}" width="200" height="50" alt="Inscríbete ahora en nuestros cursos gratuitos">'
            f'<img id="l" src="{PIXEL}" width="200" height="50" alt="Logo del Gobierno de Chile Ministerio">'
            f'<img id="c" src="{PIXEL}" width="40" height="40" alt="Foto del equipo">'
            f'<h2 id="h" style="background:url({PIXEL});text-indent:-9999px;width:200px;height:40px">Nuestros servicios</h2>')
    r, hs, sujeto = imagenes_de_texto(pagina)
    assert r == "sin_infraccion" and sujeto and sorted(h.selector.split(" > ")[-1] for h in hs) == ["h2#h", "img#a"]
