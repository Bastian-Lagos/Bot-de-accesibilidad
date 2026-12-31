"""Versión 0.1.9: robustez ante páginas hostiles o inusuales, cobertura del análisis y alcance de la evaluación (marcos, componentes web, SPA)."""
from types import SimpleNamespace

import pytest

from bot_accesibilidad import config
from bot_accesibilidad.analisis.consolidacion import analizar_pagina
from bot_accesibilidad.analisis.matriz import cargar_matriz
from bot_accesibilidad.analisis.puntuacion import cerrar_sitio
from bot_accesibilidad.modelos import PaginaEvaluada, ResultadoCriterio, Sitio
from bot_accesibilidad.rastreo import navegador as nav

H = '<!doctype html><html lang="es"><head><meta charset="utf-8"><title>t</title></head><body>%s</body></html>'


def _sitio(resultado, **fallan):
    matriz, _ = cargar_matriz(config.RUTA_MATRIZ)
    S = Sitio("n", "https://x.cl/", "x.cl")
    res = {m["id"]: ResultadoCriterio(resultado, fuente="axe_core") for m in matriz}
    for tr, r in fallan.items():
        res[tr.replace("_", "-")] = ResultadoCriterio(r, fuente="axe_core")
    S.paginas = [PaginaEvaluada("https://x.cl/", res)]
    return S, matriz


# ------------------------------------------------------------------ cobertura del análisis
def test_un_sitio_completamente_evaluado_tiene_cobertura_total():
    S, matriz = _sitio("sin_infraccion")
    cerrar_sitio(S, matriz)
    assert S.cobertura == pytest.approx(100) and S.estado == "evaluado"


def test_un_sitio_con_muchos_criterios_no_evaluables_queda_parcial_aunque_el_puntaje_sea_alto():
    matriz, _ = cargar_matriz(config.RUTA_MATRIZ)
    S, _ = _sitio("sin_infraccion")
    for m in matriz[:40]:
        S.paginas[0].res[m["id"]] = ResultadoCriterio("no_evaluable", fuente="axe_core")
    cerrar_sitio(S, matriz)
    assert S.cobertura < config.COBERTURA_MIN and S.estado == "parcial"
    assert S.puntaje is not None  # el puntaje se informa, pero marcado como referencial


# ------------------------------------------------------------------ cortafuegos de navegación
class _Marco:
    @property
    def parent_frame(self):
        raise RuntimeError("Frame for this navigation request is not available")


class _Ruta:
    def __init__(self):
        self.accion = None

    def abort(self, *a):
        self.accion = "abort"

    def continue_(self, *a, **k):
        self.accion = "continue"


def test_el_filtro_de_red_no_falla_si_el_marco_de_la_solicitud_no_esta_disponible():
    rq = SimpleNamespace(is_navigation_request=lambda: True, resource_type="document", frame=_Marco(), url="https://externo.example/")
    ruta = _Ruta()
    rastreador = nav.Rastreador.__new__(nav.Rastreador)
    rastreador.a = SimpleNamespace()
    S = Sitio("n", "http://127.0.0.1/", "127.0.0.1")
    nav.Rastreador._filtrar(rastreador, ruta, rq, S)
    assert ruta.accion in ("abort", "continue")  # lo importante: no lanza excepción


def test_el_filtro_de_red_bloquea_ante_cualquier_error_inesperado():
    class Rota:
        def is_navigation_request(self):
            raise RuntimeError("falla")
    ruta = _Ruta()
    rastreador = nav.Rastreador.__new__(nav.Rastreador)
    nav.Rastreador._filtrar(rastreador, ruta, Rota(), Sitio("n", "http://127.0.0.1/", "127.0.0.1"))
    assert ruta.accion == "abort"


# ------------------------------------------------------------------ funciones nativas reemplazadas por la página
@pytest.mark.navegador
def test_el_analisis_funciona_aunque_la_pagina_reemplace_funciones_nativas(pagina, servidor):
    hostil = H % ('<main><h1>Hostil</h1><img src="x.png"><button></button></main><script>'
                  'Element.prototype.closest = undefined; window.Set = undefined; JSON.stringify = () => { throw new Error("no"); };'
                  'Array.prototype.some = function () { throw new Error("no"); }; document.querySelectorAll = () => { throw new Error("no"); };'
                  '</script>')
    pagina.goto(servidor(hostil))
    matriz, _ = cargar_matriz(config.RUTA_MATRIZ)
    from bot_accesibilidad.analisis.contexto import Contexto
    ctx = Contexto(pagina)
    res, errores = analizar_pagina(pagina, matriz, config.RUTA_AXE.read_text(encoding="utf-8"), ctx=ctx)
    assert ctx.nativos_restaurados >= 4
    assert errores == []
    assert any(x.resultado == "infraccion" for x in res.values())  # axe y los módulos volvieron a funcionar


# ------------------------------------------------------------------ marcos, componentes web y aplicaciones que dibujan tarde
@pytest.mark.navegador
def test_axe_analiza_el_contenido_de_los_marcos(pagina, servidor):
    servidor(H % '<main><h1>Marco</h1><img src="a.png"></main>', "marco.html")
    pagina.goto(servidor(H % '<main><h1>Principal</h1><iframe src="marco.html" title="m"></iframe></main>'))
    pagina.wait_for_load_state("networkidle")
    from bot_accesibilidad.analisis import axe
    resultados, errores = axe.ejecutar_axe(pagina, config.RUTA_AXE.read_text(encoding="utf-8"))
    imagenes = [n for v in resultados["v"] if v["id"] == "image-alt" for n in v["nodes"]]
    assert errores == [] and imagenes, "debía detectar la imagen sin texto alternativo que está dentro del marco"


@pytest.mark.navegador
def test_la_recoleccion_de_enlaces_incluye_componentes_web_y_marcos(pagina, servidor):
    servidor(H % '<a href="/desde-marco.html">m</a>', "marco.html")
    pagina.goto(servidor(H % ('<a href="/normal.html">n</a><div id="c"></div><iframe src="marco.html"></iframe><script>'
                              'document.getElementById("c").attachShadow({mode:"open"}).innerHTML = \'<a href="/desde-sombra.html">s</a>\';</script>')))
    pagina.wait_for_load_state("networkidle")
    enlaces = pagina.evaluate(nav.JS_ENLACES)
    assert any(e.endswith("/normal.html") for e in enlaces)
    assert any(e.endswith("/desde-sombra.html") for e in enlaces)
    assert any(e.endswith("/desde-marco.html") for e in enlaces)


@pytest.mark.navegador
def test_la_espera_de_estabilidad_deja_que_una_aplicacion_dibuje_su_contenido(pagina, servidor):
    pagina.goto(servidor(H % ('<div id="app">Cargando…</div><script>setTimeout(() => { document.getElementById("app").innerHTML = '
                              '\'<a href="/dibujado.html">listo</a>\'; }, 600);</script>')))
    pagina.evaluate(nav.JS_ESTABLE, [config.ESTABILIDAD_DOM_MS, config.ESTABILIDAD_MAX_MS])
    assert any(e.endswith("/dibujado.html") for e in pagina.evaluate(nav.JS_ENLACES))


@pytest.mark.navegador
def test_la_espera_de_estabilidad_tiene_tope_aunque_la_pagina_cambie_sin_parar(pagina, servidor):
    pagina.goto(servidor(H % '<div id="x"></div><script>setInterval(() => { document.getElementById("x").textContent = Math.random(); }, 20);</script>'))
    import time
    t = time.time()
    pagina.evaluate(nav.JS_ESTABLE, [300, 1500])
    assert time.time() - t < 3
