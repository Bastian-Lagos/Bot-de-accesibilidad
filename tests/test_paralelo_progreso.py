"""Evaluación de varios sitios a la vez, barra de progreso, límite de ritmo compartido y enlaces de acción."""
import io
import logging
import threading
import time
from types import SimpleNamespace

import pytest

from bot_accesibilidad import entradas
from bot_accesibilidad.db import conexion
from bot_accesibilidad.db.repositorio import Repositorio
from bot_accesibilidad.logs.configuracion import FiltroSitio, sitio_actual
from bot_accesibilidad.progreso import Progreso, ProgresoNulo, TOPE_EN_CURSO
from bot_accesibilidad.rastreo import paralelo
from bot_accesibilidad.rastreo.alcance import accion_destructiva
from bot_accesibilidad.rastreo.ritmo import LimitadorRitmo


# ------------------------------------------------------------------ barra de progreso
def _barra(*nombres):
    b = Progreso(salida=io.StringIO())
    b.iniciar(list(nombres))
    b.parar.set()  # sin el hilo de redibujo: la prueba controla el estado
    return b


def test_un_sitio_en_curso_no_pasa_del_80_por_ciento_aunque_no_queden_paginas_conocidas():
    b = _barra("a")
    b.sitio_iniciado("a")
    b.sitio_avance("a", 10, 0, 10)
    assert b.total() == pytest.approx(TOPE_EN_CURSO)
    b.sitio_terminado("a")
    assert b.total() == 1.0


def test_si_aparecen_mas_paginas_el_progreso_se_mantiene_y_no_retrocede():
    b = _barra("a")
    b.sitio_iniciado("a")
    b.sitio_avance("a", 5, 0, 10)  # 5 hechas y nada más descubierto: 80 %
    antes = b.total()
    b.sitio_avance("a", 5, 5, 10)  # aparecen más páginas: el objetivo sube, la barra no baja
    assert b.total() == pytest.approx(antes)


def test_el_total_es_el_promedio_de_los_sitios():
    b = _barra("a", "b")
    b.sitio_iniciado("a")
    b.sitio_terminado("a")
    assert b.total() == pytest.approx(0.5)
    b.sitio_iniciado("b")
    b.sitio_avance("b", 1, 1, 10)
    assert 0.5 < b.total() < 1.0


def test_la_barra_no_dibuja_sin_terminal_y_el_progreso_nulo_no_hace_nada():
    assert Progreso.disponible(io.StringIO()) is False
    n = ProgresoNulo()
    n.iniciar(["x"])
    n.sitio_avance("x", 1, 1, 1)
    with n.pausa():
        pass


def test_la_linea_de_la_barra_muestra_porcentaje_sitios_y_paginas():
    b = _barra("a", "b")
    b.sitio_iniciado("a")
    b.sitio_avance("a", 2, 2, 4)
    linea = b.linea()
    assert "%" in linea and "sitios 0/2" in linea and "páginas 2" in linea and "a 2/4" in linea


# ------------------------------------------------------------------ varios sitios a la vez
class _Rastreador:
    def __init__(self, vivos, maximo, fallar=()):
        self.vivos, self.maximo, self.fallar = vivos, maximo, fallar

    def evaluar_sitio(self, nombre, url):
        if nombre in self.fallar:
            raise RuntimeError("falla simulada")
        with self.vivos["cerrojo"]:
            self.vivos["n"] += 1
            self.maximo[0] = max(self.maximo[0], self.vivos["n"])
        time.sleep(0.15)
        with self.vivos["cerrojo"]:
            self.vivos["n"] -= 1
        return SimpleNamespace(nombre=nombre)


def test_con_un_trabajador_se_usa_el_navegador_principal_y_se_respeta_el_orden():
    vivos, maximo, usados = {"n": 0, "cerrojo": threading.Lock()}, [0], []
    sitios = [(f"s{i}", f"https://s{i}.cl/") for i in range(4)]

    def crear(browser):
        usados.append(browser)
        return _Rastreador(vivos, maximo)
    res, error = paralelo.evaluar(sitios, crear, 1, threading.Event(), navegador_principal="principal")
    assert [r.nombre for r in res] == ["s0", "s1", "s2", "s3"] and not error and usados == ["principal"] and maximo[0] == 1


def test_un_sitio_con_falla_no_detiene_a_los_demas_en_paralelo(monkeypatch):
    vivos, maximo, fallos = {"n": 0, "cerrojo": threading.Lock()}, [0], []

    class Fake:  # evita iniciar Chromium: el trabajador recibe un «navegador» de mentira
        pass
    import sys
    import types
    mod = types.ModuleType("playwright.sync_api")
    mod.sync_playwright = lambda: SimpleNamespace(start=lambda: SimpleNamespace(stop=lambda: None))
    monkeypatch.setitem(sys.modules, "playwright", types.ModuleType("playwright"))
    monkeypatch.setitem(sys.modules, "playwright.sync_api", mod)
    monkeypatch.setattr(paralelo.lanzador, "lanzar", lambda pw: SimpleNamespace(close=lambda: None))
    sitios = [(f"s{i}", f"https://s{i}.cl/") for i in range(6)]
    res, error = paralelo.evaluar(sitios, lambda b: _Rastreador(vivos, maximo, fallar=("s2",)), 3, threading.Event(), al_fallar=fallos.append)
    assert sorted(r.nombre for r in res) == ["s0", "s1", "s3", "s4", "s5"] and error and fallos == ["s2"]
    assert maximo[0] >= 2  # realmente hubo sitios a la vez


def test_la_cantidad_automatica_de_trabajadores_se_limita():
    assert [paralelo.trabajadores_por_defecto(n) for n in (1, 2, 3, 10)] == [1, 2, 3, 3]


def test_se_valida_el_parametro_paralelo_y_los_nombres_repetidos_se_distinguen():
    a = SimpleNamespace(urls=["http://127.0.0.1:1/", "http://127.0.0.1:2/"], lista=None, max_paginas=1, max_subdominios=1, max_por_patron=1,
                        max_minutos_sitio=1, paralelo=None)
    assert [n for n, _ in entradas.construir_sitios(a)] == ["127.0.0.1", "127.0.0.1 (2)"]
    a.paralelo = 9
    with pytest.raises(entradas.ErrorParametro):
        entradas.construir_sitios(a)


# ------------------------------------------------------------------ recursos compartidos entre hilos
def test_el_limitador_reparte_turnos_entre_hilos_del_mismo_sitio():
    lim, instantes = LimitadorRitmo(), []

    def ir():
        lim.esperar("sitio.cl", 0.2)
        instantes.append(time.time())
    hilos = [threading.Thread(target=ir) for _ in range(4)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    instantes.sort()
    assert all(b - a >= 0.18 for a, b in zip(instantes, instantes[1:]))  # nunca dos navegaciones al mismo sitio sin la separación mínima


def test_la_base_de_datos_admite_escrituras_desde_varios_hilos(tmp_path):
    con = conexion.inicializar(tmp_path / "r.sqlite")
    repo = Repositorio(con)
    repo.iniciar_ejecucion({}, "h")
    errores = []

    def escribir(i):
        try:
            for j in range(20):
                repo.crear_sitio(f"s{i}-{j}", f"s{i}.cl")
        except Exception as e:  # noqa: BLE001
            errores.append(e)
    hilos = [threading.Thread(target=escribir, args=(i,)) for i in range(4)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    assert not errores and con.execute("SELECT COUNT(*) FROM sitio_ejecucion").fetchone()[0] == 80


def test_el_registro_antepone_el_sitio_solo_cuando_hay_varios_a_la_vez():
    f = FiltroSitio()
    r = logging.LogRecord("x", logging.INFO, "", 0, "  ✔ página", None, None)
    sitio_actual.nombre = None
    f.filter(r)
    assert r.msg == "  ✔ página"
    sitio_actual.nombre = "sii.cl"
    f.filter(r)
    f.filter(r)  # un segundo manejador no lo antepone otra vez
    assert r.msg == "[sii.cl] ✔ página"
    sitio_actual.nombre = None


# ------------------------------------------------------------------ enlaces que ejecutan acciones
@pytest.mark.parametrize("url,esperado", [
    ("https://x.cl/logout", True), ("https://x.cl/auth/Logout.php", True), ("https://x.cl/eliminar-cuenta", True), ("https://x.cl/borrar/12", True),
    ("https://x.cl/p?action=delete&id=3", True), ("https://x.cl/cerrar-sesion", True), ("https://x.cl/como-salir", False),
    ("https://x.cl/tramites/eliminacion", False), ("https://x.cl/deleted", False), ("https://x.cl/", False)])
def test_el_bot_no_abre_enlaces_que_podrian_cerrar_sesion_o_eliminar(url, esperado):
    assert accion_destructiva(url) is esperado
