"""Listas de detección: formato, coincidencias sin tildes, ajuste por sitio y archivo propio, y que el código no vuelva a esconder palabras."""
import re
from pathlib import Path

import pytest

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

from bot_accesibilidad import config
from bot_accesibilidad.analisis import listas

RAIZ = Path(config.__file__).parent


def _q(x):
    return "'" + x + "'"


def _toml(ruta, reglas, grupos=()):
    """reglas: [(id, tipo, [valores], ambito (texto o lista), accion)]; grupos: [(nombre, [ambitos])]."""
    t = ""
    for nombre, ambitos in grupos:
        t += f'[[grupo]]\nnombre = "{nombre}"\nambitos = [{", ".join(_q(a) for a in ambitos)}]\n\n'
    for id_, tipo, vals, ambito, accion in reglas:
        amb = "[" + ", ".join(_q(a) for a in ambito) + "]" if isinstance(ambito, list) else _q(ambito)
        t += f'[[regla]]\nid = "{id_}"\ntipo = "{tipo}"\nambito = {amb}\naccion = "{accion}"\nvalores = [{", ".join(_q(v) for v in vals)}]\n\n'
    Path(ruta).write_text(t, encoding="utf-8")
    return ruta


def _fila(lista, tipo, valor, ambito="*", accion="agregar"):
    return dict(lista=lista, tipo=tipo, valor=valor, etiqueta="", ambito=ambito, accion=accion, tr="", nota="")


def test_frase_no_distingue_mayusculas_ni_tildes():
    v = listas.Listas([_fila("x", "frase", "transmision en vivo")]).para("a.cl")
    r = v.regex("x")
    assert r.search("Transmisión EN   vivo") and r.search("transmision en vivo") and not r.search("transmitir")


def test_palabra_exige_palabra_completa_y_regex_se_respeta(tmp_path):
    base = _toml(tmp_path / "l.toml", [("p", "palabra", ["live"], "*", "agregar"), ("q", "regex", [r"sign.?out"], "*", "agregar")])
    v = listas.cargar(base).para("a.cl")
    assert v.regex("p").search("Live now") and not v.regex("p").search("deliver") and v.regex("q").search("signOut()")
    assert not v.regex("inexistente").search("cualquier cosa")  # lista vacía: nunca coincide


def test_regex_tambien_ignora_tildes_y_respeta_escapes_y_clases(tmp_path):
    v = listas.cargar(_toml(tmp_path / "l.toml", [("r", "regex", [r"(su sesion)[^.]{0,5}(expirara)|\d+ min"], "*", "agregar")])).para("a.cl")
    r = v.regex("r")
    assert r.search("Su sesión expirará") and r.search("su sesion expirara") and r.search("quedan 15 min") and not r.search("su sesión. expirará")


def test_una_regla_agrupa_varios_valores_y_acepta_ambito_como_lista(tmp_path):
    ruta = tmp_path / "l.toml"
    ruta.write_text("""# comentario: se admiten
[[regla]]
id = "imagenes"
tr = ["TR-1"]
ambito = ["ejemplo.cl", "https://otro.cl/a"]
tipo = "frase"
valores = ["img", "img_x", "ximg"]
nota = "nombres genéricos"
""", encoding="utf-8")
    L = listas.cargar(ruta)
    assert len(L.filas) == 3 and L.filas[0]["tr"] == "TR-1" and L.nombres() == ["imagenes"]
    assert L.para("https://sub.ejemplo.cl/x").regex("imagenes").search("IMG_X.jpg") and L.para("https://otro.cl/a").regex("imagenes").search("ximg")
    assert not L.para("https://otro.cl/b").regex("imagenes").search("img")


AMBITOS = [
    ("https://ejemplo.cl/noticias/2026/nota-1", True), ("https://ejemplo.cl/noticias/2026/nota-1/", True),
    ("https://ejemplo.cl/noticias/2026/nota-2", False), ("https://www.otro.cl/", False)]


@pytest.mark.parametrize("ambito,url,esperado", [
    ("https://ejemplo.cl/noticias/2026/nota-1", u, e) for u, e in AMBITOS] + [
    ("https://ejemplo.cl/a; https://otro.cl/b", "https://otro.cl/b", True),                       # lista de páginas
    ("https://ejemplo.cl/a; https://otro.cl/b", "https://otro.cl/c", False),
    ("ejemplo.cl/noticias/*", "https://sub.ejemplo.cl/noticias/x/y", False),                       # sección: no incluye subdominios
    ("ejemplo.cl/noticias/*", "https://ejemplo.cl/noticias/x/y", True),
    ("ejemplo.cl", "https://a.b.ejemplo.cl/x", True),                                              # dominio y subdominios
    ("*.ejemplo.cl", "https://ejemplo.cl/", False), ("*.ejemplo.cl", "https://a.ejemplo.cl/", True),  # solo subdominios
    ("ejemplo.cl; otro.cl; gob.cl", "https://www.gob.cl/", True),                                  # varios dominios
    ("*; !ejemplo.cl/privado/*", "https://ejemplo.cl/privado/x", False),                           # todo salvo una sección
    ("*; !ejemplo.cl/privado/*", "https://ejemplo.cl/publico", True),
    ("regex:/tramites/\\d+$", "https://x.cl/tramites/123", True),
    ("regex:/tramites/\\d+$", "https://x.cl/tramites/abc", False),
    ("https://x.cl/buscar?q=1", "https://x.cl/buscar?q=1", True), ("https://x.cl/buscar", "https://x.cl/buscar?q=2", True)])
def test_ambitos_de_pagina_seccion_dominio_y_lista(ambito, url, esperado):
    assert listas.en_ambito(ambito, url) is esperado


def test_grupos_con_nombre_y_ajuste_por_pagina(tmp_path):
    ruta = _toml(tmp_path / "l.toml", [
        ("l", "frase", ["base"], "*", "agregar"), ("l", "frase", ["grupo"], ["@portales", "!uno.cl/interno/*"], "agregar"),
        ("l", "frase", ["pagina"], "https://tres.cl/faq", "agregar"), ("l", "frase", ["base"], "https://tres.cl/faq", "excluir")],
        grupos=[("portales", ["uno.cl", "dos.cl"])])
    L = listas.cargar(ruta)
    assert L.para("https://dos.cl/x").regex("l").search("grupo") and not L.para("https://tres.cl/").regex("l").search("grupo")
    assert not L.para("https://uno.cl/interno/a").regex("l").search("grupo")
    faq = L.para("https://tres.cl/faq/").regex("l")
    assert faq.search("pagina") and not faq.search("base") and L.para("https://tres.cl/otra").regex("l").search("base")
    assert "@portales" not in L.nombres()


def test_ajuste_por_sitio_y_exclusion(tmp_path):
    base = _toml(tmp_path / "base.toml", [("l", "frase", ["uno", "dos"], "*", "agregar")])
    propio = _toml(tmp_path / "propio.toml", [("l", "frase", ["tres"], "ejemplo.cl", "agregar"), ("l", "frase", ["dos"], "ejemplo.cl", "excluir")])
    L = listas.cargar(base, propio)
    otro, sitio = L.para("otro.cl").regex("l"), L.para("www.sub.ejemplo.cl").regex("l")  # el ajuste vale para subdominios
    assert otro.search("dos") and not otro.search("tres")
    assert sitio.search("tres") and sitio.search("uno") and not sitio.search("dos")


@pytest.mark.parametrize("texto,mensaje", [
    ('[[regla]]\nid = "l"\ntipo = "otro"\nvalores = ["x"]\n', "«tipo» debe ser"),
    ('[[regla]]\nid = "l"\ntipo = "frase"\naccion = "borrar"\nvalores = ["x"]\n', "«accion» debe ser"),
    ('[[regla]]\nid = "l"\ntipo = "regex"\nvalores = ["("]\n', "expresión regular inválida"),
    ('[[regla]]\nid = "l"\ntipo = "frase"\n', "«valores»"),
    ('[[regla]]\nid = "l"\ntipo = "frase"\nvalores = []\n', "«valores»"),
    ('[[regla]]\nid = "l"\ntipo = "frase"\nvalores = ["x"\n', "formato inválido"),
    ('[[regla]]\ntipo = "frase"\nvalores = ["x"]\n', "«id»"),
    ('[[reglas]]\nid = "l"\n', "secciones desconocidas")])
def test_archivo_invalido_da_un_error_claro(tmp_path, texto, mensaje):
    ruta = tmp_path / "l.toml"
    ruta.write_text(texto, encoding="utf-8")
    with pytest.raises(listas.ErrorListas, match=mensaje):
        listas.cargar(ruta)


def test_aplicar_reemplaza_las_marcas_del_codigo_js(tmp_path):
    v = listas.cargar(config.RUTA_LISTAS).para("a.cl")
    js = v.aplicar("const A = {{lista:control_audio}}; const P = {{pares:proveedores_video}};")
    assert "{{" not in js and "new RegExp" in js and '"YouTube"' in js


def test_los_modulos_solo_usan_listas_que_existen_y_no_esconden_palabras():
    L = listas.cargar(config.RUTA_LISTAS, None, config.RUTA_UMBRALES)
    nombres, umbrales, usados, usadas = set(L.nombres()), set(L.umbrales()), set(), set()
    for ruta in (RAIZ / "analisis" / "modulos").rglob("*.py"):
        codigo = ruta.read_text(encoding="utf-8")
        usadas |= {m.group(2) for m in re.finditer(r"\{\{(lista|pares):([a-z_]+)\}\}", codigo)}
        usadas |= set(re.findall(r'regex\("([a-z_]+)"\)', codigo)) | set(re.findall(r'"(palabras_vacias_[a-z]{2})"', codigo))
        usados |= {m.group(1) for m in re.finditer(r"\{\{num:([a-z_0-9]+)\}\}", codigo)} | set(re.findall(r'numero\("([a-z_0-9]+)"\)', codigo))
        # salvaguarda: ninguna expresión con palabras en español/inglés debe volver a escribirse dentro del código
        assert not re.search(r"=\s*/[^/\n]*(paus|transcrip|sesi|en vivo|silenci)[^/\n]*/[a-z]*;", codigo), ruta.name
    assert usadas and usadas <= nombres, usadas - nombres
    assert nombres <= usadas, f"listas sin uso: {nombres - usadas}"
    assert usados <= umbrales, f"umbrales usados y no definidos: {usados - umbrales}"
    assert umbrales <= usados, f"umbrales sin uso: {umbrales - usados}"


def test_cada_lista_esta_documentada_y_tiene_nota():
    doc = (RAIZ.parents[1] / "docs" / "listas_deteccion.md").read_text(encoding="utf-8")
    reglas = tomllib.loads(Path(config.RUTA_LISTAS).read_text(encoding="utf-8"))["regla"]
    for nombre in {r["id"] for r in reglas}:
        assert f"`{nombre}`" in doc, nombre
        assert any(r.get("nota") for r in reglas if r["id"] == nombre), f"{nombre} sin nota"
    assert all(r.get("tr") for r in reglas)  # cada regla dice qué criterios la usan
    umbrales = tomllib.loads(Path(config.RUTA_UMBRALES).read_text(encoding="utf-8"))["umbral"]
    for u in umbrales:
        assert f"`{u['id']}`" in doc, u["id"]
        assert u.get("nota") and u.get("tr"), u["id"]
    assert "Por qué CSV" not in doc


@pytest.mark.navegador
def test_una_lista_propia_cambia_lo_que_detecta_el_modulo(pagina, servidor, tmp_path):
    """Con el botón «Alargar plazo» el criterio de tiempo no lo reconoce hasta que se agrega a la lista del sitio."""
    from bot_accesibilidad.analisis.contexto import Contexto
    from bot_accesibilidad.analisis.modulos.principio_2_operable.pauta_2_2_tiempo_suficiente import JS_TIEMPO
    pagina.goto(servidor("<button>Alargar plazo</button><p>Su sesión expirará pronto</p>", "t.html"))
    base = listas.cargar(config.RUTA_LISTAS)
    host = "127.0.0.1"
    sin = pagina.evaluate(base.para(host).aplicar(JS_TIEMPO))
    propio = _toml(tmp_path / "p.toml", [("extender_tiempo", "frase", ["alargar plazo"], "127.0.0.1", "agregar")])
    con = pagina.evaluate(listas.cargar(config.RUTA_LISTAS, propio).para(host).aplicar(JS_TIEMPO))
    assert sin["extension"] == 0 and con["extension"] == 1
    assert Contexto(pagina, listas=listas.cargar(config.RUTA_LISTAS, propio)).listas is not None


def test_un_umbral_se_ajusta_por_ambito_y_el_ultimo_gana(tmp_path):
    base = tmp_path / "u.toml"
    base.write_text('[[umbral]]\nid = "n"\nvalor = 80\n\n[[umbral]]\nid = "n"\nambito = "ejemplo.cl"\nvalor = 120\n', encoding="utf-8")
    L = listas.cargar(base)
    assert L.para("https://otro.cl").numero("n") == 80 and L.para("https://ejemplo.cl/x").numero("n") == 120
    assert L.para("a.cl").aplicar("const X = {{num:n}};") == "const X = 80;"
    with pytest.raises(listas.ErrorListas, match="no hay un umbral|No hay un umbral"):
        L.para("a.cl").numero("otro")
    malo = tmp_path / "m.toml"
    malo.write_text('[[umbral]]\nid = "n"\nvalor = "mucho"\n', encoding="utf-8")
    with pytest.raises(listas.ErrorListas, match="«valor» debe ser un número"):
        listas.cargar(malo)


@pytest.mark.navegador
def test_una_palabra_que_termina_en_letra_con_tilde_coincide_entera_en_python_y_en_javascript(pagina, tmp_path):
    L = listas.cargar(_toml(tmp_path / "l.toml", [("p", "palabra", ["aquí", "más información"], "*", "agregar")])).para("a.cl")
    assert L.regex("p").search("Haga clic aquí") and L.regex("p").search("MAS INFORMACION") and not L.regex("p").search("aquíes")
    assert not L.regex("p").search("paraquí") and L.regex("p").search("(aquí)")
    assert pagina.evaluate(L.aplicar("() => [{{lista:p}}.test('Haga clic aquí'), {{lista:p}}.test('aquíes'), {{lista:p}}.test('Más información')]")) == [True, False, True]
