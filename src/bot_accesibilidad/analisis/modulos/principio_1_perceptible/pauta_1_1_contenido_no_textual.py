"""Pauta 1.1 (Alternativas de texto): TR-1, complemento de axe-core.

axe-core detecta imágenes sin atributo alt; este módulo revisa las que sí lo tienen pero con un valor que no describe nada:
un nombre de archivo (IMG_0231.jpg) o una palabra de relleno («imagen», «foto»). Combina varios factores y no se apoya en una sola señal."""
from bot_accesibilidad.analisis.listas import de as listas_de
from bot_accesibilidad.analisis.modulos import criterio
from bot_accesibilidad.analisis.modulos.utilidades import JS_RUTA_UNICA, nuevo_hallazgo

JS_ALT = "() => {" + JS_RUTA_UNICA + r"""
  const MARC = {{lista:alt_marcador}}, ARCH = {{lista:alt_archivo}}, SEC = {{lista:seccion_otra_unidad}};
  const MIN = {{num:tamano_min_imagen_px}}, TOPE = {{num:max_candidatos_pagina}} * 3;
  const seccionDe = e => { let t = ' ' + location.pathname;
    for (let a = e; a && a.nodeType === 1; a = a.parentElement) {
      t += ' ' + (a.id || '') + ' ' + (typeof a.className === 'string' ? a.className : '') + ' ' + (a.getAttribute('aria-label') || '');
      const h = a.querySelector(':scope > h1,:scope > h2,:scope > h3,:scope > h4'); if (h) t += ' ' + h.textContent; }
    return t; };
  const out = []; let n = 0;
  for (const e of document.querySelectorAll('img[alt],input[type=image][alt],area[alt]')) {
    const alt = (e.getAttribute('alt') || '').trim();
    if (!alt) continue;
    const r = e.getBoundingClientRect();
    if (e.tagName === 'IMG' && (r.width < MIN || r.height < MIN)) continue;
    n++;
    const marcador = alt.replace(new RegExp(MARC.source, 'gi'), '').replace(/[\W_\d]+/g, '') === '';
    const archivo = ARCH.test(alt);
    if (!marcador && !archivo) continue;
    out.push({sel: ruta(e), html: e.outerHTML.slice(0, 300), alt: alt.slice(0, 80), marcador, archivo,
              externa: SEC.test(seccionDe(e)), enlace: !!e.closest('a[href],button')});
  }
  return {n, out: out.slice(0, TOPE)};
}"""


@criterio("TR-1")
def alternativa_con_valor_inutil(page, ctx=None):
    """Imágenes con alt que es un nombre de archivo o una palabra de relleno. Es infracción solo si se combinan los factores: nombre de
    archivo, o palabra de relleno dentro de un enlace o botón, y además fuera de una sección que suele cargar otra unidad (noticias,
    galerías, etc.), donde los nombres genéricos son frecuentes y se deja a revisión."""
    d = page.evaluate(listas_de(page, ctx).aplicar(JS_ALT))
    if d["n"] == 0:
        return "no_aplicable", []
    hs = []
    for o in d["out"]:
        firme = not o["externa"] and (o["archivo"] or (o["marcador"] and o["enlace"]))
        motivo = "es un nombre de archivo" if o["archivo"] else "es una palabra de relleno"
        hs.append(nuevo_hallazgo(
            "TR-1", "violacion" if firme else "incompleto", f"El texto alternativo «{o['alt']}» no describe la imagen: {motivo}",
            o["sel"], o["html"],
            detalle=(f"El alt {motivo}" + (" y la imagen es un enlace o botón" if o["enlace"] and not o["archivo"] else "") + "." +
                     (" Está en una sección que suele publicar otra unidad (noticias, galería...): revise si corresponde." if o["externa"] else "")),
            como_corregir="Describa en pocas palabras lo que muestra la imagen o la acción del enlace; si es decorativa, use alt vacío (alt=\"\")."))
    return ("infraccion" if any(h.tipo == "violacion" for h in hs) else "sin_infraccion"), hs, True
