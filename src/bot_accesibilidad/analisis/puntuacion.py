"""Puntaje de accesibilidad, esfuerzo de corrección y calificación en estrellas de un sitio."""
from dataclasses import replace

from bot_accesibilidad import config


def agregar_sitio(paginas, matriz):
    """paginas: lista de PaginaEvaluada. Devuelve (info por criterio, puntaje, esfuerzo, excluidos)."""
    info, num_p, den_p, num_e, den_e, excl = {}, 0.0, 0.0, 0.0, 0.0, []
    for m in matriz:
        rs = [(p.url, p.res[m["id"]]) for p in paginas]
        cat = m.get("categoria", "C")
        if cat == "A":  # solo con juicio humano: cuentan únicamente las páginas con infracción objetiva; «sin infracción» queda pendiente
            N = sum(r.resultado == "infraccion" for _, r in rs)
            A = 0
        else:
            N = sum(r.resultado in ("infraccion", "sin_infraccion") for _, r in rs)
            A = sum(r.resultado == "sin_infraccion" for _, r in rs)
        pendiente = cat == "A" and N == 0 and any(r.resultado == "sin_infraccion" for _, r in rs)
        hall = []
        for u, r in rs:
            for h in r.hallazgos:
                if h.tipo == "violacion":
                    hall.append(_con_url(h, u))
        info[m["id"]] = {"N": N, "A": A, "fallos": len(hall), "hallazgos": hall,
                         "sujeto": cat == "A" or any(r.sujeto for _, r in rs), "categoria": cat, "pendiente": pendiente,
                         "paginas_infr": sum(r.resultado == "infraccion" for _, r in rs),
                         "por_revisar": [_con_url(h, u) for u, r in rs for h in r.hallazgos if h.tipo == "incompleto"]}
        if N == 0:
            if pendiente:
                motivo = "pendiente_revision"
            elif any(r.resultado == "no_aplicable" for _, r in rs):
                motivo = "no_aplicable"
            elif all(r.fuente is None for _, r in rs):
                motivo = "sin_cobertura"  # ni axe-core ni un módulo propio produjeron resultado
            else:
                motivo = "no_evaluable"
            excl.append((m["id"], motivo))
            continue
        f = A / N
        num_p += m["puntaje"] * f; den_p += m["puntaje"]
        num_e += m["esfuerzo"] * (1 - f); den_e += m["esfuerzo"]
        info[m["id"]]["f"] = f
    if not den_p:
        return info, None, None, excl
    return info, 100 * num_p / den_p, 100 * num_e / den_e, excl


def _con_url(h, url):
    return replace(h, url=url)


def estrellas(puntaje, esfuerzo):
    """+1 estrella por cada 20 puntos de accesibilidad y -0,5 por cada 20 puntos de esfuerzo de corrección (mínimo 0)."""
    if puntaje is None:
        return None
    return max(0.0, min(5, int(puntaje // 20)) - 0.5 * int((esfuerzo or 0) // 20))


def cobertura(info, excluidos, matriz):
    """% del peso de los criterios que se pudo evaluar, frente al de los que fallaron o no tienen evaluación (no cuentan los no aplicables
    ni los pendientes de revisión humana). Un puntaje calculado con poca cobertura es solo referencial."""
    fallidos = {t for t, motivo in excluidos if motivo in ("no_evaluable", "sin_cobertura")}
    evaluado = sum(m["puntaje"] for m in matriz if "f" in info[m["id"]])
    perdido = sum(m["puntaje"] for m in matriz if m["id"] in fallidos)
    return 100 * evaluado / (evaluado + perdido) if evaluado + perdido else None


def cerrar_sitio(S, matriz):
    """Calcula puntaje, esfuerzo, estrellas, estado y los indicadores de portada de un sitio ya recorrido."""
    S.n_ok = len(S.paginas)
    S.info, S.puntaje, S.esfuerzo, S.excluidos = agregar_sitio(S.paginas, matriz)
    S.estrellas = estrellas(S.puntaje, S.esfuerzo)
    S.cobertura = cobertura(S.info, S.excluidos, matriz)
    baja = S.cobertura is not None and S.cobertura < config.COBERTURA_MIN
    S.estado = "no_evaluable" if S.n_ok == 0 else ("parcial" if S.parcial or baja else "evaluado")
    con_fallos = [(t, i["fallos"]) for t, i in S.info.items() if i["fallos"]]
    S.mas_repetido = max(con_fallos, key=lambda x: x[1])[0] if con_fallos else "-"
    graves = [m for m in matriz if S.info[m["id"]]["paginas_infr"]]
    S.mas_grave = max(graves, key=lambda m: m["puntaje"])["id"] if graves else "-"
