"""Pauta 2.5 (Modalidades de entrada).

TR-37 (tamaño de objetivo mínimo, 24 px) NO tiene módulo propio: lo evalúa la regla `target-size` de axe-core, que aplica las
excepciones oficiales de espaciado y de enlaces en línea. Un módulo propio sobre-detectaba (marcaba controles pequeños pero
suficientemente separados). Aquí solo se implementa TR-60 (tamaño de objetivo, 44 px, nivel AAA).
"""
from bot_accesibilidad.analisis.modulos import criterio
from bot_accesibilidad.analisis.modulos.utilidades import JS_RUTA_UNICA
from bot_accesibilidad.analisis.privacidad import limpiar_html
from bot_accesibilidad.modelos import Hallazgo

JS_OBJETIVOS = r"""(min) => {
  const sel = 'a[href],button,input:not([type=hidden]),select,textarea,summary,[role=button],[role=link],[role=checkbox],[role=radio],[role=tab],[role=menuitem],[role=switch]';
""" + JS_RUTA_UNICA + r"""
  // excepción "en línea": el objetivo está dentro de una frase o su tamaño lo fija la línea de texto
  // (aplica a enlaces; un campo de formulario dentro de un <label> con texto no es un objetivo «en línea»)
  const enFrase = e => getComputedStyle(e).display === 'inline' ||
    ((e.tagName === 'A' || e.getAttribute('role') === 'link') &&
     [...e.parentNode.childNodes].some(n => n.nodeType === 3 && n.textContent.trim().length > 0));
  let n = 0; const out = [];
  for (const e of document.querySelectorAll(sel)) {
    if (e.disabled || e.getAttribute('aria-disabled') === 'true') continue;
    const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
    if (r.width <= 1 || r.height <= 1 || cs.visibility === 'hidden' || cs.display === 'none') continue;  // incluye texto solo para lectores
    if (r.right + scrollX <= 0 || r.bottom + scrollY <= 0) continue;  // fuera de la página (p. ej. «saltar al contenido» oculto)
    if (enFrase(e)) continue;
    const tipo = (e.type || '').toLowerCase();
    if ((tipo === 'checkbox' || tipo === 'radio') && cs.appearance !== 'none') continue;  // excepción: control dibujado por el navegador
    let caja = r;  // en casillas y opciones, la etiqueta asociada también es parte del objetivo
    if (e.labels && e.labels[0]) { const l = e.labels[0].getBoundingClientRect(); if (l.width * l.height > r.width * r.height) caja = l; }
    n++;
    if (caja.width < min || caja.height < min)
      out.push({sel: ruta(e), html: e.outerHTML, w: Math.round(caja.width), h: Math.round(caja.height)});
  }
  return {n, out: out.slice(0, 100)};
}"""


@criterio("TR-60")
def tamano_objetivo(page, ctx=None):
    """44x44 px. Sin excepción por espaciado (a diferencia del nivel AA). Las excepciones «equivalente» y «esencial»
    requieren juicio humano, por eso el criterio queda sujeto a revisión."""
    d = page.evaluate(JS_OBJETIVOS, 44)
    if d["n"] == 0:
        return "no_aplicable", []
    hs = [Hallazgo(tipo="violacion", regla="modulo_TR-60", descripcion="Objetivo de puntero menor a 44x44 px",
                   selector=o["sel"] or "no disponible", fragmento=limpiar_html(o["html"]),
                   detalle=f"Mide {o['w']}×{o['h']} px; el mínimo es 44×44 px.",
                   como_corregir="Aumente el área interactiva a al menos 44x44 px, o ofrezca un control equivalente que sí lo cumpla.")
          for o in d["out"]]
    return ("infraccion" if hs else "sin_infraccion"), hs, True
