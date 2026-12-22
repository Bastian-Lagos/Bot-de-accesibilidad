"""Métricas de funcionamiento del bot: cálculo, almacenamiento en la base y exportación a CSV."""
import csv
import platform
from collections import Counter

from bot_accesibilidad import config

COLUMNAS_CSV = [
    "ambito", "nombre", "estado", "modo", "robots", "puntaje", "esfuerzo", "estrellas", "peso_evaluado_pct",
    "paginas_completadas", "paginas_omitidas", "paginas_error", "duracion_total_s", "pagina_mediana_s", "pagina_p95_s",
    "reintentos", "bloqueos", "separacion_min_s", "enlaces_filtrados", "subdominios_evaluados", "dominios_inexistentes",
    "criterios_evaluados", "criterios_no_aplicables", "criterios_sin_cobertura", "criterios_no_evaluables",
    "criterios_sujetos_revision", "errores_analisis", "capturas_intentadas", "capturas_exitosas"]


def percentil(valores, p):
    """Percentil por rango más cercano; None si no hay datos."""
    if not valores:
        return None
    v = sorted(valores)
    return v[min(len(v) - 1, max(0, int(round(p / 100 * len(v) + 0.4999)) - 1))]


def _fila_sitio(con, S, matriz, limitador):
    ms = [d for (d,) in con.execute("SELECT duracion_ms FROM pagina WHERE sitio_ejecucion_id=? AND estado='completada' "
                                    "AND duracion_ms IS NOT NULL", (S.sid,))]
    estados = Counter(e for (e,) in con.execute("SELECT estado FROM pagina WHERE sitio_ejecucion_id=?", (S.sid,)))
    motivos = Counter(m for _, m in S.excluidos)
    peso = sum(m["puntaje"] for m in matriz if "f" in S.info.get(m["id"], {}))
    capt = S.capt
    sep = limitador.separacion_min.get(S.base) if limitador else None
    med, p95 = percentil(ms, 50), percentil(ms, 95)
    return {
        "nombre": S.nombre, "estado": S.estado, "modo": S.modo, "robots": S.robots_detalle,
        "puntaje": None if S.puntaje is None else round(S.puntaje, 1),
        "esfuerzo": None if S.esfuerzo is None else round(S.esfuerzo, 1), "estrellas": S.estrellas, "peso_evaluado_pct": round(peso, 1),
        "paginas_completadas": estados.get("completada", 0), "paginas_omitidas": estados.get("omitida", 0),
        "paginas_error": estados.get("error", 0), "duracion_total_s": round(sum(ms) / 1000, 1),
        "pagina_mediana_s": None if med is None else round(med / 1000, 2), "pagina_p95_s": None if p95 is None else round(p95 / 1000, 2),
        "reintentos": S.reintentos, "bloqueos": S.bloqueos, "separacion_min_s": None if sep is None else round(sep, 2),
        "enlaces_filtrados": S.filtrados, "subdominios_evaluados": S.derivados_evaluados,
        "dominios_inexistentes": S.dominios_inexistentes,
        "criterios_evaluados": sum(1 for m in matriz if "f" in S.info.get(m["id"], {})),
        "criterios_no_aplicables": motivos.get("no_aplicable", 0), "criterios_sin_cobertura": motivos.get("sin_cobertura", 0),
        "criterios_no_evaluables": motivos.get("no_evaluable", 0),
        "criterios_sujetos_revision": sum(1 for i in S.info.values() if i.get("sujeto") and ("f" in i or i.get("pendiente"))),
        "errores_analisis": S.errores_analisis, "capturas_intentadas": capt.intentos if capt else 0,
        "capturas_exitosas": capt.exitos if capt else 0}


def registrar(con, eid, sitios, matriz, limitador, duracion_s, version_bot):
    """Calcula y guarda las métricas de la ejecución. Devuelve las filas por sitio (para el CSV)."""
    filas = []
    for S in sitios:
        f = _fila_sitio(con, S, matriz, limitador)
        filas.append(f)
        con.execute(
            "INSERT INTO metrica_sitio(ejecucion_id,sitio_ejecucion_id,nombre,estado,modo,robots,paginas_completadas,paginas_omitidas,"
            "paginas_error,duracion_total_s,pagina_mediana_s,pagina_p95_s,reintentos,bloqueos,separacion_min_s,enlaces_filtrados,"
            "subdominios_evaluados,dominios_inexistentes,criterios_evaluados,criterios_no_aplicables,criterios_sin_cobertura,"
            "criterios_no_evaluables,criterios_sujetos_revision,peso_evaluado,errores_analisis,capturas_intentadas,capturas_exitosas) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (eid, S.sid, f["nombre"], f["estado"], f["modo"], f["robots"], f["paginas_completadas"], f["paginas_omitidas"],
             f["paginas_error"], f["duracion_total_s"], f["pagina_mediana_s"], f["pagina_p95_s"], f["reintentos"], f["bloqueos"],
             f["separacion_min_s"], f["enlaces_filtrados"], f["subdominios_evaluados"], f["dominios_inexistentes"],
             f["criterios_evaluados"], f["criterios_no_aplicables"], f["criterios_sin_cobertura"], f["criterios_no_evaluables"],
             f["criterios_sujetos_revision"], f["peso_evaluado_pct"], f["errores_analisis"], f["capturas_intentadas"],
             f["capturas_exitosas"]))
    suma = lambda k: sum(f[k] or 0 for f in filas)  # noqa: E731
    estados = Counter(f["estado"] for f in filas)
    con.execute(
        "INSERT INTO metrica_ejecucion(ejecucion_id,duracion_s,sitios,sitios_evaluados,sitios_parciales,sitios_no_evaluables,"
        "paginas_completadas,paginas_omitidas,paginas_error,reintentos,errores_analisis,capturas_intentadas,capturas_exitosas,"
        "sistema_operativo,version_python,version_bot) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (eid, round(duracion_s, 1), len(filas), estados.get("evaluado", 0), estados.get("parcial", 0), estados.get("no_evaluable", 0),
         suma("paginas_completadas"), suma("paginas_omitidas"), suma("paginas_error"), suma("reintentos"), suma("errores_analisis"),
         suma("capturas_intentadas"), suma("capturas_exitosas"), platform.system(), platform.python_version(), version_bot))
    con.commit()
    return filas


def exportar_csv(ruta, filas, duracion_s):
    """CSV con una fila por sitio y una fila TOTAL (UTF-8 con BOM para que Excel respete las tildes)."""
    total = {c: None for c in COLUMNAS_CSV}
    total.update(ambito="TOTAL", nombre=f"{len(filas)} sitio(s)", duracion_total_s=round(duracion_s, 1))
    for k in ("paginas_completadas", "paginas_omitidas", "paginas_error", "reintentos", "bloqueos", "enlaces_filtrados",
              "subdominios_evaluados", "dominios_inexistentes", "errores_analisis", "capturas_intentadas", "capturas_exitosas"):
        total[k] = sum(f[k] or 0 for f in filas)
    with open(ruta, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNAS_CSV)
        w.writeheader()
        for f in filas:
            w.writerow({"ambito": "sitio", **f})
        w.writerow(total)
    return ruta
