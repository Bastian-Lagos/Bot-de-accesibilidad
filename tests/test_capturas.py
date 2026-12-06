import pytest

from bot_accesibilidad.capturas.capturador import Capturador, plan_clip, tiene_resaltado
from bot_accesibilidad.modelos import Hallazgo, ResultadoCriterio

VP = {"width": 1280, "height": 720}
CASOS = """<!doctype html><html lang="es"><head><title>t</title><style>
html{scroll-behavior:smooth} body{margin:0;height:5000px} header{position:fixed;top:0;left:0;right:0;height:90px;background:#234}
.rec{overflow:hidden;width:300px;height:60px} .n{outline:none!important}</style></head><body><header>Cabecera fija</header>
<div style="margin-top:1500px"><div class="rec"><img id="borde" src="%(gif)s" width="300" height="60"></div></div>
<div style="margin-top:400px"><button id="sinoutline" class="n" style="width:16px;height:16px"></button></div>
<div style="margin-top:400px"><img id="grande" src="%(gif)s" width="1100" height="500"></div>
<div style="margin-top:300px"><img id="pie" src="%(gif)s" width="40" height="40"></div></body></html>"""


def test_plan_clip_desplaza_el_recorte_si_el_elemento_esta_cerca_del_borde():
    clip, error = plan_clip({"x": 100, "y": 690, "w": 40, "h": 20}, VP)
    assert error is None and clip["y"] + clip["height"] <= VP["height"] and clip["y"] <= 690


def test_plan_clip_rechaza_elementos_demasiado_grandes():
    assert plan_clip({"x": 0, "y": 100, "w": 1100, "h": 100}, VP) == (None, "elemento demasiado grande")
    assert plan_clip({"x": 0, "y": 100, "w": 100, "h": 500}, VP) == (None, "elemento demasiado grande")


def test_plan_clip_reduce_el_margen_en_elementos_medianos():
    clip, error = plan_clip({"x": 50, "y": 50, "w": 650, "h": 100}, VP)
    assert error is None and clip["width"] <= 700 and clip["height"] <= 400


def _res(selector):
    return {"TR-1": ResultadoCriterio("infraccion", hallazgos=[Hallazgo("violacion", "image-alt", "d", selector=selector)])}


@pytest.mark.navegador
@pytest.mark.parametrize("selector", ["#borde", "#sinoutline", "#pie"])
def test_captura_con_resaltado_visible_incluso_con_scroll_suave_cabecera_overflow_y_outline_anulado(pagina, servidor, tmp_path, selector):
    from tests.conftest import GIF
    pagina.goto(servidor(CASOS % {"gif": GIF}))
    cap, res = Capturador(tmp_path, "salida/capturas", "t"), _res(selector)
    cap.capturar(pagina, res)
    ruta = res["TR-1"].hallazgos[0].captura
    assert ruta and cap.exitos == 1 and tiene_resaltado(tmp_path / ruta)


@pytest.mark.navegador
def test_un_elemento_muy_grande_no_se_captura(pagina, servidor, tmp_path):
    from tests.conftest import GIF
    pagina.goto(servidor(CASOS % {"gif": GIF}))
    cap, res = Capturador(tmp_path, "salida/capturas", "t"), _res("#grande")
    cap.capturar(pagina, res)
    assert res["TR-1"].hallazgos[0].captura is None and cap.motivos["elemento demasiado grande"] == 1
    assert not (tmp_path / "salida").exists()  # no se creó ninguna imagen


@pytest.mark.navegador
def test_nunca_se_captura_un_campo_de_formulario(pagina, servidor, tmp_path):
    pagina.goto(servidor('<html lang="es"><head><title>t</title></head><body><input id="c" value="dato privado"></body></html>'))
    cap, res = Capturador(tmp_path, "s", "t"), _res("#c")
    cap.capturar(pagina, res)
    assert res["TR-1"].hallazgos[0].captura is None and cap.motivos["campo de formulario"] == 1
