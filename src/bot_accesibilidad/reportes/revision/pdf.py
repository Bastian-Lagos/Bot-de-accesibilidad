"""Guía de revisión manual en PDF accesible (etiquetado, con marcadores, idioma y título), generada con Chromium a partir de HTML semántico."""
from html import escape
from pathlib import Path

from bot_accesibilidad import config
from bot_accesibilidad.rastreo import lanzador
from bot_accesibilidad.analisis import matriz as matriz_mod
from bot_accesibilidad.reportes.formato import fecha_legible

CSS = """
@page { size: A4; }
body { font-family: 'DejaVu Sans', Arial, sans-serif; font-size: 10.5pt; line-height: 1.4; color: #111; margin: 0; }
h1 { font-size: 20pt; margin: 0 0 6pt; } h2 { font-size: 15pt; border-bottom: 2px solid #1F3864; padding-bottom: 3pt; margin-top: 0; }
h3 { font-size: 12pt; margin: 12pt 0 4pt; } section.criterio { break-inside: avoid; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0; } caption { text-align: left; font-weight: bold; padding: 3pt 0; }
th, td { border: 1px solid #555; padding: 4pt 5pt; vertical-align: top; text-align: left; font-size: 9.5pt; word-break: break-word; }
th { background: #E3E8F3; } th[scope=row] { word-break: normal; overflow-wrap: normal; } tr { break-inside: avoid; } code { font-family: 'DejaVu Sans Mono', monospace; font-size: 8.5pt; }
.caja { border: 1px solid #1F3864; padding: 6pt 9pt; margin: 8pt 0; background: #F5F7FB; } .opc { white-space: nowrap; }
.regla { width: 33%; } .nota { font-size: 9.5pt; color: #333; }
"""


def _tabla(caption, cabeceras, filas, anchos=None):
    cols = "<colgroup>" + "".join(f'<col style="width:{a}%">' for a in anchos) + "</colgroup>" if anchos else ""
    return (f"<table><caption>{escape(caption)}</caption>{cols}<thead><tr>" + "".join(f'<th scope="col">{escape(c)}</th>' for c in cabeceras)
            + "</tr></thead><tbody>" + "".join("<tr>" + f'<th scope="row">{escape(f[0])}</th>' + "".join(f"<td>{escape(c)}</td>" for c in f[1:]) + "</tr>"
                                               for f in filas) + "</tbody></table>")


def html_guia(d, matriz, fecha):
    """Manual de uso de la hoja de cálculo de revisión de un sitio (d: DatosRevision). Incluye, como anexo, la referencia de cada criterio."""
    S = d.sitio
    proc = matriz_mod.cargar_procedimientos(config.RUTA_PROCEDIMIENTOS)
    expl = matriz_mod.cargar_explicaciones(config.RUTA_EXPLICACIONES)
    herr = matriz_mod.cargar_herramientas(config.RUTA_HERRAMIENTAS)
    por_id = {m["id"]: m for m in matriz}
    titulo = f"Manual de la revisión manual de accesibilidad: {S.nombre}"
    h = [f'<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><title>{escape(titulo)}</title><style>{CSS}</style></head><body><main>']
    h.append(f'<section style="break-before:auto"><h1>{escape(titulo)}</h1><p>Dirección inicial: {escape(S.url)}<br>'
             f'Ejecución del {escape(fecha_legible(fecha))} · Versión del bot {escape(config.VERSION)} · Páginas evaluadas: {len(d.urls)}</p>')
    h.append(f'<table><caption>Resultado de la evaluación automática</caption><tbody>'
             f'<tr><th scope="row">Puntaje de accesibilidad</th><td>{S.puntaje:.1f} / 100</td></tr>'
             f'<tr><th scope="row">Esfuerzo de corrección</th><td>{S.esfuerzo:.1f} / 100</td></tr>'
             f'<tr><th scope="row">Calificación</th><td>{S.estrellas:g} de 5 estrellas</td></tr>'
             f'<tr><th scope="row">Elementos que requieren su juicio</th><td>{len(d.items)} en {len(d.por_tr)} criterio(s)</td></tr></tbody></table>')
    h.append('<h2>1. Para qué sirve este manual</h2>'
             '<p>El bot detecta automáticamente las fallas que puede comprobar con evidencia objetiva. Otros criterios dependen del juicio de una persona '
             '(por ejemplo, si unos subtítulos reflejan lo que se dice). Para esos casos el bot entrega una <strong>hoja de cálculo (.xlsx)</strong> con '
             'los elementos que hay que mirar. La hoja es la herramienta de trabajo: en ella se anotan los veredictos y se ve cómo cambia el puntaje.</p>'
             '<p>Este documento es el manual de esa hoja. Explica cómo usarla, qué significa cada parte y cómo se recalcula el puntaje. '
             'No es un formulario: no hace falta imprimirlo.</p>')
    h.append('<h2>2. Paso a paso</h2><ol>'
             '<li>Abra el archivo .xlsx que acompaña a este manual (mismo nombre, otra extensión) con Excel, LibreOffice o Google Sheets.</li>'
             '<li>En la hoja «Resumen» escriba un apodo para cada revisor. Use un apodo, no su nombre: el bot no necesita ni guarda datos personales.</li>'
             '<li>Vaya a la hoja «Revisión». Cada fila es un elemento (o un criterio completo) que requiere su juicio.</li>'
             '<li>Para cada fila, lea en la hoja «Cómo revisar» el procedimiento del criterio y compruébelo en el sitio con su navegador.</li>'
             '<li>Elija su veredicto en la columna amarilla: pulse la celda y luego la flecha que aparece a su derecha. Escriba observaciones si lo desea.</li>'
             '<li>Mire la hoja «Resumen»: muestra el puntaje original y el actualizado con sus veredictos, por ejemplo «68,0 → 62,0».</li>'
             '<li>Opcional: para guardar el resultado en la base de datos y generar un archivo comparativo, use el comando de la sección 7.</li></ol>')
    h.append('<h2>3. Recorrido por la hoja de cálculo</h2>'
             + _tabla("Hojas del archivo", ["Hoja", "Para qué sirve", "¿Debo editarla?"], [
                 ("Léame", "Resumen de las instrucciones.", "No."),
                 ("Resumen", "Apodos de los revisores, puntaje original y actualizado, y conteo de elementos revisados, en desacuerdo y pendientes.", "Solo los dos apodos (celdas amarillas)."),
                 ("Revisión", "Lista de elementos a revisar, con su veredicto y observaciones.", "Sí: columnas amarillas."),
                 ("Cómo revisar", "Qué exige cada criterio, el procedimiento paso a paso y cuándo marcar cada veredicto.", "No."),
                 ("Criterios, Páginas, Vínculos y Datos", "Datos originales de la evaluación y cálculos del puntaje. Están protegidas contra cambios accidentales.", "No.")])
             + _tabla("Columnas de la hoja «Revisión»", ["Columna", "Qué contiene"], [
                 ("ID", "Código del elemento (R-001, R-002…)."), ("Criterio", "Criterio de la guía SENADIS al que pertenece (TR-n)."),
                 ("Qué señaló el bot", "Por qué el bot pide su revisión."), ("Dónde está", "Ubicación descrita para quien no conoce el código: sección, texto visible, posición."),
                 ("Páginas afectadas y página de ejemplo", "En cuántas páginas del sitio aparece el mismo elemento y una dirección para verlo."),
                 ("Ubicación técnica y elemento (HTML)", "Datos para quien conoce el código o quiere ubicar el elemento con las herramientas del navegador."),
                 ("Veredicto y observaciones, revisor 1 y 2", "Lo que usted completa. Con un solo revisor basta con el primero."),
                 ("Veredicto final", "Se calcula solo: el veredicto de los revisores, o «Desacuerdo» si difieren.")]))
    h.append('<h2>4. Los veredictos</h2>' + _tabla("Opciones de veredicto", ["Veredicto", "Cuándo usarlo", "Efecto en el puntaje"], [
        ("Cumple", "Revisó el elemento y cumple lo que exige el criterio.", "Ninguno."),
        ("No cumple", "Revisó el elemento y no cumple.", "La página queda con una infracción en ese criterio. En una fila general («Toda la página o el sitio»), lo mismo en todas las páginas indicadas."),
        ("No aplica", "El criterio no corresponde a lo señalado (por ejemplo, el video no tiene sonido).", "Si todos los elementos de una página en ese criterio son «No aplica», la página deja de contarse en el criterio."),
        ("No se pudo verificar", "No logró decidir (no pudo abrir el contenido, necesita otra herramienta).", "Ninguno."),
        ("Desacuerdo", "Lo calcula la hoja cuando los dos revisores eligen veredictos distintos. Conversen y corrijan uno de los dos.", "Ninguno mientras no se resuelva.")],
        anchos=[22, 39, 39])
        + '<p>Una celda sin veredicto tampoco cambia el puntaje. Los colores de la hoja ayudan, pero el texto del veredicto siempre está escrito.</p>')
    h.append('<h2>5. Cómo se recalcula el puntaje</h2>'
             '<p>Cada criterio tiene un peso (P). Su proporción de cumplimiento f es: páginas sin infracción dividido por páginas evaluadas. '
             'El puntaje es 100 · Σ(P · f) / Σ P, sumando solo los criterios que pudieron evaluarse. El esfuerzo usa la misma idea con el peso de esfuerzo (E) y (1 − f). '
             'La calificación suma una estrella por cada 20 puntos de accesibilidad (máximo 5) y resta media estrella por cada 20 puntos de esfuerzo.</p>'
             '<p>La revisión cambia las páginas de cada criterio: un «No cumple» baja f de ese criterio y un «No aplica» retira la página del conteo. '
             'Con los nuevos valores, la hoja repite el mismo cálculo. Por eso el puntaje original y el actualizado son comparables.</p>'
             '<p><strong>Criterios que solo se deciden con juicio humano (categoría A).</strong> El bot nunca declara que cumplen. Mientras no haya '
             'veredicto quedan «pendientes» y fuera del puntaje; solo cuentan las páginas donde hay una infracción (detectada por el bot o marcada por usted '
             'con «No cumple»). Por eso «Cumple» y «No aplica» no cambian su aporte y «No cumple» lo reduce: una revisión nunca aumenta el puntaje.</p>'
             f'<p>En este sitio, el puntaje original es {S.puntaje:.1f}. Si, por ejemplo, un criterio que hoy cumple en todas las páginas recibiera «No cumple» '
             'en todas, su aporte pasaría de P a 0 y el puntaje bajaría en proporción al peso de ese criterio.</p>')
    h.append('<h2>6. Dos revisores y privacidad</h2>'
             '<p>Lo habitual es que dos personas revisen por separado, cada una en sus columnas. Si coinciden, el veredicto final es ese; si difieren, queda «Desacuerdo» '
             'y no se aplica hasta que lo resuelvan. La hoja solo pide un apodo por revisor. No escriba nombres, correos ni datos que haya visto en formularios del sitio. '
             'El bot nunca envía formularios ni escribe en campos; durante la revisión, tampoco lo haga con datos reales.</p>')
    h.append('<h2>7. Guardar y comparar con el comando «revisar»</h2>'
             '<p>Cuando termine, ejecute en una terminal, con el entorno virtual activo:</p>'
             '<p><code>bot-accesibilidad revisar salida/Reporte_DD_MM_YYYY/revision_manual/ARCHIVO.xlsx</code></p>'
             '<p>El comando muestra el puntaje, el esfuerzo y las estrellas antes y después, crea un archivo <code>comparacion_ARCHIVO.csv</code> junto a la hoja y '
             'registra la revisión en la base de datos de la ejecución. Si la base necesita actualizarse, el comando lo indicará y deberá repetirlo con <code>--crear-bd</code>. '
             'Rechaza archivos que no sean la hoja original o cuyas hojas técnicas se hayan modificado.</p>')
    filas = []
    for tr in d.por_tr:
        m, e = por_id[tr], expl.get(tr)
        titulo_tr = f"{tr} · {m['referencia_wcag'].split(' ', 1)[1] if ' ' in m['referencia_wcag'] else m['referencia_wcag']}"
        filas.append((titulo_tr, (e[3] if e and e[3] else "Siga el procedimiento de la hoja «Cómo revisar».")))
    h.append('<h2>Anexo A. Qué debe verificar en cada criterio</h2>'
             '<p>Resumen de lo que una persona debe comprobar. El procedimiento paso a paso está en la hoja «Cómo revisar».</p>'
             + _tabla("Criterios a revisar en este sitio", ["Criterio", "Qué debería verificar"], filas, anchos=[34, 66]))
    h.append('<h2>Anexo B. Herramientas opcionales</h2><p>Puede completar la revisión solo con su navegador. Estas herramientas ayudan en algunos casos:</p>'
             + _tabla("Herramientas recomendadas", ["Herramienta", "Para qué sirve", "Criterios"], herr) + "</main></body></html>")
    return "".join(h)


PIE = ('<div style="font-size:8px;width:100%;text-align:right;padding-right:1.2cm;font-family:Arial">'
       'Manual de revisión manual · página <span class="pageNumber"></span> de <span class="totalPages"></span></div>')


def escribir_pdfs(trabajos):
    """trabajos: [(ruta_pdf, html)]. Abre Chromium una sola vez y genera PDF etiquetados con marcadores.
    Se ejecuta en un hilo propio: la API síncrona de Playwright no puede iniciarse en un hilo que ya tiene otra sesión activa."""
    import threading
    error = []

    def _trabajo():
        try:
            _escribir(trabajos)
        except BaseException as e:  # se reenvía al hilo principal
            error.append(e)
    hilo = threading.Thread(target=_trabajo)
    hilo.start()
    hilo.join()
    if error:
        raise error[0]


def _escribir(trabajos):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        nav = lanzador.lanzar(pw)
        try:
            for ruta, html in trabajos:
                pag = nav.new_page()
                pag.set_content(html)
                pag.pdf(path=str(Path(ruta)), format="A4", tagged=True, outline=True, print_background=True,
                        display_header_footer=True, header_template="<span></span>", footer_template=PIE,
                        margin={"top": "1.5cm", "bottom": "1.8cm", "left": "1.5cm", "right": "1.5cm"})
                pag.close()
        finally:
            nav.close()
