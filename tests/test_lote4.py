"""Lote 4: puntero y formularios (TR-32, 33, 35, 36, 44, 46, 47, 48, 49, 52 y 57). El bot nunca hace clic, escribe ni envía: todo se lee de la estructura y del código."""
from bot_accesibilidad.analisis.modulos.principio_2_operable.pauta_2_5_modalidades_de_entrada import (
    actuacion_por_movimiento, cancelacion_del_puntero, gestos_del_puntero, movimientos_de_arrastre)
from bot_accesibilidad.analisis.modulos.principio_3_comprensible.pauta_3_2_predecible import controles_visibles
from bot_accesibilidad.analisis.modulos.principio_3_comprensible.pauta_3_3_asistencia_de_entrada import (
    autenticacion_accesible, entrada_redundante, identificacion_de_errores, prevencion_de_errores, sugerencias_ante_errores)
from bot_accesibilidad.analisis.modulos.principio_4_robusto.pauta_4_1_compatible import mensajes_de_estado

H = '<!doctype html><html lang="es"><head><meta charset="utf-8"><title>t</title><style>%s</style></head><body>'


def _cargar(pagina, servidor, cuerpo, estilos=""):
    pagina.goto(servidor(H % estilos + cuerpo + "</body></html>"))


def _sel(hs, tipo=None):
    return sorted(h.selector.split(" > ")[-1] for h in hs if tipo in (None, h.tipo))


# ------------------------------------------------------------------ TR-32
def test_tr32_mapa_sin_botones_se_senala_y_con_botones_no(pagina, servidor):
    _cargar(pagina, servidor, '<div id="m1" class="leaflet-container" style="height:80px">mapa</div>'
                              '<div id="m2" class="leaflet-container" style="height:80px"><button aria-label="Acercar">+</button><button aria-label="Alejar">-</button></div>')
    r, hs, sujeto = gestos_del_puntero(pagina)
    assert r == "sin_infraccion" and sujeto and _sel(hs) == ["div#m1"]


def test_tr32_pagina_sin_gestos_no_se_senala(pagina, servidor):
    _cargar(pagina, servidor, "<p>Hola</p>")
    assert gestos_del_puntero(pagina)[1] == []


# ------------------------------------------------------------------ TR-33
def test_tr33_accion_al_presionar_sin_soltar(pagina, servidor):
    _cargar(pagina, servidor, '<button id="a">A</button><button id="b">B</button><button id="c">C</button><button id="d" onmousedown="location.href=\'/x\'">D</button>'
                              '<script>a.addEventListener("mousedown", function(){ location.href = "/x"; });'
                              'b.addEventListener("mousedown", function(){ location.href = "/x"; }); b.addEventListener("click", function(){});'
                              'c.addEventListener("mousedown", function(){ document.title = "x"; });</script>')
    r, hs, sujeto = cancelacion_del_puntero(pagina)
    assert r == "sin_infraccion" and sujeto and _sel(hs) == ["button#a", "button#d"]


# ------------------------------------------------------------------ TR-35 y TR-36
def test_tr35_escucha_de_movimiento(pagina, servidor):
    _cargar(pagina, servidor, "<p>x</p><script>window.addEventListener('devicemotion', function(){});</script>")
    r, hs, sujeto = actuacion_por_movimiento(pagina)
    assert sujeto and [h.tipo for h in hs] == ["incompleto"] and "devicemotion" in hs[0].detalle


def test_tr35_sin_movimiento_no_aplica(pagina, servidor):
    _cargar(pagina, servidor, "<p>x</p>")
    assert actuacion_por_movimiento(pagina)[0] == "no_aplicable"


def test_tr36_elementos_arrastrables(pagina, servidor):
    _cargar(pagina, servidor, '<ul class="sortable"><li id="a" draggable="true">Uno</li><li>Dos</li></ul><div id="s" role="slider" aria-valuenow="1" style="height:10px">·</div>'
                              '<button aria-label="Subir">↑</button>')
    r, hs, sujeto = movimientos_de_arrastre(pagina)
    assert r == "sin_infraccion" and sujeto and len(hs) == 3
    assert all("1 botón" in h.detalle for h in hs)


# ------------------------------------------------------------------ TR-44, 46, 47, 49
FORM = ('<form id="f"><label for="n">Nombre</label><input id="n" required><label for="c">Correo</label><input id="c" type="email" required>'
        '<label for="t">Teléfono</label><input id="t" type="tel" aria-describedby="ayuda"><span id="ayuda">Ej.: +56 9 1234 5678</span><button>Enviar</button></form>')


def test_tr44_formulario_con_campos_obligatorios(pagina, servidor):
    _cargar(pagina, servidor, FORM + '<form id="b"><input type="search" aria-label="Buscar"></form>')
    r, hs, sujeto = identificacion_de_errores(pagina)
    assert r == "sin_infraccion" and sujeto and _sel(hs) == ["form#f"] and "2 campo(s) obligatorio(s)" in hs[0].detalle and "no se encontró una zona de avisos" in hs[0].detalle


def test_tr44_con_zona_de_avisos(pagina, servidor):
    _cargar(pagina, servidor, FORM.replace("<button>", '<div role="alert" id="e"></div><button>'))
    assert "tiene una zona de avisos" in identificacion_de_errores(pagina)[1][0].detalle


def test_tr44_sin_formularios_no_aplica(pagina, servidor):
    _cargar(pagina, servidor, "<p>Sin formularios</p>")
    assert identificacion_de_errores(pagina)[0] == "no_aplicable"


def test_tr46_campo_con_formato_sin_indicacion(pagina, servidor):
    _cargar(pagina, servidor, FORM)
    r, hs, sujeto = sugerencias_ante_errores(pagina)
    assert sujeto and _sel(hs) == ["input#c"]  # el correo no explica el formato; el teléfono sí (aria-describedby)


def test_tr47_operacion_sensible_con_y_sin_confirmacion(pagina, servidor):
    _cargar(pagina, servidor, '<form id="a"><h2>Pago de la patente</h2><input aria-label="Monto" required><button>Pagar</button></form>'
                              '<form id="b"><h2>Postulación a beca</h2><input aria-label="Nombre"><label><input type="checkbox"> Declaro que los datos son verdaderos</label><button>Postular</button></form>'
                              '<form id="c"><h2>Contacto</h2><input aria-label="Mensaje"><button>Enviar</button></form>')
    r, hs, sujeto = prevencion_de_errores(pagina)
    assert sujeto and _sel(hs) == ["form#a", "form#b"]
    assert "No tiene casilla" in hs[0].detalle and "Tiene una casilla" in hs[1].detalle


def test_tr49_campo_que_pide_repetir(pagina, servidor):
    _cargar(pagina, servidor, '<form><label for="a">Correo</label><input id="a" type="email" autocomplete="email"><label for="b">Repita su correo</label><input id="b" type="email"></form>')
    r, hs, sujeto = entrada_redundante(pagina)
    assert sujeto and _sel(hs) == ["input#b"]


# ------------------------------------------------------------------ TR-48
def test_tr48_bloqueo_de_pegado_es_infraccion_y_captcha_queda_a_revision(pagina, servidor):
    _cargar(pagina, servidor, '<form><input id="u" aria-label="Usuario"><input id="p" type="password" aria-label="Clave" onpaste="return false">'
                              '<input id="q" type="password" aria-label="Clave 2" autocomplete="off"><div class="g-recaptcha" id="rc" style="height:30px">x</div></form>')
    r, hs, sujeto = autenticacion_accesible(pagina)
    assert r == "infraccion" and sujeto
    assert _sel(hs, "violacion") == ["input#p"] and _sel(hs, "incompleto") == ["div#rc", "input#q"]


def test_tr48_sin_autenticacion_no_aplica(pagina, servidor):
    _cargar(pagina, servidor, "<p>x</p>")
    assert autenticacion_accesible(pagina)[0] == "no_aplicable"


# ------------------------------------------------------------------ TR-52 y TR-57
def test_tr52_mensaje_sin_region_viva(pagina, servidor):
    _cargar(pagina, servidor, '<div id="a">Su mensaje se ha enviado correctamente</div><div id="b" role="status">Guardado</div><div id="c" class="toast">Aviso importante</div><p>Texto normal</p>')
    r, hs, sujeto = mensajes_de_estado(pagina)
    assert sujeto and _sel(hs) == ["div#a", "div#c"]


def test_tr57_control_oculto_hasta_pasar_el_puntero(pagina, servidor):
    _cargar(pagina, servidor, '<div class="card"><p>Tarjeta</p><button id="e" class="acc">Eliminar</button></div>'
                              '<nav><ul class="m"><li><a href="#">Menú</a><ul class="sub"><li><a href="#">Sub</a></li></ul></li></ul></nav>',
            ".acc{opacity:0}.card:hover .acc{opacity:1}.sub{display:none}.m li:hover .sub{display:block}")
    r, hs, sujeto = controles_visibles(pagina)
    assert sujeto and _sel(hs) == ["button#e"]
