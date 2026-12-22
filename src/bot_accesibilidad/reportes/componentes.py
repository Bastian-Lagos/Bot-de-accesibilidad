"""Piezas compartidas por los reportes PDF: estilos, tablas, referencias, marcadores y plantilla de página."""
import functools
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import BaseDocTemplate, Flowable, Frame, Image, PageTemplate, Paragraph, Table, TableStyle

from bot_accesibilidad import config
from bot_accesibilidad.analisis import matriz as matriz_mod

EST = getSampleStyleSheet()
EST.add(ParagraphStyle("Celda", parent=EST["BodyText"], fontSize=8, leading=10, wordWrap="CJK"))  # rompe direcciones largas
EST.add(ParagraphStyle("Pequena", parent=EST["BodyText"], fontSize=8.5, leading=11))
AVISO_SUBJETIVO = ("Estos resultados dependen en parte de la interpretación; se recomienda una breve "
                   "revisión manual de los puntos señalados.")
ALCANCE = ("Los resultados provienen de una evaluación automática y constituyen una evaluación inicial; "
           "no son una certificación de conformidad ni una fiscalización. La ausencia de infracciones "
           "detectadas no equivale a cumplimiento pleno (cota inferior de incumplimiento).")


def p(texto, estilo="BodyText"):
    return Paragraph(escape(str(texto)), EST[estilo])


def tabla(datos, anchos=None, cabecera=True):
    datos = [[p(c, "Celda") if not hasattr(c, "wrap") else c for c in fila] for fila in datos]
    t = Table(datos, colWidths=anchos, repeatRows=1 if cabecera else 0)
    estilo = [("GRID", (0, 0), (-1, -1), 0.3, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP")]
    if cabecera:
        estilo.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8E8E8")))
    t.setStyle(TableStyle(estilo))
    return t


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
        canv.setFont("Helvetica", 8)
        canv.drawRightString(A4[0] - 1.8 * cm, 1.0 * cm, f"{self.titulo_pie} · página {doc.page}")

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
