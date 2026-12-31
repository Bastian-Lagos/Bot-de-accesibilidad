"""Métricas de FUNCIONAMIENTO del bot en una ejecución (no de los resultados de accesibilidad): cuánto tardó, dónde gastó el tiempo,
qué falló y si, en teoría, el bot trabajó con normalidad. El cálculo y las alertas se hacen siempre; guardarlas en la base y
en el Excel requiere el consentimiento de la persona usuaria (ver entorno.preferencias)."""
import json
import platform
from collections import Counter

from bot_accesibilidad import config

OK, AVISO, ALERTA = "OK", "AVISO", "ALERTA"

FASES = (("Navegación y carga", "nav_ms"), ("Espera de estabilidad de la página", "estab_ms"), ("axe-core", "axe_ms"),
         ("Módulos propios", "modulos_ms"), ("Ubicaciones y capturas", "otros_ms"))


def percentil(valores, p):
    """Percentil por rango más cercano; None si no hay datos."""
    if not valores:
        return None
    v = sorted(valores)
    return v[min(len(v) - 1, max(0, int(round(p / 100 * len(v) + 0.4999)) - 1))]


def _s(ms):
    return None if ms is None else round(ms / 1000, 2)


def calcular(sitios, duracion_s, trabajadores=1):
    """Resumen de funcionamiento a partir de la telemetría de los sitios. Devuelve un dict con 'ejecucion', 'sitios', 'paginas', 'modulos'."""
    paginas = [dict(p, sitio=S.nombre) for S in sitios for p in S.telemetria]
    hechas = [p for p in paginas if p["estado"] == "completada"]
    totales = [p["total_ms"] for p in hechas if p.get("total_ms") is not None]
    suma = lambda clave: sum(p.get(clave) or 0 for p in paginas)  # noqa: E731
    incidencias = Counter()
    for S in sitios:
        incidencias.update(getattr(S, "incidencias_tipo", {}))
    modulos = {}
    for S in sitios:
        for tr, (n, total, maximo, fallos) in S.modulos_t.items():
            m = modulos.setdefault(tr, [0, 0, 0, 0])
            m[0], m[1], m[2], m[3] = m[0] + n, m[1] + total, max(m[2], maximo), m[3] + fallos
    ejecucion = {
        "duracion_s": round(duracion_s, 1), "trabajadores": trabajadores, "sitios": len(sitios),
        "paginas_completadas": len(hechas), "paginas_omitidas": sum(p["estado"] == "omitida" for p in paginas),
        "paginas_error": sum(p["estado"] == "error" for p in paginas), "reintentos": sum(S.reintentos for S in sitios),
        "pagina_mediana_s": _s(percentil(totales, 50)), "pagina_p95_s": _s(percentil(totales, 95)), "pagina_max_s": _s(max(totales, default=None)),
        "paginas_por_minuto": round(len(hechas) / (duracion_s / 60), 2) if duracion_s > 0 else None,
        "espera_cortesia_s": round(sum(S.espera_limitador for S in sitios), 1), "espera_limite_tasa_s": round(sum(S.espera_total for S in sitios), 1),
        "tiempo_navegacion_s": round(suma("nav_ms") / 1000, 1), "tiempo_estabilidad_s": round(suma("estab_ms") / 1000, 1),
        "tiempo_axe_s": round(suma("axe_ms") / 1000, 1), "tiempo_modulos_s": round(suma("modulos_ms") / 1000, 1),
        "tiempo_capturas_s": round(suma("otros_ms") / 1000, 1), "incidencias": dict(incidencias),
        "sistema_operativo": platform.system(), "version_python": platform.python_version()}
    por_sitio = []
    for S in sitios:
        ps = [p for p in S.telemetria if p["estado"] == "completada"]
        ms = [p["total_ms"] for p in ps if p.get("total_ms") is not None]
        por_sitio.append({
            "sitio": S.nombre, "estado": S.estado, "modo": S.modo, "robots": S.robots_detalle, "paginas_completadas": len(ps),
            "paginas_omitidas": sum(p["estado"] == "omitida" for p in S.telemetria), "paginas_error": sum(p["estado"] == "error" for p in S.telemetria),
            "duracion_s": round(max(S.t_fin - S.t_inicio, 0), 1) if S.t_fin else None, "pagina_mediana_s": _s(percentil(ms, 50)),
            "pagina_max_s": _s(max(ms, default=None)), "espera_cortesia_s": round(S.espera_limitador, 1), "reintentos": S.reintentos,
            "bloqueos": S.bloqueos, "errores_analisis": S.errores_analisis, "subdominios_evaluados": S.derivados_evaluados,
            "enlaces_no_visitados": S.filtrados, "cobertura_pct": None if S.cobertura is None else round(S.cobertura, 1)})
    return {"ejecucion": ejecucion, "sitios": por_sitio, "paginas": paginas, "modulos": modulos}


def evaluar_salud(m):
    """[(estado, nombre, detalle)] con las comprobaciones de funcionamiento; sirve para saber, a grandes rasgos, si el bot trabajó bien."""
    e, paginas, hechas = m["ejecucion"], m["paginas"], [p for p in m["paginas"] if p["estado"] == "completada"]
    n_hechas, n_error = len(hechas), e["paginas_error"]
    res = []

    def comprobar(ok, nivel, nombre, bien, mal):
        res.append((OK if ok else nivel, nombre, bien if ok else mal))

    sin_axe = [p for p in hechas if p.get("axe_ok") is False]
    comprobar(not sin_axe, ALERTA, "axe-core", "funcionó en todas las páginas", f"falló en {len(sin_axe)} de {n_hechas} páginas (sus criterios quedan no evaluables)")
    con_fallas = [p for p in hechas if p.get("modulos_fallidos")]
    frac = len(con_fallas) / n_hechas if n_hechas else 0
    comprobar(not con_fallas, ALERTA if frac >= 0.25 else AVISO, "módulos propios",
              "ningún módulo falló", f"fallaron módulos en {len(con_fallas)} de {n_hechas} páginas ({100 * frac:.0f} %)")
    cortadas = [p for p in hechas if p.get("cortada")]
    comprobar(not cortadas, AVISO, "tiempo por página", "ninguna página superó el límite de análisis",
              f"{len(cortadas)} página(s) se cortaron por tiempo o a pedido del usuario (criterios pendientes quedaron no evaluables)")
    intentos = n_hechas + n_error
    comprobar(not intentos or n_error / intentos <= 0.3, ALERTA, "páginas con error", "proporción normal de páginas con error",
              f"{n_error} de {intentos} páginas terminaron en error ({100 * n_error / max(intentos, 1):.0f} %)")
    med = e["pagina_mediana_s"]
    lentas = [p for p in hechas if p.get("total_ms") and med and p["total_ms"] / 1000 > max(60, 3 * med)]
    comprobar(not lentas, AVISO, "páginas lentas", "sin páginas atípicamente lentas",
              f"{len(lentas)} página(s) tardaron más de {max(60, 3 * med):.0f} s (más de 3 veces la mediana): " + "; ".join(p["url"] for p in lentas[:3]))
    grandes = [p for p in hechas if (p.get("elementos_dom") or 0) > 20000]
    comprobar(not grandes, AVISO, "tamaño de las páginas", "ninguna página de tamaño extremo",
              f"{len(grandes)} página(s) con más de 20 000 elementos: el análisis es lento y puede quedar incompleto")
    comprobar(e["reintentos"] <= max(2, n_hechas), AVISO, "reintentos", "pocos reintentos", f"{e['reintentos']} reintentos para {n_hechas} páginas")
    raros = [s for s in m["sitios"] if s["estado"] in ("parcial", "no_evaluable")]
    comprobar(not raros, AVISO, "sitios completos", "todos los sitios se evaluaron completos",
              f"{len(raros)} sitio(s) parcial(es) o no evaluable(s): " + ", ".join(s["sitio"] for s in raros[:5]))
    bajos = [s for s in m["sitios"] if s["cobertura_pct"] is not None and s["cobertura_pct"] < config.COBERTURA_MIN]
    comprobar(not bajos, AVISO, "cobertura del análisis", "cobertura suficiente en todos los sitios",
              f"cobertura inferior al {config.COBERTURA_MIN} % en {len(bajos)} sitio(s)")
    inc = e["incidencias"]
    for tipo, texto in (("limite_tiempo", "se agotó el tiempo máximo por sitio"), ("limite_tasa", "el sitio pidió esperar (HTTP 429/503)"),
                        ("bloqueo", "el sitio bloqueó o exigió autenticación (HTTP 401/403)")):
        comprobar(not inc.get(tipo), AVISO, tipo.replace("_", " "), "sin incidencias", f"{inc.get(tipo, 0)} vez/veces: {texto}")
    nat = sum(p.get("nativos_restaurados") or 0 for p in hechas)
    res.append((OK if not nat else "INFO", "funciones nativas", "ninguna página las alteró" if not nat else f"{nat} función(es) nativas reemplazadas por la página se restauraron"))
    if e["duracion_s"] and e["espera_cortesia_s"] / max(e["duracion_s"], 1) > 0.5:
        res.append(("INFO", "ritmo de cortesía", f"el {100 * e['espera_cortesia_s'] / e['duracion_s']:.0f} % del tiempo fue espera deliberada entre páginas del mismo sitio (normal)"))
    return res


def estado_general(salud):
    estados = {s for s, *_ in salud}
    return ALERTA if ALERTA in estados else (AVISO if AVISO in estados else OK)


def registrar(con, eid, m, salud, version_bot):
    """Guarda las métricas en la base (solo con consentimiento)."""
    e = m["ejecucion"]
    con.execute(
        "INSERT INTO funcionamiento_ejecucion(ejecucion_id,duracion_s,trabajadores,sitios,paginas_completadas,paginas_omitidas,paginas_error,"
        "reintentos,pagina_mediana_s,pagina_p95_s,pagina_max_s,paginas_por_minuto,espera_cortesia_s,espera_limite_tasa_s,tiempo_navegacion_s,"
        "tiempo_estabilidad_s,tiempo_axe_s,tiempo_modulos_s,tiempo_capturas_s,incidencias,estado_general,alertas,sistema_operativo,"
        "version_python,version_bot,version_axe) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (eid, e["duracion_s"], e["trabajadores"], e["sitios"], e["paginas_completadas"], e["paginas_omitidas"], e["paginas_error"], e["reintentos"],
         e["pagina_mediana_s"], e["pagina_p95_s"], e["pagina_max_s"], e["paginas_por_minuto"], e["espera_cortesia_s"], e["espera_limite_tasa_s"],
         e["tiempo_navegacion_s"], e["tiempo_estabilidad_s"], e["tiempo_axe_s"], e["tiempo_modulos_s"], e["tiempo_capturas_s"],
         json.dumps(e["incidencias"]), estado_general(salud), json.dumps([list(s) for s in salud if s[0] != OK], ensure_ascii=False),
         e["sistema_operativo"], e["version_python"], version_bot, config.AXE_VERSION))
    for p in m["paginas"]:
        con.execute(
            "INSERT INTO funcionamiento_pagina(ejecucion_id,sitio,url,estado,motivo,codigo_http,intentos,total_ms,espera_ms,navegacion_ms,"
            "estabilidad_ms,axe_ms,modulos_ms,capturas_ms,elementos_dom,enlaces,axe_ok,modulos_fallidos,modulos_omitidos,cortada,"
            "nativos_restaurados) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (eid, p["sitio"], p["url"], p["estado"], p.get("motivo"), p.get("http"), p.get("intentos"), p.get("total_ms"), p.get("espera_ms"),
             p.get("nav_ms"), p.get("estab_ms"), p.get("axe_ms"), p.get("modulos_ms"), p.get("otros_ms"), p.get("elementos_dom"), p.get("enlaces"),
             None if p.get("axe_ok") is None else int(p["axe_ok"]), p.get("modulos_fallidos"), p.get("modulos_omitidos"),
             None if p.get("cortada") is None else int(p["cortada"]), p.get("nativos_restaurados")))
    for tr, (n, total, maximo, fallos) in m["modulos"].items():
        con.execute("INSERT INTO funcionamiento_modulo(ejecucion_id,tr_id,ejecuciones,total_ms,max_ms,fallos) VALUES(?,?,?,?,?,?)",
                    (eid, tr, n, total, maximo, fallos))
    con.commit()


def exportar_xlsx(ruta, m, salud, fecha_texto, version_bot):
    """Libro de Excel con el resumen, la salud, los sitios, las páginas y los módulos. Solo se escribe con consentimiento."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    AZUL, VERDE, AMBAR, ROJO = "1F3864", "C6EFCE", "FFEB9C", "FFC7CE"
    wb, e = Workbook(), m["ejecucion"]

    def hoja(nombre, cabecera, filas, anchos=None, primera=False):
        ws = wb.active if primera else wb.create_sheet()
        ws.title = nombre
        ws.append(cabecera)
        for c in ws[1]:
            c.font, c.fill, c.alignment = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor=AZUL), Alignment(wrap_text=True, vertical="center")
        for f in filas:
            ws.append(list(f))
        for i, ancho in enumerate(anchos or [18] * len(cabecera), 1):
            ws.column_dimensions[get_column_letter(i)].width = ancho
        for fila in ws.iter_rows(min_row=2):
            for c in fila:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        return ws

    resumen = [
        ("Fecha de la ejecución", fecha_texto, "Inicio de la ejecución."), ("Versión del bot", version_bot, ""),
        ("Duración total (s)", e["duracion_s"], "Tiempo real de reloj de toda la ejecución."), ("Trabajadores en paralelo", e["trabajadores"], "Sitios evaluados a la vez."),
        ("Sitios", e["sitios"], ""), ("Páginas evaluadas", e["paginas_completadas"], ""), ("Páginas omitidas", e["paginas_omitidas"], "robots.txt, descargas, bloqueos, duplicadas, etc."),
        ("Páginas con error", e["paginas_error"], ""), ("Reintentos", e["reintentos"], ""),
        ("Páginas por minuto", e["paginas_por_minuto"], "Velocidad efectiva del bot."),
        ("Tiempo mediano por página (s)", e["pagina_mediana_s"], "Incluye la espera de cortesía."), ("Tiempo p95 por página (s)", e["pagina_p95_s"], "El 95 % de las páginas tardó esto o menos."),
        ("Página más lenta (s)", e["pagina_max_s"], ""),
        ("Espera de cortesía (s)", e["espera_cortesia_s"], "Pausa deliberada entre páginas de un mismo sitio."),
        ("Espera por límite de tasa (s)", e["espera_limite_tasa_s"], "El sitio pidió esperar (HTTP 429/503)."),
        ("Suma: navegación y carga (s)", e["tiempo_navegacion_s"], "Suma de todas las páginas."), ("Suma: espera de estabilidad (s)", e["tiempo_estabilidad_s"], ""),
        ("Suma: axe-core (s)", e["tiempo_axe_s"], ""), ("Suma: módulos propios (s)", e["tiempo_modulos_s"], ""), ("Suma: ubicaciones y capturas (s)", e["tiempo_capturas_s"], ""),
        ("Sistema operativo / Python", f"{e['sistema_operativo']} / {e['version_python']}", "")]
    ws = hoja("Resumen", ["Métrica", "Valor", "Qué significa"], resumen, [34, 22, 70], primera=True)
    ws.insert_rows(1)
    ws["A1"], ws["B1"] = "Estado general del funcionamiento", estado_general(salud)
    ws["A1"].font = ws["B1"].font = Font(bold=True)
    ws["B1"].fill = PatternFill("solid", fgColor={OK: VERDE, AVISO: AMBAR, ALERTA: ROJO}[estado_general(salud)])
    ws.freeze_panes = "A3"
    ws_s = hoja("Salud", ["Estado", "Comprobación", "Detalle"], salud, [12, 28, 100])
    for fila in ws_s.iter_rows(min_row=2, max_col=1):
        fila[0].fill = PatternFill("solid", fgColor={OK: VERDE, AVISO: AMBAR, ALERTA: ROJO}.get(fila[0].value, "DDEBF7"))
    cab_s = ["Sitio", "Estado", "Modo", "robots.txt", "Págs. evaluadas", "Págs. omitidas", "Págs. con error", "Duración (s)", "Mediana por página (s)",
             "Página más lenta (s)", "Espera de cortesía (s)", "Reintentos", "Bloqueos", "Errores de análisis", "Subdominios evaluados", "Enlaces no visitados", "Cobertura (%)"]
    hoja("Sitios", cab_s, [[s[k] for k in ("sitio", "estado", "modo", "robots", "paginas_completadas", "paginas_omitidas", "paginas_error", "duracion_s",
                                           "pagina_mediana_s", "pagina_max_s", "espera_cortesia_s", "reintentos", "bloqueos", "errores_analisis",
                                           "subdominios_evaluados", "enlaces_no_visitados", "cobertura_pct")] for s in m["sitios"]],
         [24, 13, 13, 34] + [13] * 13)
    cab_p = ["Sitio", "Dirección", "Estado", "Motivo", "HTTP", "Intentos", "Total (ms)", "Espera (ms)", "Navegación (ms)", "Estabilidad (ms)", "axe-core (ms)",
             "Módulos (ms)", "Ubicaciones y capturas (ms)", "Elementos DOM", "Enlaces", "axe-core correcto", "Módulos fallidos", "Módulos omitidos", "Cortada", "Funciones nativas restauradas"]
    hoja("Páginas", cab_p, [[p["sitio"], p["url"], p["estado"], p.get("motivo"), p.get("http"), p.get("intentos"), p.get("total_ms"), p.get("espera_ms"),
                              p.get("nav_ms"), p.get("estab_ms"), p.get("axe_ms"), p.get("modulos_ms"), p.get("otros_ms"), p.get("elementos_dom"), p.get("enlaces"),
                              {True: "sí", False: "no", None: ""}[p.get("axe_ok")], p.get("modulos_fallidos"), p.get("modulos_omitidos"),
                              {True: "sí", False: "no", None: ""}[p.get("cortada")], p.get("nativos_restaurados")] for p in m["paginas"]],
         [20, 52, 12, 30] + [12] * 16)
    hoja("Módulos", ["Criterio", "Veces ejecutado", "Tiempo total (ms)", "Tiempo medio (ms)", "Tiempo máximo (ms)", "Fallos"],
         [[tr, n, t, round(t / n) if n else 0, mx, f] for tr, (n, t, mx, f) in sorted(m["modulos"].items(), key=lambda x: -x[1][1])], [14, 16, 18, 18, 18, 10])
    wb.save(ruta)
    return ruta
