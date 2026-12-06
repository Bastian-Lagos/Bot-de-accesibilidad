"""Reporte PDF unificado: resumen comparativo, índice con enlaces y el detalle de cada sitio."""
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import PageBreak, Spacer
from reportlab.platypus.tableofcontents import TableOfContents

from bot_accesibilidad.reportes.componentes import ALCANCE, Marcador, Plantilla, p, tabla
from bot_accesibilidad.reportes.pdf_sitio import elementos_sitio


def _resumen(sitios, version, fecha):
    filas = [["Sitio", "Puntaje", "Esfuerzo", "Estrellas", "Págs.", "Estado"]]
    for S in sorted(sitios, key=lambda s: -(s.puntaje if s.puntaje is not None else -1)):
        filas.append([S.nombre, "-" if S.puntaje is None else f"{S.puntaje:.1f}", "-" if S.esfuerzo is None else f"{S.esfuerzo:.1f}",
                      "-" if S.estrellas is None else f"{S.estrellas:g}", S.n_ok, S.estado])
    ptos = sorted(s.puntaje for s in sitios if s.puntaje is not None)
    med = (ptos[len(ptos) // 2] if len(ptos) % 2 else (ptos[len(ptos) // 2 - 1] + ptos[len(ptos) // 2]) / 2) if ptos else None
    return [p("Reporte unificado", "Title"), p(f"Ejecución {fecha} · bot {version}"), tabla(filas), Spacer(1, 8),
            p("Promedio: " + (f"{sum(ptos) / len(ptos):.1f}" if ptos else "-") + " · Mediana: " + (f"{med:.1f}" if med is not None else "-")),
            p(ALCANCE, "Italic")]


def _indice():
    toc = TableOfContents()
    toc.levelStyles = [ParagraphStyle("toc0", fontName="Helvetica-Bold", fontSize=11, leading=17),
                       ParagraphStyle("toc1", fontSize=10, leading=14, leftIndent=18)]
    toc.dotsMinLevel = 0
    return toc


def reporte_unificado(ruta, sitios, matriz, version, fecha):
    """Portada (resumen comparativo), índice y el detalle de cada sitio. Los marcadores del PDF replican el índice."""
    el = [Marcador("resumen", "Resumen comparativo", 0)] + _resumen(sitios, version, fecha)
    el += [PageBreak(), Marcador("indice", "Índice", 0, en_indice=False), p("Índice", "Heading1"), _indice()]
    for S in sitios:
        el += [PageBreak(), Marcador(f"{S.sid}_sitio", S.nombre, 0)] + elementos_sitio(S, matriz, version, fecha, anidado=True)
    Plantilla(ruta, "Reporte unificado").multiBuild(el)

