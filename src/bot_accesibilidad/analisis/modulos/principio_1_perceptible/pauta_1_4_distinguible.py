"""Pauta 1.4 (Distinguible): TR-15 (reflujo del contenido a 320 px)."""
from bot_accesibilidad.analisis import ubicacion
from bot_accesibilidad.analisis.modulos import criterio
from bot_accesibilidad.analisis.modulos.utilidades import JS_RUTA_UNICA
from bot_accesibilidad.analisis.privacidad import limpiar_html
from bot_accesibilidad.modelos import Hallazgo

# Si la página se desplaza horizontalmente a 320 px, identifica los elementos que la ensanchan (solo los más externos).
# No cuentan: elementos fijos, los contenidos dentro de un contenedor con su propio desplazamiento o recorte que sí cabe,
# ni los de dos dimensiones (tablas, imágenes, mapas, video...), que WCAG exceptúa y quedan para revisión manual.
JS_REFLUJO = r"""() => {
  const de = document.documentElement, vw = de.clientWidth, sw = de.scrollWidth;
  if (sw <= vw + 1) return {desborda: false, vw, sw, culpables: []};
  const EXENTO = ['TABLE', 'IMG', 'PICTURE', 'VIDEO', 'CANVAS', 'SVG', 'IFRAME', 'OBJECT', 'EMBED', 'PRE'];
""" + JS_RUTA_UNICA + r"""
  const cand = new Set();
  for (const e of document.body.querySelectorAll('*')) {
    const r = e.getBoundingClientRect();
    if (!r.width || !r.height || r.right <= vw + 1) continue;
    const cs = getComputedStyle(e);
    if (cs.position === 'fixed' || cs.display === 'none') continue;
    let contenido = false;
    for (let p = e.parentElement; p && p !== document.body; p = p.parentElement) {
      if (/(auto|scroll|hidden|clip)/.test(getComputedStyle(p).overflowX) && p.getBoundingClientRect().right <= vw + 1) { contenido = true; break; }
    }
    if (!contenido) cand.add(e);
  }
  const externos = [...cand].filter(e => { for (let p = e.parentElement; p; p = p.parentElement) if (cand.has(p)) return false; return true; });
  const culpables = externos.map(e => { const r = e.getBoundingClientRect(), tag = e.tagName.toUpperCase();
    return {sel: ruta(e), derecha: Math.round(r.right), ancho: Math.round(r.width), exento: EXENTO.includes(tag),
            visible: getComputedStyle(e).visibility !== 'hidden', html: e.outerHTML.slice(0, 500)}; });
  culpables.sort((a, b) => b.derecha - a.derecha);
  return {desborda: true, vw, sw, culpables: culpables.slice(0, 20)};
}"""


def _hallazgo(c, d, tipo):
    detalle = f"Llega hasta {c['derecha']} px y mide {c['ancho']} px de ancho; la ventana de prueba mide {d['vw']} px."
    if not c["visible"]:
        detalle += " El elemento no es visible, pero ensancha la página."
    if tipo == "incompleto":
        detalle += " Es contenido de dos dimensiones (tabla, imagen, video...): WCAG lo exceptúa si necesita ese ancho; revisar a mano."
    return Hallazgo(tipo=tipo, regla="modulo_TR-15", selector=c["sel"] or "no disponible", fragmento=limpiar_html(c["html"]),
                    descripcion="El elemento ensancha la página a 320 px de ancho", detalle=detalle,
                    como_corregir="Use anchos relativos (por ejemplo max-width: 100%) o un contenedor con su propio desplazamiento.")


@criterio("TR-15", fase="final")  # cambia el tamaño de la ventana: debe ejecutarse al final
def reflujo(page):
    """A 320 px de ancho el contenido no debe obligar a desplazarse horizontalmente. Se señalan los elementos causantes."""
    page.set_viewport_size({"width": 320, "height": 640})
    page.wait_for_timeout(800)
    d = page.evaluate(JS_REFLUJO)
    if not d["desborda"]:
        return "sin_infraccion", []
    reales = [_hallazgo(c, d, "violacion") for c in d["culpables"] if not c["exento"]]
    exentos = [_hallazgo(c, d, "incompleto") for c in d["culpables"] if c["exento"]]
    if reales:
        ubicacion.describir_hallazgos(page, reales)
        return "infraccion", reales + exentos, bool(exentos)
    if exentos:  # solo contenido de dos dimensiones: posible excepción, requiere revisión manual
        return "sin_infraccion", exentos, True
    return "infraccion", [Hallazgo(
        tipo="violacion", regla="modulo_TR-15", selector="html", ubicacion="Toda la página",
        descripcion="La página se desplaza horizontalmente a 320 px de ancho",
        detalle=f"La página mide {d['sw']} px en una ventana de {d['vw']} px, pero no se identificó un elemento causante "
                "(puede deberse a márgenes negativos o pseudo-elementos).")]
