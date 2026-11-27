"""Reportes PDF (por sitio y consolidado) con ReportLab."""
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

EST = getSampleStyleSheet()
EST.add(ParagraphStyle("Celda", parent=EST["BodyText"], fontSize=8, leading=10, wordWrap="CJK"))  # rompe direcciones largas
RECURSOS = Path(__file__).parent / "recursos"  # estrellas_1.png ... estrellas_5.png
AVISO_SUBJETIVO = ("Estos resultados dependen en parte de la interpretación; se recomienda una breve "
                   "revisión manual de los puntos señalados.")
ALCANCE = ("Los resultados provienen de una evaluación automática y constituyen una evaluación inicial; "
           "no son una certificación de conformidad ni una fiscalización. La ausencia de infracciones "
           "detectadas no equivale a cumplimiento pleno (cota inferior de incumplimiento).")


def _p(t, estilo="BodyText"):
    return Paragraph(escape(str(t)), EST[estilo])


def _tabla(datos, anchos=None, cabecera=True):
    datos = [[_p(c, "Celda") if not hasattr(c, "wrap") else c for c in fila] for fila in datos]
    t = Table(datos, colWidths=anchos, repeatRows=1 if cabecera else 0)
    estilo = [("GRID", (0, 0), (-1, -1), 0.3, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP")]
    if cabecera:
        estilo.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8E8E8")))
    t.setStyle(TableStyle(estilo))
    return t


def _bloque_hallazgo(h, S):
    """Ficha detallada de un hallazgo: dónde está, qué ocurre, cómo corregirlo y, si existe, su captura."""
    filas = [["Página", h["url"]], ["Selector", h["selector"]],
             ["Qué ocurre", h["descripcion"] + (f" (impacto: {h['impacto']})" if h.get("impacto") else "")]]
    if h.get("como_corregir"):
        filas.append(["Cómo corregirlo", h["como_corregir"]])
    if h.get("fragmento"):
        filas.append(["Elemento (HTML)", h["fragmento"][:300]])
    if h.get("ayuda_url"):
        filas.append(["Más información", h["ayuda_url"]])
    out = [_tabla(filas, [3.2 * cm, 13.3 * cm], cabecera=False)]
    ruta = Path(S["carpeta"]) / h["captura"] if h.get("captura") else None
    if ruta and ruta.is_file():
        im = Image(str(ruta))
        ancho = min(12 * cm, im.imageWidth)
        im.drawHeight, im.drawWidth = im.imageHeight * ancho / im.imageWidth, ancho
        out += [Spacer(1, 3), im]
    return out + [Spacer(1, 6)]


def ruta_unica(carpeta, nombre):
    """No sobrescribe: agrega sufijo _1, _2..."""
    r, i = Path(carpeta) / nombre, 0
    while r.exists():
        i += 1
        r = Path(carpeta) / f"{Path(nombre).stem}_{i}.pdf"
    return r


def _estrellas(n):
    """Imagen de calificación si existe en recursos/; si no, texto."""
    img = RECURSOS / f"estrellas_{n}.png"
    if img.is_file():
        im = Image(str(img))
        alto = 0.8 * cm
        im.drawWidth, im.drawHeight = im.imageWidth * alto / im.imageHeight, alto
        return im
    return f"{n} de 5 estrellas"


def _elementos_sitio(S, matriz, version, fecha):
    info, el = S["info"], []
    el += [_p(f"Reporte de accesibilidad: {S['nombre']}", "Title"), _p(f"Dirección inicial: {S['url']}")]
    if S["puntaje"] is None:
        el.append(_p(f"Sitio sin puntaje. Estado: {S['estado']}. Motivo: {S.get('motivo') or '-'}"))
    else:
        el.append(_tabla([
            ["Puntaje de accesibilidad", f"{S['puntaje']:.1f} / 100"],
            ["Esfuerzo de corrección", f"{S['esfuerzo']:.1f} / 100"],
            ["Calificación", _estrellas(S["estrellas"])],
            ["Fecha de ejecución / versión del bot", f"{fecha} / {version}"],
            ["Fallo más repetido", S["mas_repetido"]], ["Fallo más grave", S["mas_grave"]],
            ["Modo / overlay detectado", f"{S['modo']} / {S['overlay'] or 'no'}"]], [6 * cm, 10.5 * cm], cabecera=False))
    el += [Spacer(1, 8), _p(ALCANCE, "Italic")]
    rev = [m for m in matriz if info.get(m["id"], {}).get("sujeto")]
    el += [_p("Criterios que requieren revisión manual", "Heading2"), _p(AVISO_SUBJETIVO)]
    el.append(_p(", ".join(f"{m['id']} ({m['wcag']})" for m in rev) or "Ninguno"))
    el += [PageBreak(), _p("Detalle por criterio", "Heading2")]
    for m in matriz:
        i = info[m["id"]]
        cumpl = f"{100 * i['f']:.0f} %" if "f" in i else "excluido"
        el.append(_p(f"{m['id']} · WCAG {m['referencia_wcag']} ({m['nivel']}) · {m['fuente']}", "Heading4"))
        el.append(_p(f"{m['exigencia']}  Cumplimiento: {cumpl}. Fallos: {i['fallos']}. Vía: {m['via_verificacion']}."
                     + (" [Sujeto a revisión]" if i["sujeto"] else "")))
        for h in i["hallazgos"][:3]:  # ficha completa de los 3 primeros; el resto, resumido
            el += _bloque_hallazgo(h, S)
        if i["hallazgos"][3:10]:
            el.append(_tabla([["Otras páginas afectadas", "Selector"]] + [[h["url"], h["selector"]] for h in i["hallazgos"][3:10]], [8.5 * cm, 8 * cm]))
        if i["hallazgos"]:
            if i["fallos"] > 10:
                el.append(_p(f"... y {i['fallos'] - 10} más en la base de datos."))
    el += [PageBreak(), _p("Cierre", "Heading2"),
           _p(f"Páginas evaluadas: {S['n_ok']}. No evaluadas u omitidas: {len(S['omitidas'])}."),
           _p(f"Enlaces no visitados por repetir un patrón de dirección ya evaluado: {S.get('filtrados', 0)}.")]
    el += [_p(f"• {u}: {mot}") for u, mot in S["omitidas"][:30]]
    el += [_p("Criterios excluidos del puntaje: " + (", ".join(f"{t} ({m})" for t, m in S["excluidos"]) or "ninguno")),
           _p("Los overlays de accesibilidad no sustituyen la corrección del código."), _p(ALCANCE, "Italic")]
    return el


def reporte_sitio(ruta, S, matriz, version, fecha):
    """Reporte individual de un sitio."""
    SimpleDocTemplate(str(ruta), pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm,
                      title=f"Reporte {S['nombre']}").build(_elementos_sitio(S, matriz, version, fecha))


def reporte_unificado(ruta, sitios, matriz, version, fecha):
    """Un solo PDF: tabla comparativa de todos los sitios y, a continuación, el detalle de cada uno."""
    el = _resumen_comparativo(sitios, version, fecha)
    for S in sitios:
        el += [PageBreak()] + _elementos_sitio(S, matriz, version, fecha)
    SimpleDocTemplate(str(ruta), pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm,
                      title="Reporte unificado").build(el)


def _resumen_comparativo(sitios, version, fecha):
    filas = [["Sitio", "Puntaje", "Esfuerzo", "Estrellas", "Págs.", "Estado"]]
    for S in sorted(sitios, key=lambda s: -(s["puntaje"] or -1)):
        filas.append([S["nombre"], "-" if S["puntaje"] is None else f"{S['puntaje']:.1f}",
                      "-" if S["esfuerzo"] is None else f"{S['esfuerzo']:.1f}", S["estrellas"] or "-", S["n_ok"], S["estado"]])
    ptos = sorted(s["puntaje"] for s in sitios if s["puntaje"] is not None)
    med = (ptos[len(ptos) // 2] if len(ptos) % 2 else (ptos[len(ptos) // 2 - 1] + ptos[len(ptos) // 2]) / 2) if ptos else None
    el = [_p("Reporte unificado", "Title"), _p(f"Ejecución {fecha} · bot {version}"), _tabla(filas),
          Spacer(1, 8), _p("Promedio: " + (f"{sum(ptos) / len(ptos):.1f}" if ptos else "-")
                           + " · Mediana: " + (f"{med:.1f}" if med is not None else "-")), _p(ALCANCE, "Italic")]
    return el
