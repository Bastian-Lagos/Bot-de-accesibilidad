"""Guía de revisión manual: datos, recálculo, hoja de cálculo (fórmulas contra Python), PDF accesible, comando y base de datos."""
import csv
import shutil
import subprocess
from pathlib import Path

import pytest
from openpyxl import load_workbook

from bot_accesibilidad import cli, config
from bot_accesibilidad.analisis import matriz as matriz_mod, puntuacion
from bot_accesibilidad.db import conexion
from bot_accesibilidad.modelos import Hallazgo, PaginaEvaluada, ResultadoCriterio, Sitio
from bot_accesibilidad.reportes.revision import datos, generar, recalculo, xlsx

MATRIZ, _ = matriz_mod.cargar_matriz(config.RUTA_MATRIZ)


def _pagina(url, ver_video=True):
    res = {m["id"]: ResultadoCriterio("sin_infraccion", False, "modulo", []) for m in MATRIZ}
    res["TR-1"] = ResultadoCriterio("infraccion", False, "axe", [Hallazgo("violacion", "image-alt", "x", "img", "<img>", "critical")])
    if ver_video:
        res["TR-3"] = ResultadoCriterio("sin_infraccion", True, "modulo", [
            Hallazgo("incompleto", "r", "Video con una pista de subtítulos declarada en «es»", "video", "<video>", "minor", ubicacion="Sección «Noticias»")])
    res["TR-12"] = ResultadoCriterio("sin_infraccion", True, "modulo", [])  # sujeto a revisión sin candidato → fila genérica
    for m in MATRIZ:  # los demás criterios de juicio humano no aplican en esta página de prueba
        if m["categoria"] == "A" and m["id"] != "TR-3":
            res[m["id"]] = ResultadoCriterio("no_aplicable", False, "modulo", [])
    return PaginaEvaluada(url, res)


@pytest.fixture
def sitio():
    S = Sitio(nombre="Sitio demo", url="https://a.cl", base="a.cl")
    S.sid = 1
    S.paginas = [_pagina("https://a.cl/"), _pagina("https://a.cl/b"), _pagina("https://a.cl/c", ver_video=False)]
    puntuacion.cerrar_sitio(S, MATRIZ)
    return S


def _modelo(d):
    S = d.sitio
    return recalculo.Modelo(
        [(m["id"], m["puntaje"], m["esfuerzo"], S.info[m["id"]]["N"], S.info[m["id"]]["A"], m["categoria"]) for m in MATRIZ],
        {i.id: i.tr for i in d.items}, [(i.id, datos.clave_pagina(n, i.tr)) for i in d.items for n in i.paginas],
        {datos.clave_pagina(n, tr): (tr, e) for (n, tr), e in d.estados.items()})


def test_los_items_se_agrupan_y_los_criterios_sin_candidato_tienen_fila_generica(sitio):
    d = datos.construir(sitio, MATRIZ)
    assert set(d.por_tr) == {"TR-3", "TR-12"}  # TR-2/5 son no aplicables; TR-1 es una infracción objetiva (informe principal)
    tr3, tr12 = d.por_tr["TR-3"], d.por_tr["TR-12"]
    assert len(tr3) == 1 and tr3[0].paginas == [1, 2] and not tr3[0].genericas  # mismo hallazgo en dos páginas = una fila
    assert len(tr12) == 1 and tr12[0].genericas and tr12[0].paginas == [1, 2, 3]


def test_se_limita_el_numero_de_filas_por_criterio(sitio):
    hs = [Hallazgo("incompleto", "r", f"señal {i}", f"#e{i}", "<x>", "minor") for i in range(40)]
    sitio.paginas[0].res["TR-3"] = ResultadoCriterio("sin_infraccion", True, "modulo", hs)
    puntuacion.cerrar_sitio(sitio, MATRIZ)
    d = datos.construir(sitio, MATRIZ)
    assert len(d.por_tr["TR-3"]) == datos.MAX_FILAS_POR_CRITERIO and d.recortados["TR-3"] > 0
    assert "Otros" in d.por_tr["TR-3"][-1].senal


def test_sin_veredictos_el_recalculo_reproduce_el_puntaje_original(sitio):
    r = recalculo.calcular(_modelo(datos.construir(sitio, MATRIZ)))
    assert r.puntaje == pytest.approx(sitio.puntaje) and r.esfuerzo == pytest.approx(sitio.esfuerzo) and r.estrellas == sitio.estrellas


def test_no_cumple_baja_el_puntaje_y_no_aplica_lo_excluye(sitio):
    d = datos.construir(sitio, MATRIZ)
    m = _modelo(d)
    ids = {i.tr: i.id for i in d.items}
    r = recalculo.calcular(m, {ids["TR-12"]: ("No cumple", "")})  # fila genérica: las 3 páginas pasan a infracción
    assert r.puntaje < sitio.puntaje and r.esfuerzo > sitio.esfuerzo and len(r.cambios) == 3
    r2 = recalculo.calcular(m, {ids["TR-12"]: ("No aplica", "No aplica")})
    # el criterio sale del cálculo (su peso deja de contar), por lo que el puntaje se redistribuye sin bajar por una infracción
    assert len(r2.cambios) == 3 and all(c[2] == "no_aplicable" for c in r2.cambios) and r2.puntaje > r.puntaje
    r3 = recalculo.calcular(m, {ids["TR-12"]: ("No cumple", "Cumple")})  # desacuerdo: no se aplica
    assert r3.puntaje == pytest.approx(sitio.puntaje) and r3.desacuerdos == 1 and r3.revisados == 0
    r4 = recalculo.calcular(m, {ids["TR-12"]: ("Cumple", ""), ids["TR-3"]: ("No se pudo verificar", "")})
    assert r4.puntaje == pytest.approx(sitio.puntaje) and r4.revisados == 2 and not r4.cambios


def _llenar(ruta, veredictos):
    wb = load_workbook(ruta)
    ws = wb["Revisión"]
    for fila in ws.iter_rows(min_row=2):
        if fila[0].value in veredictos:
            fila[8].value, fila[10].value = veredictos[fila[0].value]
    wb["Resumen"]["B3"], wb["Resumen"]["B4"] = "ana", "beto"
    wb.save(ruta)


@pytest.mark.skipif(not shutil.which("soffice"), reason="LibreOffice no está instalado")
def test_las_formulas_de_la_hoja_dan_lo_mismo_que_el_recalculo_en_python(sitio, tmp_path):
    d = datos.construir(sitio, MATRIZ)
    ruta = xlsx.crear(tmp_path / "rev.xlsx", d, MATRIZ, "20260101_000000")
    ids = {i.tr: i.id for i in d.items}
    ver = {ids["TR-12"]: ("No cumple", "No cumple"), ids["TR-3"]: ("No aplica", "Cumple")}
    _llenar(ruta, ver)
    salida = tmp_path / "calc"
    subprocess.run(["soffice", "--headless", "--convert-to", "xlsx", "--outdir", str(salida), str(ruta)], check=True, capture_output=True, timeout=180)
    wm = load_workbook(salida / "rev.xlsx", data_only=True)["Resumen"]
    esperado = recalculo.calcular(_modelo(d), ver)
    assert wm["C7"].value == pytest.approx(esperado.puntaje) and wm["C8"].value == pytest.approx(esperado.esfuerzo)
    assert wm["C9"].value == esperado.estrellas and wm["B7"].value == pytest.approx(sitio.puntaje, abs=1e-3)
    assert (wm["B12"].value, wm["B13"].value, wm["B14"].value) == (esperado.revisados, esperado.desacuerdos, esperado.pendientes)
    assert wm["C7"].value < wm["B7"].value


def test_leer_valida_el_archivo_y_detecta_veredictos_invalidos(sitio, tmp_path):
    d = datos.construir(sitio, MATRIZ)
    ruta = xlsx.crear(tmp_path / "rev.xlsx", d, MATRIZ, "f")
    meta, modelo, ver, obs, apodos = xlsx.leer(ruta)
    assert meta["sitio_ejecucion_id"] == 1 and len(modelo.items) == 2 and apodos == ("", "")
    _llenar(ruta, {"R-001": ("Quizás", "")})
    with pytest.raises(xlsx.ErrorHoja, match="Veredicto no válido"):
        xlsx.leer(ruta)
    otro = tmp_path / "otro.xlsx"
    load_workbook(ruta).save(otro)
    wb = load_workbook(otro); del wb["Datos"]; wb.save(otro)
    with pytest.raises(xlsx.ErrorHoja, match="faltan las hojas"):
        xlsx.leer(otro)


def test_el_pdf_es_accesible_y_se_genera_siempre_aunque_no_haya_elementos(sitio, tmp_path):
    rutas = generar.generar([sitio], MATRIZ, tmp_path, "20260101_000000")
    pdf = next(r for r in rutas if r.suffix == ".pdf")
    assert any(r.suffix == ".xlsx" for r in rutas)
    import pypdf  # se lee con pypdf (sin programas externos como pdfinfo o pdftotext) para que la prueba funcione igual en Windows, Linux y Mac
    lector = pypdf.PdfReader(str(pdf))
    raiz = lector.trailer["/Root"]
    assert bool(raiz.get("/MarkInfo", {}).get("/Marked"))  # PDF etiquetado (equivale a «Tagged: yes» de pdfinfo)
    assert raiz.get("/Lang") == "es" and "/StructTreeRoot" in raiz
    assert "Manual de la revisión manual" in (lector.metadata.title or "")
    texto = " ".join(" ".join(pagina.extract_text() or "" for pagina in lector.pages).split())
    assert "Recorrido por la hoja de cálculo" in texto and "Cómo se recalcula el puntaje" in texto and "Qué debe verificar en cada criterio" in texto
    # un sitio sin nada que revisar también recibe la guía (obligatoria), pero sin hoja de cálculo
    S2 = Sitio(nombre="Limpio", url="https://b.cl", base="b.cl"); S2.sid = 2
    res = {m["id"]: ResultadoCriterio("no_aplicable" if m["categoria"] == "A" else "sin_infraccion", False, "axe", []) for m in MATRIZ}
    S2.paginas = [PaginaEvaluada("https://b.cl/", res)]
    puntuacion.cerrar_sitio(S2, MATRIZ)
    r2 = generar.generar([S2], MATRIZ, tmp_path / "otro", "x")
    assert [r.suffix for r in r2] == [".pdf"]


def test_todo_criterio_evaluable_tiene_procedimiento_y_explicacion():
    proc = matriz_mod.cargar_procedimientos(config.RUTA_PROCEDIMIENTOS)
    expl = matriz_mod.cargar_explicaciones(config.RUTA_EXPLICACIONES)
    assert set(expl) <= set(proc)
    assert all(p["pasos"] and p["cumple"] and p["no_cumple"] and p["no_aplica"] for p in proc.values())
    assert matriz_mod.cargar_herramientas(config.RUTA_HERRAMIENTAS)


def _bd_con_sitio(ruta):
    con = conexion.inicializar(ruta)
    con.execute("INSERT INTO ejecucion(fecha_inicio,estado,version_bot,version_axe,parametros,hash_matriz) VALUES('x','completada','v','a','p','h')")
    con.execute("INSERT INTO sitio_ejecucion(ejecucion_id,nombre,dominio_base,estado,modo) VALUES(1,'Sitio demo','a.cl','evaluado','normal')")
    con.commit()
    con.close()


def test_comando_revisar_compara_guarda_y_no_pide_datos_personales(sitio, tmp_path, capsys):
    carpeta = tmp_path / "salida" / "Reporte" / "revision_manual"
    carpeta.mkdir(parents=True)
    d = datos.construir(sitio, MATRIZ)
    ruta = xlsx.crear(carpeta / "rev.xlsx", d, MATRIZ, "f")
    bd = tmp_path / "salida" / "resultados.sqlite"
    _bd_con_sitio(bd)
    _llenar(ruta, {"R-002": ("No cumple", "No cumple")})
    assert cli.main(["revisar", str(ruta)]) == 0
    texto = capsys.readouterr().out
    assert "Puntaje de accesibilidad:" in texto and "→" in texto and "registrada en la base de datos" in texto
    con = conexion.inicializar(bd)
    fila = con.execute("SELECT revisor1,revisor2,items,revisados,puntaje_original,puntaje_revisado FROM revision_sitio").fetchone()
    assert fila[:4] == ("ana", "beto", 2, 1) and fila[5] < fila[4]
    assert con.execute("SELECT COUNT(*) FROM revision_veredicto").fetchone()[0] == 2
    filas = list(csv.reader(open(carpeta / "comparacion_rev.csv", encoding="utf-8")))
    assert filas[0] == ["indicador", "original", "con_revision"] and filas[1][0] == "puntaje"


def test_comando_revisar_rechaza_hojas_alteradas(sitio, tmp_path, capsys):
    ruta = xlsx.crear(tmp_path / "rev.xlsx", datos.construir(sitio, MATRIZ), MATRIZ, "f")
    wb = load_workbook(ruta); wb["Criterios"]["C2"] = 99; wb.save(ruta)
    assert cli.main(["revisar", str(ruta)]) == 1
    assert "no coinciden" in capsys.readouterr().out


# ------------------------------------------------------------------ categorías
def test_las_categorias_cubren_los_60_criterios_y_los_evaluables_tienen_que_verificar():
    cats = matriz_mod.cargar_categorias(config.RUTA_CATEGORIAS)
    assert set(cats) == {m["id"] for m in MATRIZ} and set(cats.values()) == {"A", "B", "C"}
    expl = matriz_mod.cargar_explicaciones(config.RUTA_EXPLICACIONES)
    faltan = [t for t, e in expl.items() if cats[t] in ("A", "B") and not e[3]]
    assert not faltan, faltan


def test_categoria_a_pendiente_queda_fuera_del_puntaje_y_las_infracciones_si_cuentan(sitio):
    assert "TR-3" in dict(sitio.excluidos) and dict(sitio.excluidos)["TR-3"] == "pendiente_revision"
    assert sitio.info["TR-3"]["pendiente"] and "f" not in sitio.info["TR-3"]
    sitio.paginas[0].res["TR-3"] = ResultadoCriterio("infraccion", True, "axe", [Hallazgo("violacion", "video-caption", "x", "v", "<video>", "critical")])
    antes = sitio.puntaje
    puntuacion.cerrar_sitio(sitio, MATRIZ)
    assert sitio.info["TR-3"]["N"] == 1 and sitio.info["TR-3"]["A"] == 0 and sitio.info["TR-3"]["f"] == 0 and sitio.puntaje < antes


def test_una_revision_nunca_aumenta_el_puntaje(sitio):
    """Cualquier combinación de veredictos mantiene o reduce el puntaje (y mantiene o aumenta el esfuerzo)."""
    import random
    d = datos.construir(sitio, MATRIZ)
    m = _modelo(d)
    ids = [i.id for i in d.items]
    azar = random.Random(7)
    for _ in range(400):
        r = recalculo.calcular(m, {i: (azar.choice(datos.VEREDICTOS + ("",)), azar.choice(datos.VEREDICTOS + ("",))) for i in ids})
        assert r.puntaje <= sitio.puntaje + 1e-9 and r.esfuerzo >= sitio.esfuerzo - 1e-9


def test_el_titulo_del_criterio_indica_cuanto_cubre_la_evaluacion_automatica():
    from bot_accesibilidad.reportes.componentes import titulo_criterio
    por = {m["id"]: m for m in MATRIZ}
    assert titulo_criterio(por["TR-13"]).endswith("· Automático")
    assert titulo_criterio(por["TR-1"]).endswith("· Parcial (Se recomienda revisión)")
    assert titulo_criterio(por["TR-3"]).endswith("· Requiere revisión (ver Manual de revisión)")
    assert titulo_criterio(por["TR-1"]).startswith("TR-1 · WCAG 1.1.1 Contenido no textual (A)")
