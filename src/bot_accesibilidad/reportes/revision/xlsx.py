"""Hoja de cálculo de la revisión manual: se llena con los veredictos y recalcula el puntaje del sitio con fórmulas."""
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font, PatternFill, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from bot_accesibilidad import config
from bot_accesibilidad.reportes.formato import fecha_legible
from bot_accesibilidad.reportes.revision.datos import VEREDICTOS, clave_pagina
from bot_accesibilidad.reportes.revision.recalculo import Modelo

FORMATO = 1  # versión del diseño de la hoja; se valida al importar
ENCABEZADO = PatternFill("solid", fgColor="1F3864")
ENTRADA = PatternFill("solid", fgColor="FFF2CC")
BORDE = Border(*(Side(style="thin", color="999999"),) * 4)
HOJAS = ("Léame", "Resumen", "Revisión", "Cómo revisar", "Criterios", "Páginas", "Vínculos", "Datos")
GRIS = PatternFill("solid", fgColor="595959")
CEBRA = PatternFill("solid", fgColor="F2F2F2")
VERDE, ROJO, AZUL, NARANJA = (PatternFill("solid", bgColor=c, fgColor=c) for c in ("C6EFCE", "FFC7CE", "DDEBF7", "FFEB9C"))


def _estilo_tecnico(ws, ayudas):
    """Hoja técnica: encabezado gris con una nota explicativa por columna, filas alternadas, bordes y protección contra cambios accidentales."""
    for c, nota in enumerate(ayudas, 1):
        ws.cell(1, c).fill = GRIS
        if nota:
            ws.cell(1, c).comment = Comment(nota, "Bot de accesibilidad", width=320, height=110)
    ws.row_dimensions[1].height = 34
    for i, fila in enumerate(ws.iter_rows(min_row=2), 2):
        for c in fila:
            c.border = BORDE
            c.alignment = Alignment(wrap_text=True, vertical="top")
            if i % 2 == 0:
                c.fill = CEBRA
    ws.sheet_properties.tabColor = "7F7F7F"
    ws.protection.sheet = True  # sin contraseña: solo evita cambios accidentales



class ErrorHoja(Exception):
    """El archivo no es una hoja de revisión válida de este bot."""


def _cabecera(ws, titulos, anchos):
    for c, (t, a) in enumerate(zip(titulos, anchos), 1):
        celda = ws.cell(1, c, t)
        celda.font, celda.fill, celda.alignment = Font(bold=True, color="FFFFFF"), ENCABEZADO, Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(c)].width = a
    ws.freeze_panes = "A2"


def _ajuste(ws, desde=2):
    for fila in ws.iter_rows(min_row=desde):
        for c in fila:
            c.alignment = Alignment(wrap_text=True, vertical="top")


def crear(ruta, d, matriz, fecha):
    """Escribe la hoja de cálculo de la revisión de un sitio (d: DatosRevision)."""
    S = d.sitio
    wb = Workbook()
    wb.remove(wb.active)
    n_items, n_vinc = len(d.items), sum(len(it.paginas) for it in d.items)
    claves = sorted(d.estados, key=lambda k: (k[1], k[0]))
    # ------------------------------------------------------------ Léame
    ws = wb.create_sheet("Léame")
    ws.column_dimensions["A"].width = 110
    texto = [
        (f"Revisión manual de accesibilidad: {S.nombre}", True),
        (f"Dirección inicial: {S.url} · Ejecución del {fecha_legible(fecha)} · Versión del bot {config.VERSION}", False),
        ("", False),
        ("Cómo usar esta hoja", True),
        ("1. En «Resumen» escriba un apodo para cada revisor (no escriba nombres reales ni datos personales; es solo un identificador).", False),
        ("2. Lea en el PDF «Guía de revisión» el procedimiento de cada criterio y revise los elementos de la hoja «Revisión».", False),
        ("3. En «Revisión» elija un veredicto en las columnas amarillas (Cumple, No cumple, No aplica o No se pudo verificar) y anote observaciones.", False),
        ("   Con dos revisores, cada uno usa sus propias columnas. Si sus veredictos difieren, el elemento queda como «Desacuerdo» y no modifica el puntaje.", False),
        ("4. «Resumen» muestra de inmediato el puntaje original y el actualizado con sus veredictos (se recalcula solo; en Excel puede requerir", False),
        ("   que las fórmulas estén habilitadas).", False),
        ("5. Para guardar el resultado en su base de datos y generar un archivo comparativo, ejecute:  bot-accesibilidad revisar ARCHIVO.xlsx", False),
        ("", False),
        ("Qué cambia en el puntaje", True),
        ("• «No cumple»: la página (o todas las páginas del sitio, en las filas genéricas) pasa a tener una infracción en ese criterio.", False),
        ("• «No aplica»: si todos los elementos de una página en un criterio son «No aplica», esa página deja de contarse en el criterio.", False),
        ("• «Cumple» y «No se pudo verificar» no cambian el puntaje. Los elementos sin veredicto tampoco.", False),
        ("• La fórmula del puntaje es la misma del reporte principal: 100 · Σ(P · f) / Σ P, con f = páginas sin infracción / páginas evaluadas.", False),
        ("• Criterios de categoría A (solo con juicio humano): el bot no declara que cumplen. Solo cuentan las páginas con infracción; «Cumple» no suma", False),
        ("  y «No cumple» resta. Por eso una revisión nunca aumenta el puntaje.", False),
        ("", False),
        ("Las hojas", True),
        ("• Azules (para usted): «Resumen» (apodos y puntaje), «Revisión» (veredictos) y «Cómo revisar» (procedimiento de cada criterio).", False),
        ("• Grises (técnicas): «Criterios», «Páginas», «Vínculos» y «Datos». Contienen los datos originales y los cálculos; están protegidas contra", False),
        ("  cambios accidentales y no necesita abrirlas. Pase el cursor sobre sus encabezados para ver qué significa cada columna.", False),
        ("Esta hoja no contiene datos personales ni datos ingresados en formularios.", False),
    ]
    for i, (t, neg) in enumerate(texto, 1):
        c = ws.cell(i, 1, t)
        c.font, c.alignment = Font(bold=neg, size=13 if i == 1 else 11), Alignment(wrap_text=True)
    # ------------------------------------------------------------ Revisión
    wr = wb.create_sheet("Revisión")
    _cabecera(wr, ["ID", "Criterio", "Qué señaló el bot", "Dónde está (descripción)", "Páginas afectadas", "Página de ejemplo",
                   "Ubicación técnica (selector)", "Elemento (HTML)", "Veredicto revisor 1", "Observaciones revisor 1",
                   "Veredicto revisor 2", "Observaciones revisor 2", "Veredicto final"],
              [9, 10, 44, 32, 11, 38, 34, 44, 20, 32, 20, 32, 20])
    por_id = {m["id"]: m for m in matriz}
    for r, it in enumerate(d.items, 2):
        vals = [it.id, it.tr, it.senal, it.donde, len(it.paginas), d.urls[it.paginas[0] - 1] if it.paginas else "",
                it.selector, it.html, None, None, None, None,
                f'=IF(AND(I{r}<>"",K{r}<>"",I{r}<>K{r}),"Desacuerdo",IF(I{r}<>"",I{r},IF(K{r}<>"",K{r},"")))']
        for c, v in enumerate(vals, 1):
            wr.cell(r, c, v)
        for col in "IJKL":
            wr[f"{col}{r}"].fill = ENTRADA
    _ajuste(wr)
    for fila in wr.iter_rows(min_row=2):
        for c in fila:
            c.border = BORDE
    wr.row_dimensions[1].height = 34
    wr.sheet_properties.tabColor = "2E75B6"
    for col in "IK":
        wr[f"{col}1"].fill = PatternFill("solid", fgColor="BF9000")
    ultimo = n_items + 1
    dv = DataValidation(type="list", formula1='"' + ",".join(VEREDICTOS) + '"', allow_blank=True, showErrorMessage=True,
                        errorTitle="Veredicto no válido", error="Elija una opción de la lista.",
                        promptTitle="Veredicto", prompt="Pulse la flecha que aparece a la derecha de la celda y elija una opción.",
                        showInputMessage=True)
    wr.add_data_validation(dv)
    dv.add(f"I2:I{ultimo}"); dv.add(f"K2:K{ultimo}")
    for col in ("I", "K", "M"):  # el color nunca es la única señal: el texto del veredicto siempre está
        rango_v = f"{col}2:{col}{ultimo}"
        for texto, relleno in (("Cumple", VERDE), ("No cumple", ROJO), ("No aplica", AZUL), ("No se pudo verificar", NARANJA), ("Desacuerdo", NARANJA)):
            wr.conditional_formatting.add(rango_v, CellIsRule(operator="equal", formula=[f'"{texto}"'], fill=relleno))
    wr.auto_filter.ref = f"A1:M{ultimo}"
    wr["A1"].comment = Comment("Cada fila es un elemento (o una revisión general de un criterio) que requiere su juicio. Las columnas amarillas son las únicas "
                               "que debe completar.", "Bot de accesibilidad", width=320, height=90)
    # ------------------------------------------------------------ Cómo revisar
    from bot_accesibilidad.analisis import matriz as matriz_mod
    proc, expl = matriz_mod.cargar_procedimientos(config.RUTA_PROCEDIMIENTOS), matriz_mod.cargar_explicaciones(config.RUTA_EXPLICACIONES)
    wh = wb.create_sheet("Cómo revisar")
    _cabecera(wh, ["Criterio", "Qué exige", "Por qué importa", "Cómo revisarlo (paso a paso)", "Marque «Cumple» si…",
                   "Marque «No cumple» si…", "Marque «No aplica» si…"], [10, 40, 40, 60, 36, 36, 36])
    for r, tr in enumerate(d.por_tr, 2):
        e, pr = expl.get(tr), proc.get(tr, {"pasos": [], "cumple": "", "no_cumple": "", "no_aplica": ""})
        for c, v in enumerate([tr, por_id[tr]["exigencia"], e[1] if e else "", "\n".join(f"{i}. {t}" for i, t in enumerate(pr["pasos"], 1)),
                               pr["cumple"], pr["no_cumple"], pr["no_aplica"]], 1):
            wh.cell(r, c, v)
    _ajuste(wh)
    for fila in wh.iter_rows(min_row=2):
        for c in fila:
            c.border = BORDE
    wh.row_dimensions[1].height = 34
    wh.sheet_properties.tabColor = "2E75B6"
    # ------------------------------------------------------------ Vínculos
    wv = wb.create_sheet("Vínculos")
    _cabecera(wv, ["Elemento", "Clave de página", "Veredicto final del elemento"], [12, 18, 28])
    r = 2
    for it in d.items:
        for n in it.paginas:
            wv.cell(r, 1, it.id); wv.cell(r, 2, clave_pagina(n, it.tr))
            wv.cell(r, 3, f'=IFERROR(INDEX(Revisión!$M$2:$M${ultimo},MATCH(A{r},Revisión!$A$2:$A${ultimo},0)),"")')
            r += 1
    vf = max(2, r - 1)
    _estilo_tecnico(wv, ["Elemento de la hoja «Revisión».", "Página y criterio al que afecta el elemento.", "Veredicto final de ese elemento (se copia de «Revisión»)."])
    # ------------------------------------------------------------ Páginas
    wp = wb.create_sheet("Páginas")
    _cabecera(wp, ["Clave", "N.º página", "Dirección (URL)", "Criterio", "Estado original", "Elementos vinculados",
                   "Con «No cumple»", "Con «No aplica»", "Estado actualizado"], [12, 10, 60, 10, 16, 12, 12, 12, 18])
    for r, (n, tr) in enumerate(claves, 2):
        k = clave_pagina(n, tr)
        for c, v in enumerate([k, n, d.urls[n - 1], tr, d.estados[(n, tr)],
                               f"=COUNTIF(Vínculos!$B$2:$B${vf},A{r})",
                               f'=COUNTIFS(Vínculos!$B$2:$B${vf},A{r},Vínculos!$C$2:$C${vf},"No cumple")',
                               f'=COUNTIFS(Vínculos!$B$2:$B${vf},A{r},Vínculos!$C$2:$C${vf},"No aplica")',
                               f'=IF(E{r}<>"sin_infraccion",E{r},IF(G{r}>0,"infraccion",IF(AND(F{r}>0,H{r}=F{r}),"no_aplicable","sin_infraccion")))'], 1):
            wp.cell(r, c, v)
    pf = max(2, len(claves) + 1)
    _estilo_tecnico(wp, ["Código interno de la página y el criterio.", "Número de la página dentro de este sitio.", "Dirección de la página evaluada.",
                         "Criterio evaluado.", "Resultado de la evaluación automática: sin_infraccion (cumple en lo evaluado), infraccion o no_aplicable.",
                         "Cuántos elementos de «Revisión» afectan a esta página y criterio.", "Cuántos de ellos tienen el veredicto «No cumple».",
                         "Cuántos de ellos tienen el veredicto «No aplica».", "Resultado después de aplicar sus veredictos."])
    # ------------------------------------------------------------ Criterios
    wc = wb.create_sheet("Criterios")
    _cabecera(wc, ["Criterio", "WCAG", "Puntaje (P)", "Esfuerzo (E)", "Páginas evaluadas (N)", "Sin infracción (A)", "N actualizado",
                   "A actualizado", "f", "P·f", "P (si hay N)", "E·(1−f)", "E (si hay N)", "Categoría"], [10, 30, 10, 10, 14, 14, 14, 14, 10, 10, 12, 10, 12, 11])
    rango = lambda col: f"Páginas!${col}$2:${col}${pf}"
    for r, m in enumerate(matriz, 2):
        i = S.info.get(m["id"], {})
        vals = [m["id"], f"{m['referencia_wcag']} ({m['nivel']})", m["puntaje"], m["esfuerzo"], i.get("N", 0), i.get("A", 0),
                (f'=E{r}+COUNTIFS({rango("D")},A{r},{rango("E")},"sin_infraccion",{rango("I")},"infraccion")' if m["categoria"] == "A" else
                 f'=E{r}-COUNTIFS({rango("D")},A{r},{rango("E")},"sin_infraccion",{rango("I")},"no_aplicable")'),
                (f"=F{r}" if m["categoria"] == "A" else
                 f'=F{r}-COUNTIFS({rango("D")},A{r},{rango("E")},"sin_infraccion",{rango("I")},"infraccion")'
                 f'-COUNTIFS({rango("D")},A{r},{rango("E")},"sin_infraccion",{rango("I")},"no_aplicable")'),
                f'=IF(G{r}>0,H{r}/G{r},"")', f"=IF(G{r}>0,C{r}*I{r},0)", f"=IF(G{r}>0,C{r},0)",
                f"=IF(G{r}>0,D{r}*(1-I{r}),0)", f"=IF(G{r}>0,D{r},0)", m["categoria"]]
        for c, v in enumerate(vals, 1):
            wc.cell(r, c, v)
    cf = len(matriz) + 1
    _estilo_tecnico(wc, ["Código del criterio.", "Número de WCAG y nivel de exigencia.", "Peso del criterio en el puntaje.", "Peso del criterio en el esfuerzo.",
                         "Páginas en que se pudo decidir el criterio (con o sin infracción).", "De ellas, las que cumplen.",
                         "Páginas evaluadas después de la revisión.", "Páginas que cumplen después de la revisión.", "Proporción de páginas que cumplen.",
                         "Aporte al puntaje.", "Peso usado en el puntaje.", "Aporte al esfuerzo.", "Peso usado en el esfuerzo.",
                         "A: solo con juicio humano (cuenta únicamente donde hay infracción); B: parcial; C: automático."])
    for fila in wc.iter_rows(min_row=2, min_col=9, max_col=9):
        fila[0].number_format = "0%"
    # ------------------------------------------------------------ Resumen
    wm = wb.create_sheet("Resumen", 1)
    wm.column_dimensions["A"].width = 44
    for col in "BCD":
        wm.column_dimensions[col].width = 20
    wm["A1"], wm["A1"].font = f"Resumen de la revisión: {S.nombre}", Font(bold=True, size=13)
    wm["A3"], wm["A4"] = "Apodo del revisor 1 (sin datos personales)", "Apodo del revisor 2 (opcional)"
    wm["B3"].fill = wm["B4"].fill = ENTRADA
    for c, t in enumerate(["Indicador", "Original", "Con la revisión", "Diferencia"], 1):
        x = wm.cell(6, c, t); x.font, x.fill = Font(bold=True, color="FFFFFF"), ENCABEZADO
    wm["A7"], wm["B7"] = "Puntaje de accesibilidad (0-100)", round(S.puntaje, 4)
    wm["C7"] = f'=IF(SUM(Criterios!$K$2:$K${cf})>0,100*SUM(Criterios!$J$2:$J${cf})/SUM(Criterios!$K$2:$K${cf}),"")'
    wm["A8"], wm["B8"] = "Esfuerzo de corrección (0-100)", round(S.esfuerzo, 4)
    wm["C8"] = f'=IF(SUM(Criterios!$M$2:$M${cf})>0,100*SUM(Criterios!$L$2:$L${cf})/SUM(Criterios!$M$2:$M${cf}),"")'
    wm["A9"], wm["B9"] = "Calificación (estrellas)", S.estrellas
    wm["C9"] = '=IF(C7="","",MAX(0,MIN(5,INT(C7/20))-0.5*INT(C8/20)))'
    for f in (7, 8, 9):
        wm[f"D{f}"] = f'=IF(C{f}="","",C{f}-B{f})'
    for f in (7, 8):
        for col in "BCD":
            wm[f"{col}{f}"].number_format = "0.0"
    wm["A11"], wm["B11"] = "Elementos a revisar", n_items
    wm["A12"], wm["B12"] = "Con veredicto", f'=SUMPRODUCT(--(Revisión!$M$2:$M${ultimo}<>""),--(Revisión!$M$2:$M${ultimo}<>"Desacuerdo"))'
    wm["A13"], wm["B13"] = "En desacuerdo entre revisores", f'=COUNTIF(Revisión!$M$2:$M${ultimo},"Desacuerdo")'
    wm["A14"], wm["B14"] = "Pendientes", "=B11-B12-B13"
    wm["A16"] = ("Los elementos en desacuerdo y los pendientes no modifican el puntaje. Para guardar el resultado en la base de datos y "
                 "generar un comparativo: bot-accesibilidad revisar ARCHIVO.xlsx")
    wm["A16"].alignment = Alignment(wrap_text=True)
    wm.merge_cells("A16:D16"); wm.row_dimensions[16].height = 48
    # ------------------------------------------------------------ Datos (metadatos para importar)
    wd = wb.create_sheet("Datos")
    wd.column_dimensions["A"].width, wd.column_dimensions["B"].width = 28, 70
    wd.column_dimensions["C"].width = 70
    for c, t in enumerate(["Dato", "Valor", "Qué significa"], 1):
        x = wd.cell(1, c, t); x.font, x.fill = Font(bold=True, color="FFFFFF"), GRIS
    filas = [("formato", FORMATO, "Versión del diseño de esta hoja. El comando «revisar» la usa para saber si puede leerla."),
             ("sitio_ejecucion_id", S.sid, "Número interno del sitio en la base de datos de la ejecución. Permite guardar la revisión en el sitio correcto."),
             ("sitio", S.nombre, "Nombre del sitio evaluado."), ("url", S.url, "Dirección inicial del sitio."),
             ("fecha", fecha, "Fecha y hora de la ejecución del bot."), ("version_bot", config.VERSION, "Versión del bot que generó esta hoja."),
             ("puntaje_original", S.puntaje, "Puntaje de accesibilidad antes de la revisión (0 a 100)."),
             ("esfuerzo_original", S.esfuerzo, "Esfuerzo de corrección antes de la revisión (0 a 100; menos es mejor)."),
             ("estrellas_originales", S.estrellas, "Calificación en estrellas antes de la revisión."),
             ("elementos", n_items, "Cantidad de filas de la hoja «Revisión». Sirve para detectar si se borraron filas."),
             ("vinculos", n_vinc, "Cantidad de filas de la hoja «Vínculos». Sirve para detectar cambios accidentales."),
             ("paginas_clave", len(claves), "Cantidad de filas de la hoja «Páginas». Sirve para detectar cambios accidentales.")]
    for r, (k, v, t) in enumerate(filas, 2):
        wd.cell(r, 1, k); wd.cell(r, 2, v); wd.cell(r, 3, t)
    wd["A15"] = "Esta hoja no se edita: el bot la usa para comprobar que el archivo es el original y para guardar la revisión."
    wd["A15"].font = Font(italic=True)
    wd.column_dimensions["A"].width = 26
    _estilo_tecnico(wd, [None, None, None])
    wb._sheets.sort(key=lambda h: HOJAS.index(h.title))
    wb.calculation.fullCalcOnLoad = True
    wb.save(ruta)
    return Path(ruta)


def leer(ruta):
    """Lee una hoja ya llenada. Devuelve (metadatos, Modelo, veredictos, observaciones, apodos)."""
    try:
        wb = load_workbook(ruta, data_only=False)
    except Exception as e:
        raise ErrorHoja(f"No se pudo abrir «{ruta}» como hoja de cálculo ({e})") from e
    falta = [h for h in HOJAS if h not in wb.sheetnames]
    if falta:
        raise ErrorHoja("El archivo no parece una hoja de revisión de este bot; faltan las hojas: " + ", ".join(falta))
    meta = {wb["Datos"].cell(r, 1).value: wb["Datos"].cell(r, 2).value for r in range(2, wb["Datos"].max_row + 1)}
    if meta.get("formato") != FORMATO:
        raise ErrorHoja(f"Formato de hoja no compatible ({meta.get('formato')}); se esperaba {FORMATO}.")
    criterios = [(r[0], float(r[2]), float(r[3]), int(r[4]), int(r[5]), r[13] or "C") for r in wb["Criterios"].iter_rows(min_row=2, max_col=14, values_only=True) if r[0]]
    paginas = {r[0]: (r[3], r[4]) for r in wb["Páginas"].iter_rows(min_row=2, max_col=5, values_only=True) if r[0]}
    vinculos = [(r[0], r[1]) for r in wb["Vínculos"].iter_rows(min_row=2, max_col=2, values_only=True) if r[0]]
    items, veredictos, obs = {}, {}, {}
    for r in wb["Revisión"].iter_rows(min_row=2, max_col=13, values_only=True):
        if not r[0]:
            continue
        items[r[0]] = r[1]
        v1, v2 = (r[8] or "").strip(), (r[10] or "").strip()
        for v in (v1, v2):
            if v and v not in VEREDICTOS:
                raise ErrorHoja(f"Veredicto no válido en {r[0]}: «{v}». Use: {', '.join(VEREDICTOS)}.")
        veredictos[r[0]], obs[r[0]] = (v1, v2), (r[9] or "", r[11] or "")
    if len(items) != meta.get("elementos") or len(vinculos) != meta.get("vinculos") or len(paginas) != meta.get("paginas_clave"):
        raise ErrorHoja("Las hojas «Revisión», «Vínculos» o «Páginas» fueron modificadas (cambió el número de filas); use la hoja original.")
    if any(c not in paginas for _, c in vinculos):
        raise ErrorHoja("La hoja «Vínculos» hace referencia a páginas que no existen; use la hoja original.")
    apodos = tuple((wb["Resumen"][c].value or "").strip() for c in ("B3", "B4"))
    return meta, Modelo(criterios, items, vinculos, paginas), veredictos, obs, apodos
