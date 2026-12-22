import pytest

from bot_accesibilidad import config
from bot_accesibilidad.analisis.matriz import cargar_matriz
from bot_accesibilidad.analisis.puntuacion import agregar_sitio, estrellas
from bot_accesibilidad.modelos import PaginaEvaluada, ResultadoCriterio


@pytest.mark.parametrize("puntaje,esfuerzo,esperado", [
    (100, 0, 5.0), (77.3, 24.5, 2.5), (62.7, 41.4, 2.0), (91.7, 4.8, 4.0), (25, 90, 0.0), (10, 60, 0.0), (0, 100, 0.0)])
def test_estrellas(puntaje, esfuerzo, esperado):
    assert estrellas(puntaje, esfuerzo) == esperado


def test_estrellas_sin_puntaje():
    assert estrellas(None, None) is None


def _pagina(url, resultado):
    matriz, _ = cargar_matriz(config.RUTA_MATRIZ)
    return PaginaEvaluada(url, {m["id"]: ResultadoCriterio(resultado, fuente="axe_core") for m in matriz}), matriz


def test_todo_sin_infraccion_da_100_y_0():
    pag, matriz = _pagina("u", "sin_infraccion")
    info, puntaje, esfuerzo, excl = agregar_sitio([pag], matriz)
    assert puntaje == pytest.approx(100) and esfuerzo == pytest.approx(0)
    # los criterios que solo se deciden con juicio humano (categoría A) no pueden declararse cumplidos: quedan pendientes y fuera del puntaje
    assert {t for t, m in excl if m == "pendiente_revision"} == {m["id"] for m in matriz if m["categoria"] == "A"} and len(excl) == 13


def test_todo_con_infraccion_da_0_y_100():
    pag, matriz = _pagina("u", "infraccion")
    _, puntaje, esfuerzo, _ = agregar_sitio([pag], matriz)
    assert puntaje == pytest.approx(0) and esfuerzo == pytest.approx(100)


def test_criterios_excluidos_segun_su_motivo():
    pag, matriz = _pagina("u", "sin_infraccion")
    pag.res["TR-1"] = ResultadoCriterio("no_aplicable", fuente="axe_core")
    pag.res["TR-2"] = ResultadoCriterio()  # nadie lo evaluó
    pag.res["TR-3"] = ResultadoCriterio("no_evaluable", fuente="axe_core")
    _, puntaje, _, excl = agregar_sitio([pag], matriz)
    motivos = dict(excl)
    assert {t: motivos[t] for t in ("TR-1", "TR-2", "TR-3")} == {"TR-1": "no_aplicable", "TR-2": "sin_cobertura", "TR-3": "no_evaluable"}
    assert {t for t, m in excl if m == "pendiente_revision"} == {m["id"] for m in matriz if m["categoria"] == "A"} - {"TR-2", "TR-3"}
    assert puntaje == pytest.approx(100)  # un criterio excluido no suma ni resta
