"""Reporte PDF de un sitio: Portada, Criterios fallidos, Criterios sujetos a revisión y Cierre."""
from pathlib import Path

from reportlab.lib.units import cm
from reportlab.platypus import Image, PageBreak, Spacer

from bot_accesibilidad import config
from bot_accesibilidad.reportes.componentes import (COLOR_ESTADO, ALCANCE, fecha_legible, grafico_barras, AVISO_SUBJETIVO, Marcador, Plantilla, celda_multilinea,
                                                      alcance, estrellas_imagen, explicacion, p, referencias, tabla, titulo_criterio)

GRUPOS_EXCLUSION = [
    ("no_aplicable", "No aplicables (las páginas evaluadas no tienen elementos a los que el criterio aplique)"),
    ("pendiente_revision", "Pendientes de revisión humana: el bot no puede declarar que cumplen, por lo que no cuentan en el puntaje hasta tener "
                           "un veredicto (ver Manual de revisión)"),
    ("sin_cobertura", "Sin evaluación automática disponible en esta versión del bot (requieren módulo propio o revisión manual)"),
    ("no_evaluable", "No evaluables (la evaluación falló en las páginas analizadas)"),
]


def titulo_corto(m, largo=30):
    """Nombre del criterio sin el número de WCAG ni el nivel («1.4.3 Contraste (mínimo) (AA)» -> «Contraste (mínimo)»), con «...» si pasa de `largo`."""
    nombre = m["referencia_wcag"].split(None, 1)[-1]
    nombre = nombre[:nombre.rfind(" (")] if nombre.endswith(("(A)", "(AA)", "(AAA)")) and " (" in nombre else nombre
    return nombre if len(nombre) <= largo else nombre[:largo - 3].rstrip() + "..."


def criterios_repetidos(sitios, matriz, n=6):
    """[(«TR-12 Contraste (mínimo)», elementos afectados, páginas con infracción)] de los criterios con más elementos afectados sumando
    los sitios dados. El orden y la barra son por elementos; las páginas se informan aparte, junto a la barra."""
    por_id, total, paginas = {m["id"]: m for m in matriz}, {}, {}
    for S in sitios:
        for t, i in (S.info or {}).items():
            if i["fallos"]:
                total[t] = total.get(t, 0) + i["fallos"]
                paginas[t] = paginas.get(t, 0) + i["paginas_infr"]
    orden = sorted(total, key=lambda t: (-total[t], t))[:n]
    return [(f"{t} {titulo_corto(por_id[t])}", total[t], paginas[t]) for t in orden]


def _lista_ids(ids, por_id):
    return p("; ".join(f"{t} ({por_id[t]['referencia_wcag']})" for t in ids), "Pequena")


def _bloque_criterios(S, por_id):
    """Listas de la portada: criterios excluidos (por tipo de exclusión) y criterios sin infracciones."""
    el = [p("Criterios excluidos del puntaje", "Heading3")]
    hay = False
    for clave, titulo in GRUPOS_EXCLUSION:
        ids = [t for t, motivo in S.excluidos if motivo == clave]
        if ids:
            hay = True
            el += [p(f"{titulo} — {len(ids)}", "Heading5"), _lista_ids(ids, por_id)]
    if not hay:
        el.append(p("Ninguno: se evaluaron todos los criterios."))
    completos = [t for t, i in S.info.items() if "f" in i and not i["paginas_infr"] and not i["sujeto"]]
    el += [p("Criterios que cumplen (sin infracciones detectadas)", "Heading3"),
           _lista_ids(completos, por_id) if completos else p("Ninguno.")]
    parciales = [t for t, i in S.info.items() if "f" in i and not i["paginas_infr"] and i["sujeto"]]
    el += [p("Criterios que cumplen solo en lo evaluado: se recomienda una revisión manual para confirmarlos", "Heading3")]
    el += ([p(f"{t} ({por_id[t]['referencia_wcag']}): {alcance(t)}", "Pequena") for t in parciales] if parciales else [p("Ninguno.")])
    return el


def _portada_no_evaluable(S, nivel):
    el = [Marcador(f"{S.sid}_portada", "Portada", nivel),
          p(f"Reporte de accesibilidad: {S.nombre}", "Title"), p(f"Dirección inicial: {S.url}"),
          p(f"Sitio sin puntaje. Estado: {S.estado}. Motivo: {S.motivo or '-'}"), Spacer(1, 6),
          p("Qué intentó el bot", "Heading3"), p(S.detalle_inicio or "Sin información adicional."),
          p("Qué significa", "Heading3"),
          p("El bot no pudo evaluar este sitio. Se identifica de forma transparente y no elude bloqueos, autenticaciones "
            "ni desafíos de verificación, por lo que si el sitio rechaza o restringe su acceso queda sin evaluar. "
            "Se recomienda evaluarlo manualmente o solicitar a la institución que permita la identificación del bot.")]
    if S.omitidas:
        el += [p("Direcciones no evaluadas", "Heading3")] + [p(f"• {u}: {m}") for u, m in S.omitidas[:30]]
    return el + [Spacer(1, 8), p(ALCANCE, "Italic")]


def _donde(h):
    """Texto de la columna «Dónde está»: ubicación para no técnicos y, si existe, la medición que permite verificar el hallazgo."""
    texto = h.ubicacion or "No determinada"
    return f"{texto}\nMedición: {h.detalle}" if h.detalle else texto


def _revision(m, i):
    """Bloque de un criterio sujeto a revisión: qué no verifica el bot y los elementos concretos que conviene mirar."""
    el = [p(titulo_criterio(m), "Heading4"),
          p(f"Qué no verifica la evaluación automática: {alcance(m['id'])}", "Pequena"), referencias(m)]
    if i["por_revisar"]:
        filas = [["Página", "Dónde está", "Elemento (HTML)"]] + [
            [h.url, celda_multilinea(_donde(h)), (h.fragmento or "")[:200]] for h in i["por_revisar"][:10]]
        el += [Spacer(1, 3), p("Elementos a revisar:", "Pequena"), tabla(filas, [5.2 * cm, 6.0 * cm, 5.3 * cm])]
        if len(i["por_revisar"]) > 10:
            el.append(p(f"... y {len(i['por_revisar']) - 10} más en la base de datos.", "Pequena"))
    else:
        el.append(p("El bot no señaló elementos concretos; confirme el criterio directamente en la página.", "Pequena"))
    return el + [Spacer(1, 6)]


def _criterio(m, i, S):
    el = [p(titulo_criterio(m), "Heading4"), p(m["exigencia"]),
          *([explicacion(m["id"])] if explicacion(m["id"]) else []),
          p((f"Cumplimiento: {100 * i['f']:.0f} % ({i['A']} de {i['N']} páginas sin infracción). " if i["categoria"] != "A" else
             f"Criterio de revisión humana: cuenta solo en las {i['N']} página(s) con infracción detectada; el resto está pendiente de revisión. ")
            + f"Hallazgos: {i['fallos']}. "
            f"Vía: {m['via_verificacion']}." + (" [Sujeto a revisión]" if i["sujeto"] else ""), "Pequena"),
          referencias(m)]
    filas = [["Página", "Dónde está", "Elemento (HTML)"]] + [
        [h.url, celda_multilinea(_donde(h)), (h.fragmento or "")[:200]] for h in i["hallazgos"][:10]]
    el += [Spacer(1, 3), tabla(filas, [5.2 * cm, 6.0 * cm, 5.3 * cm])]
    if i["fallos"] > 10:
        el.append(p(f"... y {i['fallos'] - 10} más en la base de datos.", "Pequena"))
    con_captura = next((h for h in i["hallazgos"] if h.captura), None)
    ruta = Path(S.carpeta) / con_captura.captura if con_captura else None
    if ruta and ruta.is_file():
        im = Image(str(ruta))
        ancho = min(12 * cm, im.imageWidth)
        im.drawHeight, im.drawWidth = im.imageHeight * ancho / im.imageWidth, ancho
        el += [Spacer(1, 3), p(f"Captura de ejemplo ({con_captura.url}):", "Pequena"), im]
    return el + [Spacer(1, 6)]


def elementos_sitio(S, matriz, version, fecha, anidado=False):
    """Flowables del reporte de un sitio. anidado=True cuando va dentro del reporte unificado (marcadores de nivel 2)."""
    nivel = 1 if anidado else 0
    if S.puntaje is None:
        return _portada_no_evaluable(S, nivel)
    por_id = {m["id"]: m for m in matriz}
    # --- Portada
    el = [Marcador(f"{S.sid}_portada", "Portada", nivel), p(f"Reporte de accesibilidad: {S.nombre}", "Title"),
          p(f"Dirección inicial: {S.url}"),
          tabla([["Puntaje de accesibilidad", f"{S.puntaje:.1f} / 100"], ["Esfuerzo de corrección", f"{S.esfuerzo:.1f} / 100"],
                 ["Calificación", estrellas_imagen(S.estrellas)], ["Fecha de ejecución / versión del bot", f"{fecha_legible(fecha)} / {version}"],
                 ["Fallo más repetido", S.mas_repetido], ["Fallo más grave", S.mas_grave],
                 ["Modo / overlay detectado", f"{S.modo} / {S.overlay or 'no'}"]], [6 * cm, 10.5 * cm], cabecera=False,
                colores={(1, 0): COLOR_ESTADO.get(S.estado, "#FFFFFF")}),
          Spacer(1, 8)]
    grafico = grafico_barras(criterios_repetidos([S], matriz), "Criterios con más elementos afectados en este sitio")
    if grafico is not None:
        el += [grafico, Spacer(1, 6)]
    if S.cobertura is not None:
        baja = S.cobertura < config.COBERTURA_MIN
        el += [p(f"Cobertura del análisis: {S.cobertura:.0f} % del peso de los criterios se pudo evaluar." + (
                 " La cobertura es baja: parte de las páginas no se pudo analizar por completo, por lo que el puntaje es solo referencial "
                 "(ver «Cierre» y «Criterios excluidos del puntaje»)." if baja else ""), "Heading5" if baja else "Pequena"), Spacer(1, 4)]
    el += [p(ALCANCE, "Italic"),
          p("Los criterios con infracciones se detallan en «Criterios fallidos», y los que cumplen solo en lo evaluado o tienen elementos "
            "por revisar, en «Criterios sujetos a revisión».", "Pequena")]
    el += _bloque_criterios(S, por_id)
    # --- Criterios fallidos
    el += [PageBreak(), Marcador(f"{S.sid}_fallidos", "Criterios fallidos", nivel), p("Criterios fallidos", "Heading2")]
    fallidos = [m for m in matriz if S.info[m["id"]]["paginas_infr"]]
    if not fallidos:
        el.append(p("No se detectaron criterios con infracciones en las páginas evaluadas."))
    for m in fallidos:
        el += _criterio(m, S.info[m["id"]], S)
    # --- Criterios sujetos a revisión
    el += [PageBreak(), Marcador(f"{S.sid}_revision", "Criterios sujetos a revisión", nivel), p("Criterios sujetos a revisión", "Heading2"),
           p(AVISO_SUBJETIVO)]
    por_revisar = [m for m in matriz if S.info[m["id"]]["sujeto"] and ("f" in S.info[m["id"]] or S.info[m["id"]]["pendiente"])]
    if not por_revisar:
        el.append(p("Ningún criterio evaluado requiere revisión manual."))
    for m in por_revisar:
        el += _revision(m, S.info[m["id"]])
    # --- Cierre
    el += [PageBreak(), Marcador(f"{S.sid}_cierre", "Cierre", nivel), p("Cierre", "Heading2"),
           p(f"Páginas evaluadas: {S.n_ok}. No evaluadas u omitidas: {len(S.omitidas)}."),
           p(f"Enlaces no visitados por repetir un patrón de dirección ya evaluado: {S.filtrados}.")]
    el += [p(f"• {u}: {mot}") for u, mot in S.omitidas[:30]]
    if S.parciales:
        el += [p(f"Páginas con análisis interrumpido ({len(S.parciales)}): los criterios pendientes quedaron como no evaluables.")]
        el += [p(f"• {u}: {mot}") for u, mot in S.parciales[:30]]
    return el + [p("Los overlays de accesibilidad no sustituyen la corrección del código."), p(ALCANCE, "Italic")]


def reporte_sitio(ruta, S, matriz, version, fecha):
    """Reporte individual de un sitio (con marcadores PDF por sección)."""
    Plantilla(ruta, f"Reporte {S.nombre}").build(elementos_sitio(S, matriz, version, fecha))
