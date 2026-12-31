"""Piezas compartidas por los reportes PDF: estilos, tablas, referencias, marcadores y plantilla de página."""
import functools
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.graphics.charts.barcharts import HorizontalBarChart
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib.units import cm
from reportlab.platypus import BaseDocTemplate, Flowable, Frame, Image, PageTemplate, Paragraph, Table, TableStyle

from bot_accesibilidad import config
from bot_accesibilidad.analisis import matriz as matriz_mod
from bot_accesibilidad.reportes.formato import fecha_legible  # noqa: F401  (se reexporta para los reportes)

# Paleta de los reportes (la misma de la guía de revisión manual)
AZUL, AZUL_CLARO, AZUL_FONDO, GRIS_ZEBRA = "#1F3864", "#E3E8F3", "#F5F7FB", "#F2F2F2"
COLOR_ESTADO = {"evaluado": "#C6EFCE", "parcial": "#FFEB9C", "no_evaluable": "#FFC7CE"}  # verde, ámbar, rojo (el texto siempre acompaña)

EST = getSampleStyleSheet()
EST.add(ParagraphStyle("Celda", parent=EST["BodyText"], fontSize=8, leading=10, wordWrap="CJK"))  # rompe direcciones largas
EST.add(ParagraphStyle("CeldaCab", parent=EST["Celda"], textColor=colors.white, fontName="Helvetica-Bold"))
for _nombre in ("Title", "Heading1", "Heading2", "Heading3", "Heading4", "Heading5"):
    EST[_nombre].textColor = colors.HexColor(AZUL)
EST.add(ParagraphStyle("Pequena", parent=EST["BodyText"], fontSize=8.5, leading=11))
AVISO_SUBJETIVO = ("Estos resultados dependen en parte de la interpretación; se recomienda una breve "
                   "revisión manual de los puntos señalados.")
ALCANCE = ("Los resultados provienen de una evaluación automática y constituyen una evaluación inicial; "
           "no son una certificación de conformidad ni una fiscalización. La ausencia de infracciones "
           "detectadas no equivale a cumplimiento pleno (cota inferior de incumplimiento).")


def p(texto, estilo="BodyText"):
    return Paragraph(escape(str(texto)), EST[estilo])


def tabla(datos, anchos=None, cabecera=True, colores=None):
    """Tabla con encabezado azul y filas alternadas. colores: {(columna, fila): '#RRGGBB'} para resaltar celdas concretas."""
    datos = [[c if hasattr(c, "wrap") else p(c, "CeldaCab" if cabecera and i == 0 else "Celda") for c in fila] for i, fila in enumerate(datos)]
    t = Table(datos, colWidths=anchos, repeatRows=1 if cabecera else 0)
    estilo = [("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#9AA5BD")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
              ("ROWBACKGROUNDS", (0, 1 if cabecera else 0), (-1, -1), [colors.white, colors.HexColor(GRIS_ZEBRA)])]
    if cabecera:
        estilo.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(AZUL)))
    else:  # tabla de datos clave/valor: la primera columna hace de encabezado
        estilo.append(("BACKGROUND", (0, 0), (0, -1), colors.HexColor(AZUL_CLARO)))
    for (col, fila), color in (colores or {}).items():
        estilo.append(("BACKGROUND", (col, fila), (col, fila), colors.HexColor(color)))
    t.setStyle(TableStyle(estilo))
    return t


def grafico_barras(pares, titulo, ancho=16.5 * cm, color=AZUL):
    """Gráfico de barras horizontales con [(etiqueta, cantidad)] o [(etiqueta, cantidad, páginas)] (ya ordenado de mayor a menor).
    La barra mide la cantidad; si se da el número de páginas, se escribe junto a la barra. None si no hay datos."""
    pares = [t for t in pares if t[1]]
    if not pares:
        return None
    alto = 0.9 * cm * len(pares) + 1.6 * cm
    izquierda, derecha = 5.6 * cm, (3.5 * cm if any(len(t) > 2 for t in pares) else 1 * cm)
    d = Drawing(ancho, alto)
    d.add(String(0, alto - 11, titulo, fontName="Helvetica-Bold", fontSize=10, fillColor=colors.HexColor(AZUL)))
    g = HorizontalBarChart()
    g.x, g.y, g.width, g.height = izquierda, 0.3 * cm, ancho - izquierda - derecha, alto - 1.1 * cm
    g.data = [[t[1] for t in reversed(pares)]]
    g.categoryAxis.categoryNames = [t[0] for t in reversed(pares)]
    g.categoryAxis.labels.fontSize, g.categoryAxis.labels.fontName = 8, "Helvetica"
    g.categoryAxis.labels.boxAnchor = "e"
    g.categoryAxis.visibleTicks = 0
    g.valueAxis.valueMin, g.valueAxis.valueMax = 0, max(t[1] for t in pares)
    g.valueAxis.labels.fontSize, g.valueAxis.labels.fontName = 7, "Helvetica"
    g.valueAxis.visibleGrid, g.valueAxis.gridStrokeColor = 1, colors.HexColor("#D0D6E4")
    g.bars[0].fillColor, g.bars[0].strokeColor = colors.HexColor(color), None
    g.barLabelFormat, g.barLabels.nudge, g.barLabels.fontSize, g.barLabels.fontName = "%d", 7, 8, "Helvetica"
    if any(len(t) > 2 for t in pares):
        g.barLabelFormat = "values"
        g.barLabelArray = [[f"{t[1]} elementos · {t[2]} {'página' if t[2] == 1 else 'páginas'}" if len(t) > 2 else f"{t[1]}" for t in reversed(pares)]]
    g.barLabels.boxAnchor = "w"
    g.barSpacing = 3
    d.add(g)
    return d


def celda_multilinea(texto):
    """Párrafo de tabla que respeta los saltos de línea del texto."""
    return Paragraph("<br/>".join(escape(l) for l in (texto or "").split("\n")), EST["Celda"])


def estrellas_imagen(n):
    """Imagen de calificación (estrellas_3.png, estrellas_3_5.png...) si existe en datos/recursos; si no, texto."""
    nombre = f"estrellas_{n:g}".replace(".", "_") + ".png"
    img = config.RECURSOS / nombre
    if img.is_file():
        im = Image(str(img))
        alto = 0.8 * cm
        im.drawWidth, im.drawHeight = im.imageWidth * alto / im.imageHeight, alto
        return im
    return f"{n:g} de 5 estrellas"


@functools.lru_cache(maxsize=1)
def explicaciones():
    """{tr_id: (que_es, por_que_importa)} leídas una sola vez."""
    return matriz_mod.cargar_explicaciones(config.RUTA_EXPLICACIONES)


def explicacion(tr_id):
    """Párrafo «En palabras simples / Por qué importa» del criterio, o None si aún no tiene descripción."""
    e = explicaciones().get(tr_id)
    if not e:
        return None
    return Paragraph(f"<b>En palabras simples:</b> {escape(e[0])}<br/><b>Por qué importa:</b> {escape(e[1])}", EST["Pequena"])


def titulo_criterio(m):
    """«TR-1 · WCAG 1.1.1 Contenido no textual (A) · Automático»: el cierre indica cuánto cubre la evaluación automática."""
    return f"{m['id']} · WCAG {m['referencia_wcag']} ({m['nivel']}) · {matriz_mod.ETIQUETAS_CATEGORIA[m.get('categoria', 'C')]}"


def alcance(tr_id):
    """Qué no verifica la evaluación automática del criterio (texto de la columna «alcance»)."""
    e = explicaciones().get(tr_id)
    return (e[2] if e and len(e) > 2 and e[2] else "La evaluación automática de este criterio es parcial.")


def referencias(m):
    """Párrafo con enlaces a la guía SENADIS (con su página) y a la página del criterio en WCAG 2.2."""
    partes = [f'<link href="{escape(u)}" color="blue">{escape(t)}</link>' if u else escape(t) for t, u in matriz_mod.referencias(m)]
    return Paragraph("<b>Referencias:</b> " + " · ".join(partes), EST["Pequena"])


class Marcador(Flowable):
    """Elemento invisible que crea un marcador del PDF (panel lateral del visor) y una entrada del índice."""

    def __init__(self, clave, texto, nivel, en_indice=True):
        super().__init__()
        self.clave, self.texto, self.nivel, self.en_indice = clave, texto, nivel, en_indice

    def wrap(self, ancho, alto):
        return 0, 0

    def draw(self):
        pass


class Plantilla(BaseDocTemplate):
    """Documento A4 con pie de página y soporte de marcadores e índice."""

    def __init__(self, ruta, titulo):
        super().__init__(str(ruta), pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm,
                         topMargin=1.8 * cm, bottomMargin=1.8 * cm, title=titulo)
        self.titulo_pie = titulo
        marco = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id="normal")
        self.addPageTemplates([PageTemplate(id="base", frames=[marco], onPage=self._pie)])

    def _pie(self, canv, doc):
        canv.setStrokeColor(colors.HexColor(AZUL))
        canv.setLineWidth(0.6)
        canv.line(1.8 * cm, 1.4 * cm, A4[0] - 1.8 * cm, 1.4 * cm)
        canv.setFillColor(colors.HexColor(AZUL))
        canv.setFont("Helvetica", 8)
        canv.drawRightString(A4[0] - 1.8 * cm, 1.0 * cm, f"{self.titulo_pie} · página {doc.page}")
        canv.setFillColor(colors.black)

    def afterFlowable(self, f):
        if isinstance(f, Marcador):
            self.canv.bookmarkPage(f.clave)
            self.canv.addOutlineEntry(f.texto, f.clave, f.nivel, 0)
            if f.en_indice:
                self.notify("TOCEntry", (f.nivel, f.texto, self.page, f.clave))


def ruta_unica(carpeta, nombre):
    """No sobrescribe: agrega sufijo _1, _2..."""
    r, i = Path(carpeta) / nombre, 0
    while r.exists():
        i += 1
        r = Path(carpeta) / f"{Path(nombre).stem}_{i}.pdf"
    return r
