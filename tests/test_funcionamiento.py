"""Métricas de funcionamiento del bot, formato de fechas, gráfico de portada y funciones JavaScript compartidas."""
import sqlite3

import pytest
from openpyxl import load_workbook

from bot_accesibilidad.analisis.modulos.utilidades import js_vis, veredicto
from bot_accesibilidad.db import conexion, metricas
from bot_accesibilidad.db.esquema import VERSION_ESQUEMA
from bot_accesibilidad.modelos import Hallazgo, Sitio
from bot_accesibilidad.reportes.componentes import grafico_barras
from bot_accesibilidad.reportes.formato import fecha_legible


def _sitio(nombre="s", paginas=()):
    S = Sitio(nombre, f"https://{nombre}.cl/", f"{nombre}.cl")
    S.estado, S.t_inicio, S.t_fin = "evaluado", 0.0, 12.0
    S.telemetria = list(paginas)
    return S


def _pag(url="https://s.cl/", total=2000, **extra):
    base = dict(url=url, estado="completada", motivo=None, http=200, intentos=1, total_ms=total, espera_ms=500, nav_ms=800, estab_ms=1000,
                axe_ms=300, modulos_ms=400, otros_ms=100, elementos_dom=900, enlaces=10, axe_ok=True, modulos_fallidos=0, modulos_omitidos=0,
                cortada=False, nativos_restaurados=0)
    return dict(base, **extra)


def test_el_resumen_suma_tiempos_y_cuenta_paginas_por_estado():
    S = _sitio(paginas=[_pag(total=1000), _pag("u2", total=3000), dict(url="u3", estado="omitida", motivo="robots.txt", total_ms=5),
                        dict(url="u4", estado="error", motivo="HTTP 500", total_ms=10)])
    m = metricas.calcular([S], 60.0)
    e = m["ejecucion"]
    assert (e["paginas_completadas"], e["paginas_omitidas"], e["paginas_error"]) == (2, 1, 1)
    assert e["pagina_mediana_s"] in (1.0, 3.0) and e["paginas_por_minuto"] == 2.0 and e["tiempo_axe_s"] == 0.6


def test_las_alertas_detectan_axe_caido_y_modulos_fallidos():
    S = _sitio(paginas=[_pag(axe_ok=False, modulos_fallidos=5), _pag("u2")])
    salud = metricas.evaluar_salud(metricas.calcular([S], 30))
    por = {nombre: nivel for nivel, nombre, _ in salud}
    assert por["axe-core"] == metricas.ALERTA and por["módulos propios"] == metricas.ALERTA
    assert metricas.estado_general(salud) == metricas.ALERTA


def test_una_ejecucion_normal_no_genera_alertas():
    S = _sitio(paginas=[_pag(), _pag("u2")])
    salud = metricas.evaluar_salud(metricas.calcular([S], 30))
    assert metricas.estado_general(salud) == metricas.OK


def test_se_marca_una_pagina_atipicamente_lenta_y_una_de_tamano_extremo():
    S = _sitio(paginas=[_pag(total=2000), _pag("u2", total=2000), _pag("u3", total=200000, elementos_dom=50000)])
    por = {n: nivel for nivel, n, _ in metricas.evaluar_salud(metricas.calcular([S], 300))}
    assert por["páginas lentas"] == metricas.AVISO and por["tamaño de las páginas"] == metricas.AVISO


def test_las_metricas_se_guardan_en_la_base_y_en_el_excel(tmp_path):
    con = conexion.inicializar(tmp_path / "r.sqlite")
    assert con.execute("PRAGMA user_version").fetchone()[0] == VERSION_ESQUEMA
    eid = con.execute("INSERT INTO ejecucion(fecha_inicio,estado,version_bot,version_axe,parametros,hash_matriz) VALUES('x','en_curso','v','a','{}','h')").lastrowid
    S = _sitio(paginas=[_pag(), dict(url="u3", estado="omitida", motivo="robots.txt", total_ms=5)])
    S.modulos_t = {"TR-1": [2, 50, 30, 0]}
    m = metricas.calcular([S], 10)
    salud = metricas.evaluar_salud(m)
    metricas.registrar(con, eid, m, salud, "0.0.0")
    assert con.execute("SELECT COUNT(*) FROM funcionamiento_pagina").fetchone()[0] == 2
    assert con.execute("SELECT estado_general FROM funcionamiento_ejecucion").fetchone()[0] == "OK"
    assert con.execute("SELECT tr_id,fallos FROM funcionamiento_modulo").fetchone() == ("TR-1", 0)
    ruta = metricas.exportar_xlsx(tmp_path / "m.xlsx", m, salud, "31/12/2026 02:00", "0.0.0")
    assert load_workbook(ruta).sheetnames == ["Resumen", "Salud", "Sitios", "Páginas", "Módulos"]


def test_una_base_de_la_version_5_se_migra_sin_perder_datos(tmp_path):
    ruta = tmp_path / "v5.sqlite"
    con = sqlite3.connect(ruta)
    con.executescript(conexion.ESQUEMA)
    for t in ("funcionamiento_ejecucion", "funcionamiento_pagina", "funcionamiento_modulo"):
        con.execute(f"DROP TABLE {t}")
    con.execute("INSERT INTO ejecucion(fecha_inicio,estado,version_bot,version_axe,parametros,hash_matriz) VALUES('x','completada','v','a','{}','h')")
    con.execute("PRAGMA user_version=5")
    con.commit()
    con.close()
    estado, _ = conexion.verificar(ruta)
    assert estado == "migrar"
    con = conexion.inicializar(ruta)
    assert con.execute("PRAGMA user_version").fetchone()[0] == VERSION_ESQUEMA
    assert con.execute("SELECT COUNT(*) FROM ejecucion").fetchone()[0] == 1
    assert con.execute("SELECT COUNT(*) FROM funcionamiento_pagina").fetchone()[0] == 0


# ------------------------------------------------------------------ presentación
def test_las_fechas_de_los_reportes_salen_como_dd_mm_aaaa_hh_mm():
    assert fecha_legible("20261231_014446") == "31/12/2026 01:44"
    assert fecha_legible("texto raro") == "texto raro"


def test_el_grafico_de_barras_omite_valores_en_cero_y_sin_datos_devuelve_none():
    assert grafico_barras([], "t") is None and grafico_barras([("TR-1", 0)], "t") is None
    assert grafico_barras([("TR-1", 5), ("TR-2", 3)], "t") is not None


# ------------------------------------------------------------------ código compartido
def test_js_vis_reproduce_las_variantes_que_usaban_los_modulos():
    assert "r.width > 0 && r.height > 0" in js_vis()
    assert "r.width >= 6 && r.height >= 6" in js_vis(minimo=6, ge=True)
    assert "+cs.opacity > 0.05" in js_vis(opacidad="+cs.opacity > 0.05")


def test_veredicto_resume_los_hallazgos():
    viol, inc = Hallazgo(tipo="violacion", regla="r", descripcion="d", selector="s"), Hallazgo(tipo="incompleto", regla="r", descripcion="d", selector="s")
    assert veredicto([viol, inc]) == ("infraccion", [viol, inc]) and veredicto([inc], True) == ("sin_infraccion", [inc], True)


def test_el_titulo_del_grafico_se_corta_en_30_caracteres_con_puntos_suspensivos():
    from bot_accesibilidad.reportes.pdf_sitio import criterios_repetidos, titulo_corto
    assert titulo_corto({"referencia_wcag": "1.4.3 Contraste (mínimo) (AA)"}) == "Contraste (mínimo)"
    largo = titulo_corto({"referencia_wcag": "1.4.13 Contenido en Hover o Focus con nombre larguísimo (AA)"})
    assert len(largo) <= 30 and largo.endswith("...")

    class S:
        info = {"TR-18": {"fallos": 54, "paginas_infr": 9}, "TR-31": {"fallos": 222, "paginas_infr": 11}, "TR-1": {"fallos": 0, "paginas_infr": 0}}
    matriz = [{"id": "TR-18", "referencia_wcag": "1.4.13 Contenido en Hover o Focus (AA)"},
              {"id": "TR-31", "referencia_wcag": "2.4.11 Apariencia de enfoque (mínimo) (AA)"}, {"id": "TR-1", "referencia_wcag": "1.1.1 Contenido no textual (A)"}]
    pares = criterios_repetidos([S, S], matriz)
    assert pares == [("TR-31 Apariencia de enfoque (mínimo)", 444, 22), ("TR-18 Contenido en Hover o Focus", 108, 18)]  # por elementos; páginas aparte
    assert grafico_barras(pares, "t") is not None
