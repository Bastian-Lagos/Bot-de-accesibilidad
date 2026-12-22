"""Genera, para cada sitio evaluado, la guía de revisión manual (PDF) y su hoja de cálculo."""
from bot_accesibilidad.reportes.revision import datos, pdf, xlsx


def _nombre(S):
    return "".join(c if c.isalnum() else "_" for c in S.base)


def generar(sitios, matriz, dir_rep, fecha):
    """Devuelve las rutas creadas en <dir_rep>/revision_manual. La guía es obligatoria para todo sitio con páginas evaluadas;
    la hoja de cálculo solo se crea si hay elementos que revisar."""
    from bot_accesibilidad.reportes.componentes import ruta_unica
    carpeta = dir_rep / "revision_manual"
    trabajos, rutas = [], []
    for S in sitios:
        if S.puntaje is None:
            continue
        d = datos.construir(S, matriz)
        carpeta.mkdir(parents=True, exist_ok=True)
        base = f"revision_{_nombre(S)}_{fecha}"
        ruta_pdf = ruta_unica(carpeta, base + ".pdf")
        trabajos.append((ruta_pdf, pdf.html_guia(d, matriz, fecha)))
        rutas.append(ruta_pdf)
        if d.items:
            rutas.append(xlsx.crear(ruta_pdf.with_suffix(".xlsx"), d, matriz, fecha))
    if trabajos:
        pdf.escribir_pdfs(trabajos)
    return rutas
