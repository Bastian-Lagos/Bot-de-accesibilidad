"""Lote 3: multimedia (TR-2 a TR-6), control del audio (TR-12), tiempo y movimiento (TR-22, TR-23) y destellos (TR-24)."""
import pytest

from bot_accesibilidad import config
from bot_accesibilidad.analisis import modulos
from bot_accesibilidad.analisis.contexto import Contexto
from bot_accesibilidad.analisis.modulos.principio_1_perceptible.pauta_1_2_multimedia_dependiente_del_tiempo import (
    audiodescripcion, audiodescripcion_o_alternativa, solo_audio_o_solo_video, subtitulado_en_vivo, subtitulos)
from bot_accesibilidad.analisis.modulos.principio_1_perceptible.pauta_1_4_distinguible import control_del_audio
from bot_accesibilidad.analisis.modulos.principio_2_operable.pauta_2_2_tiempo_suficiente import pausar_detener_ocultar, tiempo_ajustable
from bot_accesibilidad.analisis.modulos.principio_2_operable.pauta_2_3_convulsiones import tres_destellos

H = '<!doctype html><html lang="es"><head><meta charset="utf-8"><title>t</title><style>body{margin:8px;font-family:sans-serif}%s</style></head><body>'
GIF = "data:image/gif;base64,R0lGODlhAQABAAAAACw="


@pytest.fixture(autouse=True)
def _sin_red_externa(pagina):
    """Las pruebas no deben salir a internet: los reproductores incrustados (YouTube, Twitch...) se responden vacíos."""
    pagina.route(lambda url: not url.startswith(("http://127.0.0.1", "data:")), lambda ruta: ruta.fulfill(status=200, body="", content_type="text/html"))


def _cargar(pagina, servidor, estilos, cuerpo, nombre="index.html"):
    pagina.goto(servidor(H % estilos + cuerpo + "</body></html>", nombre))
    return Contexto(pagina)


def _tipos(res):
    return sorted(h.tipo for h in res[1])


# ------------------------------------------------------------------ TR-2
@pytest.mark.navegador
def test_tr2_un_audio_sin_transcripcion_es_candidato_y_con_transcripcion_no(pagina, servidor):
    ctx = _cargar(pagina, servidor, "", '<audio controls src="a.mp3"></audio><p>Podcast del mes</p>')
    r = solo_audio_o_solo_video(pagina, ctx)
    assert r[0] == "sin_infraccion" and _tipos(r) == ["incompleto"] and "Audio" in r[1][0].descripcion
    ctx = _cargar(pagina, servidor, "", '<figure><audio controls src="a.mp3"></audio><a href="t.html">Transcripción del audio</a></figure>', "con.html")
    assert solo_audio_o_solo_video(pagina, ctx) == ("sin_infraccion", [])


@pytest.mark.navegador
def test_tr2_videos_mudos_sin_controles_son_candidatos_salvo_los_decorativos(pagina, servidor):
    cuerpo = '<video autoplay muted loop src="v.mp4" width="300" height="100"></video><video autoplay muted loop aria-hidden="true" src="v2.mp4" width="300" height="100"></video>'
    r = solo_audio_o_solo_video(pagina, _cargar(pagina, servidor, "", cuerpo))
    assert len(r[1]) == 1 and "Video sin sonido" in r[1][0].descripcion


@pytest.mark.navegador
def test_tr2_sin_medios_no_aplica(pagina, servidor):
    assert solo_audio_o_solo_video(pagina, _cargar(pagina, servidor, "", "<p>Solo texto</p>")) == ("no_aplicable", [])


# ------------------------------------------------------------------ TR-3
@pytest.mark.navegador
def test_tr3_los_reproductores_de_terceros_se_senalan_como_candidatos(pagina, servidor):
    cuerpo = '<iframe src="https://www.youtube.com/embed/abc123?cc_load_policy=1" width="400" height="200"></iframe>'
    r = subtitulos(pagina, _cargar(pagina, servidor, "", cuerpo))
    assert r[0] == "sin_infraccion" and len(r[1]) == 1 and "YouTube" in r[1][0].descripcion and "cc_load_policy" in r[1][0].detalle


@pytest.mark.navegador
def test_tr3_las_pistas_de_subtitulos_se_declaran_sin_descargarlas(pagina, servidor):
    """El bot informa el idioma declarado y NO pide el archivo de subtítulos al servidor."""
    pedidos = []
    pagina.on("request", lambda r: pedidos.append(r.url))
    cuerpo = '<video controls src="v.mp4"><track kind="subtitles" srclang="es" src="espanol.vtt"></video>'
    r = subtitulos(pagina, _cargar(pagina, servidor, "", cuerpo))
    assert r[0] == "sin_infraccion" and len(r[1]) == 1 and "«es»" in r[1][0].descripcion and r[1][0].tipo == "incompleto"
    assert all("espanol.vtt" not in u for u in pedidos)  # ninguna petición al archivo de subtítulos
    sin_idioma = '<video controls src="v.mp4"><track kind="captions" src="x.vtt"></video>'
    assert "no declara su idioma" in subtitulos(pagina, _cargar(pagina, servidor, "", sin_idioma, "sin.html"))[1][0].descripcion


def test_el_modulo_de_multimedia_no_contiene_descargas_de_archivos():
    """Salvaguarda: el módulo no debe volver a leer archivos de la red (fetch, XMLHttpRequest, requests...)."""
    from pathlib import Path
    import bot_accesibilidad.analisis.modulos.principio_1_perceptible.pauta_1_2_multimedia_dependiente_del_tiempo as m
    codigo = Path(m.__file__).read_text(encoding="utf-8")
    for prohibido in ("fetch(", "XMLHttpRequest", "urllib", "requests.", "page.request", "context.request"):
        assert prohibido not in codigo, prohibido


@pytest.mark.navegador
def test_tr3_un_video_mudo_o_una_pagina_sin_video_no_aplican(pagina, servidor):
    assert subtitulos(pagina, _cargar(pagina, servidor, "", '<video autoplay muted loop src="v.mp4" width="200" height="100"></video>'))[0] == "no_aplicable"
    assert subtitulos(pagina, _cargar(pagina, servidor, "", "<p>Hola</p>", "b.html"))[0] == "no_aplicable"


# ------------------------------------------------------------------ TR-4 y TR-6
@pytest.mark.navegador
def test_tr4_y_tr6_distinguen_una_transcripcion_de_una_audiodescripcion(pagina, servidor):
    plano = _cargar(pagina, servidor, "", '<video controls src="v.mp4" width="300" height="150"></video>')
    assert len(audiodescripcion_o_alternativa(pagina, plano)[1]) == 1 and len(audiodescripcion(pagina, plano)[1]) == 1
    transcripcion = _cargar(pagina, servidor, "", '<div><video controls src="v.mp4" width="300" height="150"></video><a href="t">Transcripción completa</a></div>', "t.html")
    assert audiodescripcion_o_alternativa(pagina, transcripcion)[1] == []  # una alternativa textual cumple el nivel A...
    assert len(audiodescripcion(pagina, transcripcion)[1]) == 1  # ...pero no el AA, que pide audiodescripción real
    con_ad = _cargar(pagina, servidor, "", '<video controls src="v.mp4" width="300" height="150"><track kind="descriptions" srclang="es" src="d.vtt"></video>', "ad.html")
    assert audiodescripcion_o_alternativa(pagina, con_ad)[1] == [] and audiodescripcion(pagina, con_ad)[1] == []


@pytest.mark.navegador
def test_tr4_y_tr6_sin_video_no_aplican_y_el_audio_solo_tampoco(pagina, servidor):
    ctx = _cargar(pagina, servidor, "", '<audio controls src="a.mp3"></audio>')
    assert audiodescripcion(pagina, ctx)[0] == "no_aplicable" and audiodescripcion_o_alternativa(pagina, ctx)[0] == "no_aplicable"


# ------------------------------------------------------------------ TR-5
@pytest.mark.navegador
def test_tr5_avisa_de_transmisiones_en_vivo_en_reproductores_y_enlaces(pagina, servidor):
    cuerpo = ('<iframe src="https://www.youtube.com/embed/live_stream?channel=UCx" width="400" height="200"></iframe>'
              '<a href="https://www.twitch.tv/canal">Ver en vivo</a><a href="https://www.youtube.com/watch?v=1">Un video cualquiera</a>')
    r = subtitulado_en_vivo(pagina, _cargar(pagina, servidor, "", cuerpo))
    assert r[0] == "sin_infraccion" and len(r[1]) == 2 and any("Enlace" in h.descripcion for h in r[1]) and all(h.selector != "a[href]" for h in r[1])
    assert subtitulado_en_vivo(pagina, _cargar(pagina, servidor, "", '<iframe src="https://www.youtube.com/embed/abc" width="400" height="200"></iframe>', "g.html")) == ("no_aplicable", [])


# ------------------------------------------------------------------ TR-12
@pytest.mark.navegador
def test_tr12_un_audio_que_suena_solo_necesita_controles_o_un_boton(pagina, servidor):
    r = control_del_audio(pagina, _cargar(pagina, servidor, "", '<audio autoplay src="a.mp3"></audio><p>Bienvenido</p>'))
    assert r[0] == "infraccion" and r[1][0].tipo == "violacion"
    assert control_del_audio(pagina, _cargar(pagina, servidor, "", '<audio autoplay controls src="a.mp3"></audio>', "c.html"))[0] == "sin_infraccion"
    assert control_del_audio(pagina, _cargar(pagina, servidor, "", '<audio autoplay src="a.mp3"></audio><button>Silenciar</button>', "b.html"))[0] == "sin_infraccion"
    assert control_del_audio(pagina, _cargar(pagina, servidor, "", '<video autoplay muted loop src="v.mp4" width="100" height="50"></video>', "m.html"))[0] == "sin_infraccion"


@pytest.mark.navegador
def test_tr12_un_reproductor_de_terceros_con_autoplay_con_sonido_es_candidato(pagina, servidor):
    r = control_del_audio(pagina, _cargar(pagina, servidor, "", '<iframe src="https://www.youtube.com/embed/abc?autoplay=1" width="300" height="150"></iframe>'))
    assert r[0] == "sin_infraccion" and _tipos(r) == ["incompleto"]
    r = control_del_audio(pagina, _cargar(pagina, servidor, "", '<iframe src="https://www.youtube.com/embed/abc?autoplay=1&mute=1" width="300" height="150"></iframe>', "s.html"))
    assert r[1] == []
    assert control_del_audio(pagina, _cargar(pagina, servidor, "", "<p>x</p>", "n.html")) == ("no_aplicable", [])


# ------------------------------------------------------------------ TR-22
@pytest.mark.navegador
def test_tr22_un_temporizador_que_recarga_la_pagina_sin_boton_para_extender_es_infraccion(pagina, servidor):
    script = "<script>setTimeout(function(){ location.reload(); }, 30000);</script>"
    r = tiempo_ajustable(pagina, _cargar(pagina, servidor, "", "<p>Hola</p>" + script))
    assert r[0] == "infraccion" and "30" in r[1][0].detalle
    r = tiempo_ajustable(pagina, _cargar(pagina, servidor, "", "<button>Extender sesión</button>" + script, "e.html"))
    assert r[0] == "sin_infraccion" and r[1][0].tipo == "incompleto"
    sin_codigo = "<script>setTimeout(function(){ document.title = 'x'; }, 30000);</script>"
    assert tiempo_ajustable(pagina, _cargar(pagina, servidor, "", "<p>Hola</p>" + sin_codigo, "s.html"))[0] == "no_aplicable"


@pytest.mark.navegador
def test_tr22_un_temporizador_corto_que_redirige_queda_para_revision(pagina, servidor):
    corto = "<script>setTimeout(function(){ location.href = '/otra.html'; }, 8000);</script>"
    r = tiempo_ajustable(pagina, _cargar(pagina, servidor, "", "<p>Hola</p>" + corto))
    assert r[0] == "sin_infraccion" and [h.tipo for h in r[1]] == ["incompleto"] and "8" in r[1][0].detalle
    inocuo = "<script>setInterval(function(){ document.title = 'x'; }, 5000);</script>"
    assert tiempo_ajustable(pagina, _cargar(pagina, servidor, "", "<p>Hola</p>" + inocuo, "i.html")) == ("no_aplicable", [])


@pytest.mark.navegador
def test_tr22_los_textos_y_contadores_son_candidatos_y_sin_senales_no_aplica(pagina, servidor):
    r = tiempo_ajustable(pagina, _cargar(pagina, servidor, "", "<p>Su sesión expirará en 5 minutos.</p>"))
    assert r[0] == "sin_infraccion" and _tipos(r) == ["incompleto"]
    r = tiempo_ajustable(pagina, _cargar(pagina, servidor, "", '<div class="countdown">04:59</div>', "c.html"))
    assert _tipos(r) == ["incompleto"]
    assert tiempo_ajustable(pagina, _cargar(pagina, servidor, "", "<p>Noticias de hoy</p>", "n.html")) == ("no_aplicable", [])


# ------------------------------------------------------------------ TR-23
ANIM = "@keyframes giro{from{margin-left:0}to{margin-left:40px}} .mueve{width:200px;height:50px;background:#ccc;animation:giro 2s linear infinite alternate}"


@pytest.mark.navegador
def test_tr23_una_animacion_infinita_sin_boton_de_pausa_es_infraccion(pagina, servidor):
    r = pausar_detener_ocultar(pagina, _cargar(pagina, servidor, ANIM, '<div class="mueve">Oferta</div>'))
    assert r[0] == "infraccion" and "no se encontró ningún botón" in r[1][0].detalle.lower()
    r = pausar_detener_ocultar(pagina, _cargar(pagina, servidor, ANIM, '<div class="mueve">Oferta</div><button>Pausar animación</button>', "p.html"))
    assert r[0] == "sin_infraccion" and r[1][0].tipo == "incompleto" and "Pausar" in r[1][0].detalle
    r = pausar_detener_ocultar(pagina, _cargar(pagina, servidor, ANIM, '<div class="mueve">Oferta</div><button>Stop</button>', "i.html"))
    assert r[0] == "sin_infraccion"  # también en inglés


@pytest.mark.navegador
def test_tr23_los_indicadores_de_carga_y_los_iconos_diminutos_se_ignoran(pagina, servidor):
    estilos = "@keyframes g{to{transform:rotate(360deg)}} .loader{width:40px;height:40px;animation:g 1s linear infinite} .mini{width:8px;height:8px;animation:g 1s linear infinite}"
    r = pausar_detener_ocultar(pagina, _cargar(pagina, servidor, estilos, '<div class="loader"></div><span class="mini"></span>'))
    assert r == ("no_aplicable", [])


@pytest.mark.navegador
def test_tr23_un_carrusel_que_cambia_solo_se_confirma_esperando(pagina, servidor, monkeypatch):
    monkeypatch.setattr(config, "ESPERA_MOVIMIENTO_MS", 1500)
    estilos = ".carousel{width:300px;height:100px;border:1px solid #999}.carousel div{display:none}.carousel div.on{display:block}"
    cuerpo = ('<div class="carousel" id="c"><div class="on">Uno</div><div>Dos</div></div>'
              "<script>setInterval(function(){var d=document.querySelectorAll('#c div');d[0].classList.toggle('on');d[1].classList.toggle('on');},500);</script>")
    r = pausar_detener_ocultar(pagina, _cargar(pagina, servidor, estilos, cuerpo))
    assert r[0] == "infraccion" and "cambió solo" in r[1][0].detalle
    quieto = '<div class="carousel"><div class="on">Uno</div><div>Dos</div></div>'
    r = pausar_detener_ocultar(pagina, _cargar(pagina, servidor, estilos, quieto, "q.html"))
    assert r[0] == "sin_infraccion" and r[1][0].tipo == "incompleto" and "Posible carrusel" in r[1][0].descripcion


# ------------------------------------------------------------------ TR-24
@pytest.mark.navegador
def test_tr24_un_destello_rapido_y_grande_es_infraccion_y_uno_pequeno_candidato(pagina, servidor):
    estilos = "@keyframes d{from{opacity:0}to{opacity:1}} .f{animation:d .2s linear infinite alternate;background:#000}"
    grande = '<div class="f" style="width:500px;height:300px"></div>'
    pequeno = '<div class="f" style="width:50px;height:50px"></div>'
    r = tres_destellos(pagina, _cargar(pagina, servidor, estilos, grande))
    assert r[0] == "infraccion" and r[1][0].tipo == "violacion" and "opacity" in r[1][0].detalle
    r = tres_destellos(pagina, _cargar(pagina, servidor, estilos, pequeno, "p.html"))
    assert r[0] == "sin_infraccion" and r[1][0].tipo == "incompleto"


@pytest.mark.navegador
def test_tr24_una_animacion_lenta_no_cuenta_y_los_medios_animados_son_candidatos(pagina, servidor):
    lenta = "@keyframes d{from{opacity:0}to{opacity:1}} .f{animation:d 2s linear infinite alternate;width:500px;height:300px;background:#000}"
    assert tres_destellos(pagina, _cargar(pagina, servidor, lenta, '<div class="f"></div>'))[0] == "no_aplicable"
    r = tres_destellos(pagina, _cargar(pagina, servidor, "", f'<img src="{GIF}#animado.gif" alt="" width="200" height="100">', "g.html"))
    assert r[0] == "sin_infraccion" and r[1][0].tipo == "incompleto" and "podría contener destellos" in r[1][0].descripcion


# ------------------------------------------------------------------ integración
def test_los_nueve_criterios_del_lote_estan_registrados():
    modulos.cargar()
    assert {"TR-2", "TR-3", "TR-4", "TR-5", "TR-6", "TR-12", "TR-22", "TR-23", "TR-24"} <= set(modulos.REGISTRO)
