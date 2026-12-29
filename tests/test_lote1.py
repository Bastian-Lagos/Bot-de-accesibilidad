"""Lote 1: recorrido de teclado, foco, cambios de contexto, contenido al pasar el puntero y cronómetro por página."""
import time

import pytest

from bot_accesibilidad import config
from bot_accesibilidad.analisis import matriz as matriz_mod, modulos
from bot_accesibilidad.analisis.consolidacion import analizar_pagina
from bot_accesibilidad.analisis.contexto import Contexto
from bot_accesibilidad.analisis.modulos.principio_1_perceptible.pauta_1_4_distinguible import contenido_al_pasar_el_puntero
from bot_accesibilidad.analisis.modulos.principio_2_operable.pauta_2_1_accesible_por_teclado import (
    atajos_de_una_tecla, sin_trampa_de_teclado, teclado, teclado_sin_excepcion)
from bot_accesibilidad.analisis.modulos.principio_2_operable.pauta_2_4_navegable import (
    apariencia_del_foco, foco_visible, orden_del_foco)
from bot_accesibilidad.analisis.modulos.principio_3_comprensible.pauta_3_2_predecible import al_recibir_el_foco, al_recibir_entradas
from bot_accesibilidad.analisis.vigilante import Vigilante

H = '<!doctype html><html lang="es"><head><meta charset="utf-8"><title>t</title><style>body{margin:8px;font-family:sans-serif}%s</style></head><body>'


def _cargar(pagina, servidor, estilos, cuerpo, nombre="index.html"):
    pagina.goto(servidor(H % estilos + cuerpo + "</body></html>", nombre))
    return Contexto(pagina)


def _violaciones(hs):
    return sorted(h.selector for h in hs if h.tipo == "violacion")


def _incompletos(hs):
    return sorted(h.selector for h in hs if h.tipo == "incompleto")


# ------------------------------------------------------------------ cronómetro por página
class _Reloj:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class _Escucha:
    activa, pulsada = True, False

    def iniciar(self):
        return self.activa

    def detener(self):
        pass


def _vigilante(reloj, escucha=None, **kw):
    avisos = []
    v = Vigilante(t_aviso=60, t_max=300, reloj=reloj, fabrica_escucha=lambda: escucha or _Escucha(), avisar=avisos.append, **kw)
    v.iniciar("https://x.cl/")
    return v, avisos


def test_el_cronometro_avisa_una_vez_a_los_60_segundos_y_el_usuario_puede_saltar():
    reloj, escucha = _Reloj(), _Escucha()
    v, avisos = _vigilante(reloj, escucha)
    assert v.revisar() is False and avisos == []
    reloj.t = 61
    assert v.revisar() is False and len(avisos) == 1 and "¿Deseas saltar esta página" in avisos[0]
    assert v.revisar() is False and len(avisos) == 1  # no repite el aviso
    escucha.pulsada = True
    assert v.revisar() is True and v.razon == "a pedido del usuario"


def test_sin_terminal_interactivo_solo_avisa_y_omite_solo_al_pasar_el_maximo():
    reloj, escucha = _Reloj(), _Escucha()
    escucha.activa = False
    v, avisos = _vigilante(reloj, escucha)
    reloj.t = 100
    assert v.revisar() is False and "300 s" in avisos[0]
    reloj.t = 301
    assert v.revisar() is True and "superó 300 s" in v.razon


def test_los_modulos_pendientes_se_omiten_cuando_hay_que_saltar():
    class Pagina:
        url = "https://x.cl/"

    class Saltar:
        def debe_saltar(self):
            return True

    resultados, errores = modulos.ejecutar(Pagina(), "escritorio", Saltar())
    assert resultados == {} and errores and all("omitido" in e for e in errores)


@pytest.mark.navegador
def test_un_analisis_interrumpido_deja_los_criterios_pendientes_como_no_evaluables(pagina, servidor):
    pagina.goto(servidor(H % "" + '<a href="#a">uno</a></body></html>'))
    reloj = _Reloj()
    v, _ = _vigilante(reloj)
    reloj.t = 1000  # ya pasó el tiempo máximo de la página
    matriz, _ = matriz_mod.cargar_matriz(config.RUTA_MATRIZ)
    res, errores = analizar_pagina(pagina, matriz, config.RUTA_AXE.read_text(encoding="utf-8"), ctx=Contexto(pagina, v))
    assert res["TR-20"].resultado == "no_evaluable" and res["TR-60"].resultado == "no_evaluable"  # módulos omitidos
    assert res["TR-1"].resultado != "no_evaluable"  # axe-core ya había corrido
    assert any("omitido" in e for e in errores)


@pytest.mark.navegador
def test_sin_interaccion_los_criterios_que_la_requieren_quedan_no_evaluables(pagina, servidor):
    ctx = _cargar(pagina, servidor, "", '<a href="#a">uno</a><a href="#b">dos</a>')
    ctx.interaccion = False
    for modulo in (sin_trampa_de_teclado, foco_visible, apariencia_del_foco, orden_del_foco, al_recibir_el_foco, contenido_al_pasar_el_puntero):
        assert modulo(pagina, ctx)[0] == "no_evaluable", modulo.__name__


# ------------------------------------------------------------------ recorrido de teclado
@pytest.mark.navegador
def test_el_recorrido_visita_cada_elemento_respetando_el_ritmo(pagina, servidor, monkeypatch):
    monkeypatch.setattr(config, "TECLADO_PULSACIONES_POR_SEGUNDO", 20)
    ctx = _cargar(pagina, servidor, "", '<a href="#1">uno</a><button>dos</button><input aria-label="tres"><a href="#4">cuatro</a>')
    t0 = time.monotonic()
    rec = ctx.teclado()
    duracion = time.monotonic() - t0
    assert [p.tag for p in rec.paradas] == ["A", "BUTTON", "INPUT", "A"] and rec.terminado in ("salio", "ciclo")
    assert duracion >= 0.2  # 5 pulsaciones a 20 por segundo: el ritmo se limita
    assert ctx.teclado() is rec  # se calcula una sola vez por página


@pytest.mark.navegador
def test_pagina_sin_elementos_enfocables(pagina, servidor):
    ctx = _cargar(pagina, servidor, "", "<p>Solo texto</p>")
    assert sin_trampa_de_teclado(pagina, ctx) == ("no_aplicable", [])


@pytest.mark.navegador
def test_tr20_detecta_un_foco_atrapado_y_no_marca_paginas_normales(pagina, servidor):
    ctx = _cargar(pagina, servidor, "", '<a href="#a">antes</a><input id="trampa" aria-label="t" onkeydown="if(event.key===\'Tab\')event.preventDefault()">'
                                       '<a href="#b">despues</a>')
    resultado, hs, _ = sin_trampa_de_teclado(pagina, ctx)
    assert resultado == "infraccion" and _violaciones(hs) == ["input#trampa"]
    ctx = _cargar(pagina, servidor, "", '<a href="#a">uno</a><a href="#b">dos</a>', "normal.html")
    assert sin_trampa_de_teclado(pagina, ctx) == ("sin_infraccion", [], False)


@pytest.mark.navegador
def test_tr20_si_escape_permite_salir_no_es_una_trampa_sino_una_revision(pagina, servidor):
    ctx = _cargar(pagina, servidor, "", '<input id="x" aria-label="t" onkeydown="if(event.key===\'Tab\')event.preventDefault();if(event.key===\'Escape\')this.blur()">'
                                       '<a href="#b">despues</a>')
    resultado, hs, sujeto = sin_trampa_de_teclado(pagina, ctx)
    assert resultado == "sin_infraccion" and sujeto and _incompletos(hs) == ["input#x"]


# ------------------------------------------------------------------ TR-39: protección y cambios de contexto
@pytest.mark.navegador
def test_tr39_una_pagina_que_navega_abre_ventanas_o_envia_datos_al_enfocar_queda_registrada_y_bloqueada(pagina, servidor):
    cuerpo = ('<a id="nav" href="#a" onfocus="location.href=\'/otra.html\'">uno</a>'
              '<a id="vent" href="#b" onfocus="window.open(\'/otra.html\')">dos</a>'
              '<a id="envio" href="#c" onfocus="fetch(\'/x\',{method:\'POST\',body:\'dato\'}).catch(()=>{})">tres</a>'
              '<a id="ok" href="#d">cuatro</a>')
    ctx = _cargar(pagina, servidor, "", cuerpo)
    url = pagina.url
    resultado, hs = al_recibir_el_foco(pagina, ctx)
    assert resultado == "infraccion" and _violaciones(hs) == ["a#envio", "a#nav", "a#vent"]
    assert pagina.url == url  # el bot no salió de la página
    for _ in range(40):  # el cierre de la ventana emergente es asíncrono: se espera hasta 4 s
        if len(pagina.context.pages) == 1:
            break
        pagina.wait_for_timeout(100)
    assert len(pagina.context.pages) == 1  # la ventana emergente se cerró
    assert [p.tag for p in ctx.teclado().paradas] == ["A"] * 4  # y el recorrido continuó


@pytest.mark.navegador
def test_tr39_pagina_normal_cumple(pagina, servidor):
    ctx = _cargar(pagina, servidor, "", '<a href="#a">uno</a>')
    assert al_recibir_el_foco(pagina, ctx) == ("sin_infraccion", [])


# ------------------------------------------------------------------ TR-30 y TR-31: foco visible y su apariencia
ESTILOS_FOCO = "#sin:focus{outline:none} #fondo:focus{outline:none;background:#ff0} #fino:focus{outline:1px solid #ccc} #bueno:focus{outline:3px solid #000}"
LINKS_FOCO = ('<a href="#1" id="ua">navegador</a> <a href="#2" id="sin">sin indicador</a> <a href="#3" id="fondo">solo fondo</a> '
              '<a href="#4" id="fino">fino</a> <a href="#5" id="bueno">bueno</a>')


@pytest.mark.navegador
def test_tr30_marca_solo_el_elemento_sin_ningun_indicador_de_foco(pagina, servidor):
    ctx = _cargar(pagina, servidor, ESTILOS_FOCO, LINKS_FOCO)
    resultado, hs = foco_visible(pagina, ctx)
    assert resultado == "infraccion" and _violaciones(hs) == ["a#sin"]  # el del navegador, el de fondo y los de contorno cuentan


@pytest.mark.navegador
def test_tr31_mide_grosor_y_contraste_del_indicador_definido_por_la_pagina(pagina, servidor):
    ctx = _cargar(pagina, servidor, ESTILOS_FOCO, LINKS_FOCO)
    resultado, hs, sujeto = apariencia_del_foco(pagina, ctx)
    assert resultado == "infraccion" and _violaciones(hs) == ["a#fino"]  # 1 px y contraste bajo
    falla = next(h for h in hs if h.tipo == "violacion")
    assert "1 px" in falla.detalle and "mínimo 2 px y 3:1" in falla.detalle
    assert _incompletos(hs) == ["a#fondo"] and sujeto  # solo cambia el fondo: queda para revisión (de "sin" se ocupa TR-30)


# ------------------------------------------------------------------ TR-27: orden del foco
@pytest.mark.navegador
def test_tr27_senala_tabindex_positivo_y_retrocesos_grandes(pagina, servidor):
    cuerpo = ('<a id="a" href="#1" style="position:absolute;top:0">uno</a>'
              '<a id="b" href="#2" style="position:absolute;top:2000px">dos</a>'
              '<a id="c" href="#3" style="position:absolute;top:100px">tres</a>'
              '<a id="d" href="#4" tabindex="5" style="position:absolute;top:150px">cuatro</a><div style="height:2200px"></div>')
    ctx = _cargar(pagina, servidor, "", cuerpo)
    resultado, hs, sujeto = orden_del_foco(pagina, ctx)
    assert resultado == "sin_infraccion" and sujeto  # el orden lógico es un juicio humano
    assert "a#d" in _incompletos(hs) and any("retrocede" in h.descripcion and h.selector == "a#c" for h in hs)


# ------------------------------------------------------------------ TR-19 / TR-59 / TR-21 / TR-40
@pytest.mark.navegador
def test_tr19_distingue_onclick_explicito_de_los_casos_que_solo_hay_que_revisar(pagina, servidor):
    cuerpo = ('<div id="onclick" onclick="x()">Con onclick</div><div id="mano" style="cursor:pointer">Parece clicable</div>'
              '<div id="js">Con escucha</div><a href="#" id="enlace">Enlace</a><button>Botón</button>'
              '<script>document.getElementById("js").addEventListener("click",function(){})</script>')
    ctx = _cargar(pagina, servidor, "", cuerpo)
    resultado, hs, sujeto = teclado(pagina, ctx)
    assert resultado == "infraccion" and sujeto
    assert _violaciones(hs) == ["div#onclick"] and _incompletos(hs) == ["div#js", "div#mano"]
    r59, hs59, _ = teclado_sin_excepcion(pagina, ctx)
    assert r59 == "infraccion" and {h.regla for h in hs59} == {"modulo_TR-59"} and {h.regla for h in hs} == {"modulo_TR-19"}


@pytest.mark.navegador
def test_tr19_una_pagina_sin_candidatos_cumple_en_lo_evaluado(pagina, servidor):
    ctx = _cargar(pagina, servidor, "", '<a href="#">Enlace</a><button>Botón</button>')
    assert teclado(pagina, ctx) == ("sin_infraccion", [], True)  # siempre queda marcado para revisión manual


@pytest.mark.navegador
def test_tr21_detecta_atajos_globales_y_accesskey_sin_pulsar_teclas(pagina, servidor):
    ctx = _cargar(pagina, servidor, "", '<a href="#" accesskey="s" id="atajo">Saltar</a><script>document.addEventListener("keydown",()=>{})</script>')
    resultado, hs, sujeto = atajos_de_una_tecla(pagina, ctx)
    assert resultado == "sin_infraccion" and sujeto and len(hs) == 2
    assert any("keydown: 1" in (h.detalle or "") for h in hs) and any(h.selector == "a#atajo" for h in hs)


@pytest.mark.navegador
def test_tr40_detecta_listas_que_navegan_al_cambiar_de_valor(pagina, servidor):
    ctx = _cargar(pagina, servidor, "", '<select id="nav" onchange="location=this.value"><option value="/a">a</option></select>'
                                        '<form><select id="ok"><option>a</option></select><button>Enviar</button></form>')
    resultado, hs, sujeto = al_recibir_entradas(pagina, ctx)
    assert resultado == "sin_infraccion" and sujeto and _incompletos(hs) == ["select#nav"]
    assert al_recibir_entradas(pagina, _cargar(pagina, servidor, "", "<p>nada</p>", "n.html")) == ("no_aplicable", [])


# ------------------------------------------------------------------ TR-18: contenido al pasar el puntero
@pytest.mark.navegador
def test_tr18_detecta_contenido_que_no_se_puede_cerrar_ni_recorrer(pagina, servidor):
    estilos = ".tip{display:none;position:absolute;background:#ffd;padding:12px;border:1px solid #000;margin-top:4px;width:160px}#b:hover+.tip{display:block}"
    ctx = _cargar(pagina, servidor, estilos, '<button id="b">Ayuda</button><div class="tip">Texto de ayuda que aparece al pasar el puntero</div>')
    resultado, hs, sujeto = contenido_al_pasar_el_puntero(pagina, ctx)
    assert resultado == "infraccion" and sujeto and _violaciones(hs) == ["button#b", "button#b"]
    assert sorted(h.descripcion for h in hs) == ["El contenido que aparece al pasar el puntero no se puede cerrar con Escape",
                                                 "El contenido que aparece desaparece al mover el puntero sobre él"]


@pytest.mark.navegador
def test_tr18_una_pagina_sin_contenido_oculto_no_aplica(pagina, servidor):
    assert contenido_al_pasar_el_puntero(pagina, _cargar(pagina, servidor, "", '<a href="#">uno</a><p>texto</p>'))[0] == "no_aplicable"
