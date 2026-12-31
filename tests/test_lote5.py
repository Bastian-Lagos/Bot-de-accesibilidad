"""Lote 5: criterios que comparan páginas (TR-28, 41, 42 y 43). Cada página aporta una huella; al terminar el recorrido del sitio se comparan."""
import pytest

from bot_accesibilidad import config
from bot_accesibilidad.analisis import listas, modulos
from bot_accesibilidad.analisis.modulos import huella
from bot_accesibilidad.analisis.modulos.huella import mas_frecuente, orden_distinto
from bot_accesibilidad.modelos import PaginaEvaluada, ResultadoCriterio

H = '<!doctype html><html lang="es"><head><meta charset="utf-8"><title>t</title></head><body>%s</body></html>'
VISTA = listas.de_sitio("http://127.0.0.1/")


_n = [0]


def _huella(pagina, servidor, cuerpo):
    _n[0] += 1
    pagina.goto(servidor(H % cuerpo, f"p{_n[0]}.html"))
    return huella.extraer(pagina)


def _p(n, bloques=None, vias=None, ayuda=None, funciones=None, excepcional=""):
    h = {"excepcional": excepcional, "vias": vias or {}, "bloques": bloques or [], "ayuda": ayuda or [], "funciones": funciones or {}}
    return PaginaEvaluada(f"https://x.cl/{n}", {}, h)


def _menu(*enlaces, region="cabecera", nombre=""):
    return {"region": region, "nombre": nombre, "enlaces": list(enlaces), "sel": "nav"}


def _ejecutar(paginas):
    cambios, errores = modulos.ejecutar_sitio(paginas, VISTA)
    assert errores == []
    return cambios


# ------------------------------------------------------------------ huella de una página
@pytest.mark.navegador
def test_la_huella_reconoce_menu_busqueda_ayuda_y_funciones(pagina, servidor):
    h = _huella(pagina, servidor, """
      <header><nav aria-label="Principal"><a href="/a">Trámites</a><a href="/b">Noticias</a><a href="/c">Contacto</a></nav>
      <form role="search"><input type="search" placeholder="Buscar en el sitio"><button>Buscar</button></form>
      <a href="/">Inicio</a><a href="/mapa-del-sitio">Mapa del sitio</a></header>
      <main><h1>Hola</h1></main><footer><a href="/ayuda">Preguntas frecuentes</a></footer>""")
    assert h["vias"]["navegacion"] and h["vias"]["busqueda"] and h["vias"]["mapa"] and not h["vias"]["migas"]
    assert h["bloques"][0]["enlaces"] == ["tramites", "noticias", "contacto"] and h["bloques"][0]["region"] == "cabecera"
    assert h["bloques"][0]["nombre"] == "principal"
    assert {a["texto"] for a in h["ayuda"]} >= {"preguntas frecuentes", "contacto"}
    assert {a["texto"]: a["region"] for a in h["ayuda"]}["preguntas frecuentes"] == "pie"
    assert h["funciones"]["inicio"]["nombre"] == "inicio" and h["funciones"]["buscar"]["nombre"] == "buscar"


@pytest.mark.navegador
def test_la_huella_detecta_migas_y_no_inventa_vias(pagina, servidor):
    h = _huella(pagina, servidor, '<nav aria-label="Migas de pan"><a href="/">Inicio</a><a href="/a">A</a><a href="/b">B</a></nav><p>Texto</p>')
    assert h["vias"]["migas"] and not h["vias"]["busqueda"] and not h["vias"]["mapa"] and not h["vias"]["indice"]
    vacia = _huella(pagina, servidor, "<p>Solo texto</p>")
    assert vacia["bloques"] == [] and vacia["ayuda"] == [] and vacia["funciones"] == {} and not any(vacia["vias"].values())


@pytest.mark.navegador
def test_la_huella_no_interactua_con_la_pagina(pagina, servidor):
    h = _huella(pagina, servidor, '<form action="/enviar"><input type="search"><button id="b" onclick="document.title=\'clic\'">Buscar</button></form>')
    assert h["vias"]["busqueda"] and pagina.title() == "t"


# ------------------------------------------------------------------ menús sin marcado y páginas excepcionales
MENU_DIV = '<div class="menu"><a href="/a">Trámites</a> <a href="/b">Noticias</a> <a href="/c">Transparencia</a> <a href="/d">Contacto</a> <a href="/e">Ayuda</a></div>'


@pytest.mark.navegador
def test_la_huella_reconoce_un_menu_aunque_no_este_marcado(pagina, servidor):
    h = _huella(pagina, servidor, f"<header>{MENU_DIV}</header><main><h1>Hola</h1><p>{'texto ' * 80}</p></main>")
    assert h["vias"]["navegacion"] and h["bloques"][0]["marcado"] is False and h["bloques"][0]["region"] == "cabecera"
    assert h["bloques"][0]["enlaces"][:2] == ["tramites", "noticias"]


@pytest.mark.navegador
def test_un_parrafo_con_algunos_enlaces_no_es_un_menu(pagina, servidor):
    h = _huella(pagina, servidor, f"<main><p>{'Este texto largo explica un tramite. ' * 10} Vea <a href='/a'>uno</a>, <a href='/b'>dos</a> y <a href='/c'>tres</a>.</p></main>")
    assert h["bloques"] == [] and not h["vias"]["navegacion"]


@pytest.mark.navegador
@pytest.mark.parametrize("cuerpo,hay", [
    ('<input type="password"><a href="/x">x</a>', True),
    ('<form><input name="a"><input name="b"><input name="c"><input name="d"></form>', True),
    ('<form><input type="search"><button>Ir</button></form>', False),
    ("<h1>Configuración de su cuenta</h1>", True),
    ("<h1>Noticias</h1>", False)])
def test_la_huella_marca_las_paginas_excepcionales(pagina, servidor, cuerpo, hay):
    assert bool(_huella(pagina, servidor, cuerpo)["excepcional"]) is hay


@pytest.mark.navegador
def test_tr7_menu_sin_marcar_es_infraccion_solo_si_la_pagina_no_tiene_ninguna_navegacion(pagina, servidor):
    from bot_accesibilidad.analisis.modulos.principio_1_perceptible.pauta_1_3_adaptable import estructura_solo_visual
    pagina.goto(servidor(H % f"<header>{MENU_DIV}</header><main><h1>Hola</h1></main>", "m1.html"))
    r, hs, rev = estructura_solo_visual(pagina)
    assert r == "infraccion" and rev and [h.tipo for h in hs if "menú" in h.descripcion] == ["violacion"]
    pagina.goto(servidor(H % f"<header><nav><a href='/'>Inicio</a><a href='/a'>A</a><a href='/b'>B</a></nav></header><footer>{MENU_DIV}</footer><main><h1>Hola</h1></main>", "m2.html"))
    r, hs, _ = estructura_solo_visual(pagina)
    assert r == "sin_infraccion" and [h.tipo for h in hs if "menú" in h.descripcion] == ["incompleto"]
    pagina.goto(servidor(H % "<header><nav><a href='/'>Inicio</a><a href='/a'>A</a><a href='/b'>B</a></nav></header><main><h1>Hola</h1></main>", "m3.html"))
    assert not [h for h in estructura_solo_visual(pagina)[1] if "menú" in h.descripcion]


# ------------------------------------------------------------------ TR-28
def test_tr28_una_sola_via_en_varias_paginas_es_infraccion():
    ps = [_p(i, vias={"navegacion": True}) for i in range(3)]
    c = _ejecutar(ps)["TR-28"]
    r, hs, rev = c[ps[0].url]
    assert r == "infraccion" and hs[0].tipo == "violacion" and rev and "buscador" in hs[0].detalle
    assert c[ps[1].url][0] == "infraccion" and c[ps[1].url][1] == []  # el hallazgo se reporta una sola vez


def test_tr28_con_pocas_paginas_queda_a_revision():
    ps = [_p(i, vias={"navegacion": True}) for i in range(2)]
    r, hs, _ = _ejecutar(ps)["TR-28"][ps[0].url]
    assert r == "sin_infraccion" and hs[0].tipo == "incompleto"


def test_tr28_dos_vias_en_paginas_distintas_cumple():
    ps = [_p(0, vias={"navegacion": True}), _p(1, vias={"busqueda": True}), _p(2)]
    c = _ejecutar(ps)["TR-28"]
    assert all(v[0] == "sin_infraccion" and v[1] == [] for v in c.values())


def test_tr28_sin_huellas_no_se_evalua():
    assert "TR-28" not in _ejecutar([PaginaEvaluada("https://x.cl/0", {}), PaginaEvaluada("https://x.cl/1", {})])


def test_tr28_las_paginas_excepcionales_no_cuentan():
    ps = [_p(0, vias={"navegacion": True}), _p(1, vias={"navegacion": True}), _p(2, vias={"navegacion": True}),
          _p(3, vias={"navegacion": True, "busqueda": True}, excepcional="tiene un campo de contraseña")]
    c = _ejecutar(ps)["TR-28"]
    assert c[ps[0].url][0] == "infraccion" and c[ps[3].url][0] == "no_aplicable"  # la búsqueda del acceso no salva al sitio


# ------------------------------------------------------------------ TR-41
def test_tr41_menu_reordenado_se_senala_y_agregar_enlaces_no():
    base = _menu("inicio", "tramites", "noticias", "contacto")
    ps = [_p(0, [base]), _p(1, [base]), _p(2, [_menu("inicio", "noticias", "tramites", "contacto")]),
          _p(3, [_menu("inicio", "tramites", "transparencia", "noticias", "contacto")])]
    c = _ejecutar(ps)["TR-41"]
    assert c[ps[2].url][0] == "infraccion" and c[ps[2].url][1][0].tipo == "violacion"
    assert "inicio › noticias › tramites" in c[ps[2].url][1][0].detalle
    assert c[ps[0].url][0] == c[ps[3].url][0] == "sin_infraccion"  # agregar un enlace no cambia el orden de los comunes


def test_tr41_las_paginas_excepcionales_no_se_comparan():
    base = _menu("inicio", "tramites", "noticias", "contacto")
    ps = [_p(0, [base]), _p(1, [base]), _p(2, [_menu("inicio", "noticias", "tramites", "contacto")], excepcional="tiene un campo de contraseña")]
    c = _ejecutar(ps)["TR-41"]
    assert c[ps[2].url][0] == "no_aplicable" and c[ps[0].url][0] == c[ps[1].url][0] == "sin_infraccion"


def test_tr41_con_solo_dos_paginas_es_infraccion_y_pide_revisar_ambas():
    ps = [_p(0, [_menu("inicio", "tramites", "noticias")]), _p(1, [_menu("inicio", "noticias", "tramites")])]
    r, hs, rev = _ejecutar(ps)["TR-41"][ps[1].url]
    assert r == "infraccion" and rev and hs[0].tipo == "violacion" and ps[0].url in hs[0].detalle and "revise ambas" in hs[0].detalle
    assert _ejecutar(ps)["TR-41"][ps[0].url][0] == "sin_infraccion"


def test_tr41_bloques_distintos_o_paginas_sin_menu_no_se_comparan():
    ps = [_p(0, [_menu("inicio", "tramites", "noticias")]), _p(1, [_menu("a", "b", "c", region="lateral")]), _p(2)]
    c = _ejecutar(ps)["TR-41"]
    assert {v[0] for v in c.values()} == {"no_aplicable"}


def test_tr41_una_sola_pagina_no_se_compara():
    assert "TR-41" not in _ejecutar([_p(0, [_menu("a", "b", "c")])])


# ------------------------------------------------------------------ TR-42
def _f(nombre, texto=None):
    return {"nombre": nombre, "texto": texto or nombre.capitalize(), "region": "cabecera", "sel": "button"}


def test_tr42_nombre_distinto_para_la_misma_funcion():
    ps = [_p(0, funciones={"buscar": _f("buscar")}), _p(1, funciones={"buscar": _f("buscar")}), _p(2, funciones={"buscar": _f("encontrar")}), _p(3)]
    c = _ejecutar(ps)["TR-42"]
    r, hs, _ = c[ps[2].url]
    assert r == "sin_infraccion" and hs[0].tipo == "incompleto" and "Encontrar" in hs[0].descripcion and "«buscar»" in hs[0].descripcion
    assert c[ps[0].url][1] == [] and c[ps[3].url][0] == "no_aplicable"


def test_tr42_nombres_iguales_no_se_senalan():
    ps = [_p(i, funciones={"inicio": _f("inicio")}) for i in range(3)]
    assert all(v[0] == "sin_infraccion" and v[1] == [] for v in _ejecutar(ps)["TR-42"].values())


# ------------------------------------------------------------------ TR-43
def _a(texto, region, posicion=50):
    return {"texto": texto, "region": region, "posicion": posicion, "sel": "a"}


def test_tr43_ayuda_en_otra_zona_se_senala():
    ps = [_p(0, ayuda=[_a("contacto", "pie")]), _p(1, ayuda=[_a("contacto", "pie")]), _p(2, ayuda=[_a("contacto", "cabecera")])]
    c = _ejecutar(ps)["TR-43"]
    assert c[ps[2].url][1][0].tipo == "incompleto" and "pie" in c[ps[2].url][1][0].detalle and c[ps[0].url][1] == []


def test_tr43_orden_de_ayuda_distinto_se_senala():
    ps = [_p(0, ayuda=[_a("contacto", "pie"), _a("preguntas frecuentes", "pie")]), _p(1, ayuda=[_a("contacto", "pie"), _a("preguntas frecuentes", "pie")]),
          _p(2, ayuda=[_a("preguntas frecuentes", "pie"), _a("contacto", "pie")])]
    c = _ejecutar(ps)["TR-43"]
    assert "orden" in c[ps[2].url][1][0].descripcion and c[ps[0].url][1] == []


def test_tr43_sin_ayuda_repetida_no_aplica():
    ps = [_p(0, ayuda=[_a("contacto", "pie")]), _p(1), _p(2)]
    assert {v[0] for v in _ejecutar(ps)["TR-43"].values()} == {"no_aplicable"}


# ------------------------------------------------------------------ piezas comunes y registro
def test_orden_distinto_ignora_elementos_agregados_o_quitados():
    assert orden_distinto(["a", "b", "c"], ["a", "x", "b", "c"], 3) is None
    assert orden_distinto(["a", "b", "c"], ["a", "c", "b"], 3) == (["a", "b", "c"], ["a", "c", "b"])
    assert orden_distinto(["a", "b", "c"], ["c", "b"], 3) is None  # pocos elementos en común
    assert mas_frecuente(["x", "y", "y", "x", "z"]) == ("x", 2)


def test_los_criterios_de_sitio_estan_registrados_y_no_corren_por_pagina(pagina, servidor):
    modulos.cargar()
    assert {t for t, (f, _) in modulos.REGISTRO.items() if f == "sitio"} == {"TR-28", "TR-41", "TR-42", "TR-43"}
    pagina.goto(servidor(H % "<p>x</p>"))
    for fase in ("escritorio", "final"):
        res, _ = modulos.ejecutar(pagina, fase)
        assert not {"TR-28", "TR-41", "TR-42", "TR-43"} & set(res)


def test_un_modulo_de_sitio_que_falla_no_detiene_a_los_demas(monkeypatch):
    modulos.cargar()
    original = modulos.REGISTRO["TR-28"]
    monkeypatch.setitem(modulos.REGISTRO, "TR-28", ("sitio", lambda p, v: 1 / 0))
    ps = [_p(i, [_menu("a", "b", "c")]) for i in range(3)]
    cambios, errores = modulos.ejecutar_sitio(ps, VISTA)
    assert "TR-28" not in cambios and "TR-41" in cambios and "TR-28" in errores[0]
    assert original[0] == "sitio"


# ------------------------------------------------------------------ base de datos
def test_el_resultado_de_un_criterio_se_reemplaza_en_la_base(tmp_path):
    from bot_accesibilidad.analisis.modulos.utilidades import nuevo_hallazgo
    from bot_accesibilidad.db import conexion
    from bot_accesibilidad.db.repositorio import Repositorio
    from bot_accesibilidad.modelos import Sitio
    con = conexion.preparar(tmp_path / "bd.sqlite", lambda m: True)
    repo = Repositorio(con)
    repo.iniciar_ejecucion({}, "h")
    S = Sitio(nombre="n", url="https://x.cl", base="x.cl")
    S.sid = repo.crear_sitio("n", "x.cl")
    res = {"TR-41": ResultadoCriterio()}
    pid = repo.guardar_pagina(S, "https://x.cl/", "https://x.cl/", "principal", 1, 0, "completada", None, 200, 10, 1, res)
    assert isinstance(pid, int)
    r = ResultadoCriterio()
    r.poner("infraccion", "modulo_propio")
    r.sujeto = True
    r.hallazgos = [nuevo_hallazgo("TR-41", "violacion", "d", "nav", "")]
    repo.actualizar_criterio(pid, "TR-41", r)
    repo.actualizar_criterio(pid, "TR-41", r)  # idempotente: no duplica hallazgos
    fila = con.execute("SELECT resultado,sujeto_revision,n_elementos,fuente_deteccion FROM resultado_criterio WHERE pagina_id=?", (pid,)).fetchone()
    assert tuple(fila) == ("infraccion", 1, 1, "modulo_propio")
    assert con.execute("SELECT COUNT(*) FROM hallazgo").fetchone()[0] == 1
    repo.actualizar_criterio(pid, "TR-99", r)  # un criterio que no existe no hace nada
    con.close()
