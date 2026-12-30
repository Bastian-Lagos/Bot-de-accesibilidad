"""Lote 2b: encabezados y etiquetas (TR-29), propósito de los enlaces (TR-55) e idioma de las partes (TR-56)."""
from bot_accesibilidad.analisis.modulos.principio_2_operable.pauta_2_4_navegable import encabezados_y_etiquetas, proposito_de_los_enlaces
from bot_accesibilidad.analisis.modulos.principio_3_comprensible.pauta_3_1_legible import idioma_de_las_partes

H = '<!doctype html><html lang="%s"><head><meta charset="utf-8"><title>t</title></head><body>'


def _cargar(pagina, servidor, cuerpo, lang="es"):
    pagina.goto(servidor(H % lang + cuerpo + "</body></html>"))


def _sel(hs, tipo=None):
    return sorted(h.selector.split(" > ")[-1] for h in hs if tipo in (None, h.tipo))


# ------------------------------------------------------------------ TR-29
def test_tr29_encabezados_y_etiquetas_genericos_o_repetidos(pagina, servidor):
    _cargar(pagina, servidor,
            '<h1>Servicios del municipio</h1><h2 id="a">Título</h2><h2 id="b">Horarios</h2><h2 id="c">Horarios</h2><h3 id="d">Información</h3>'
            '<label for="x">Nombre</label><input id="x"><label for="y">Campo</label><input id="y">'
            '<label for="m">Teléfono</label><input id="m"><label for="n">Teléfono</label><input id="n">'
            '<label><input type="radio" name="r" id="r1"> Sí</label><label><input type="radio" name="r" id="r2"> No</label>')
    r, hs, sujeto = encabezados_y_etiquetas(pagina)
    assert r == "sin_infraccion" and sujeto
    assert _sel(hs) == ["h2#a", "h2#c", "h2#b", "h3#d", "input#m", "input#n", "input#y"] or _sel(hs) == sorted(["h2#a", "h2#b", "h2#c", "h3#d", "input#m", "input#n", "input#y"])


def test_tr29_sin_encabezados_ni_campos_no_aplica(pagina, servidor):
    _cargar(pagina, servidor, "<p>Solo un párrafo.</p>")
    assert encabezados_y_etiquetas(pagina)[0] == "no_aplicable"


# ------------------------------------------------------------------ TR-55
def test_tr55_enlace_generico_sin_contexto_es_infraccion_y_con_contexto_queda_a_revision(pagina, servidor):
    _cargar(pagina, servidor,
            '<div><a id="a" href="/a">Haga clic aquí</a></div>'
            '<p>Para conocer los requisitos completos del trámite de patente comercial <a id="b" href="/b">leer más</a> en nuestro sitio.</p>'
            '<div><a id="c" href="/c" aria-label="Leer más sobre becas">Leer más</a></div>'
            '<div><a id="d" href="/d">Postulación a becas</a></div>'
            '<div><a id="e" href="https://ejemplo.cl/archivo/largo">https://ejemplo.cl/archivo/largo</a></div>')
    r, hs, sujeto = proposito_de_los_enlaces(pagina)
    assert r == "infraccion" and sujeto
    assert _sel(hs, "violacion") == ["a#a"] and _sel(hs, "incompleto") == ["a#b", "a#c", "a#e"]


def test_tr55_mismo_texto_hacia_destinos_distintos(pagina, servidor):
    _cargar(pagina, servidor, '<ul><li><a id="a" href="/uno">Ficha técnica</a></li><li><a id="b" href="/dos">Ficha técnica</a></li><li><a id="c" href="/uno">Ficha técnica</a></li></ul>')
    r, hs, _ = proposito_de_los_enlaces(pagina)
    assert r == "sin_infraccion" and len(hs) == 3 and all(h.tipo == "incompleto" for h in hs)


def test_tr55_sin_enlaces_no_aplica(pagina, servidor):
    _cargar(pagina, servidor, "<p>Sin enlaces</p>")
    assert proposito_de_los_enlaces(pagina)[0] == "no_aplicable"


# ------------------------------------------------------------------ TR-56
def test_tr56_pasaje_en_ingles_sin_marcar(pagina, servidor):
    _cargar(pagina, servidor,
            '<p id="a">Bienvenidos al portal de servicios de la municipalidad, donde puede realizar sus trámites.</p>'
            '<p id="b">Welcome to the portal of services that you can use for all of your requests with the city.</p>'
            '<p id="c" lang="en">Welcome to the portal of services that you can use for all of your requests with the city.</p>'
            '<p id="d">La Dirección de Obras publica el boletín Smart City Open Data Portal cada mes.</p>')
    r, hs, sujeto = idioma_de_las_partes(pagina)
    assert r == "sin_infraccion" and sujeto and _sel(hs) == ["p#b"]


def test_tr56_pagina_en_ingles_con_pasaje_en_espanol(pagina, servidor):
    _cargar(pagina, servidor, '<p id="a">Bienvenidos al portal de servicios de la municipalidad, donde puede realizar sus trámites.</p>', lang="en")
    assert _sel(idioma_de_las_partes(pagina)[1]) == ["p#a"]


def test_tr56_sin_idioma_de_la_pagina_no_se_evalua(pagina, servidor):
    pagina.goto(servidor('<!doctype html><html><head><meta charset="utf-8"><title>t</title></head><body><p>Welcome to the portal of services.</p></body></html>'))
    assert idioma_de_las_partes(pagina)[0] == "no_evaluable"
