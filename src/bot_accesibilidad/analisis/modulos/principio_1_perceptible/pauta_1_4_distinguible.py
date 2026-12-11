"""Pauta 1.4 (Distinguible): TR-15 (reflujo a 320 px) y TR-18 (contenido que aparece al pasar el puntero o enfocar)."""
from bot_accesibilidad import config
from bot_accesibilidad.analisis import ubicacion
from bot_accesibilidad.analisis.contexto import Contexto
from bot_accesibilidad.analisis.modulos import criterio
from bot_accesibilidad.analisis.modulos.utilidades import JS_RUTA_UNICA, nuevo_hallazgo
from bot_accesibilidad.analisis.proteccion import Proteccion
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
def reflujo(page, ctx=None):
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


# ------------------------------------------------------------------ TR-18 (1.4.13)
# Elementos que probablemente muestran contenido al pasar el puntero o enfocarlos (menús desplegables, tooltips)
JS_CANDIDATOS = "(max) => {" + JS_RUTA_UNICA + r"""
  window.__botCont = window.__botCont || 0; window.__botMapa = window.__botMapa || new Map();
  const vis = e => { const r = e.getBoundingClientRect(), cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none' && +cs.opacity > 0.05; };
  const oculto = e => { const cs = getComputedStyle(e); return cs.display === 'none' || cs.visibility === 'hidden' || +cs.opacity < 0.05 || e.getBoundingClientRect().height === 0; };
  const puntaje = e => { let p = 0;
    if (e.matches('[aria-haspopup],[aria-expanded]')) p += 3;
    if (e.matches('[aria-describedby],[data-tooltip],[data-toggle=tooltip],[data-bs-toggle=tooltip]')) p += 3;
    const otros = [...e.children, e.nextElementSibling].filter(Boolean);
    if (otros.some(h => oculto(h) && (h.textContent.trim().length > 0 || h.querySelector('a,button')))) p += 2;
    return p; };
  const todos = []; let n = 0;
  for (const e of document.body.querySelectorAll('a,button,li,span,div,[role=button],[role=menuitem],[tabindex]')) {
    if (++n > 3000) break;
    if (!vis(e)) continue;
    const s = puntaje(e); if (s) todos.push([s, e]);
  }
  todos.sort((a, b) => b[0] - a[0]);
  const elegidos = [];
  for (const [s, e] of todos) { if (elegidos.some(x => x.contains(e) || e.contains(x))) continue; elegidos.push(e); if (elegidos.length >= max) break; }
  window.__botHover = elegidos;
  return {total: todos.length, items: elegidos.map(e => ({sel: ruta(e), html: e.outerHTML.slice(0, 500)}))};
}"""

JS_AUXILIARES = r"""
  window.__botCont = window.__botCont || 0; window.__botMapa = window.__botMapa || new Map();
  const idDe = e => { if (!e.__botId) { e.__botId = ++window.__botCont; window.__botMapa.set(e.__botId, e); } return e.__botId; };
  const vis = e => { const r = e.getBoundingClientRect(), cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none' && +cs.opacity > 0.05; };
"""
# identificadores de los elementos visibles alrededor del candidato (su contenedor y los tooltips o menús del documento)
JS_VISIBLES = "(i) => {" + JS_AUXILIARES + r"""
  const cand = window.__botHover[i], cont = cand.parentElement || cand, ids = new Set();
  const lista = [...cont.querySelectorAll('*'), ...document.querySelectorAll('[role=tooltip],[role=menu],[role=listbox],[role=dialog],[class*=tooltip],[class*=popover],[class*=dropdown],[class*=submenu]')];
  for (const e of lista) if (vis(e)) ids.add(idDe(e));
  return [...ids];
}"""
JS_INFO = "(ids) => {" + JS_AUXILIARES + r"""
  return ids.map(id => window.__botMapa.get(id)).filter(e => e && vis(e)).map(e => { const r = e.getBoundingClientRect();
    return {id: e.__botId, area: r.width * r.height, cx: r.x + r.width / 2, cy: r.y + r.height / 2, texto: e.textContent.trim().length, enlaces: e.querySelectorAll('a,button').length}; });
}"""
JS_CENTRAR = r"""(i) => { const e = window.__botHover[i]; e.scrollIntoView({block: 'center', inline: 'center', behavior: 'instant'});
  const r = e.getBoundingClientRect(); return {x: r.x + r.width / 2, y: r.y + r.height / 2}; }"""


def _nuevo(page, antes, i):
    """Contenido significativo que apareció respecto del estado anterior."""
    nuevos = set(page.evaluate(JS_VISIBLES, i)) - antes
    return [x for x in page.evaluate(JS_INFO, list(nuevos)) if x["area"] >= 100 and (x["texto"] or x["enlaces"])] if nuevos else []


@criterio("TR-18")
def contenido_al_pasar_el_puntero(page, ctx=None):
    """Prueba hasta HOVER_MAX_ELEMENTOS elementos que muestran contenido al pasar el puntero o enfocarlos: ese contenido debe poder
    cerrarse con Escape y recorrerse con el puntero sin desaparecer. Solo se mueve el puntero y se pulsa Escape (nunca se hace clic)."""
    ctx = ctx or Contexto(page)
    if not ctx.interaccion:
        return "no_evaluable", []
    cand = page.evaluate(JS_CANDIDATOS, config.HOVER_MAX_ELEMENTOS)
    if not cand["items"]:
        return "no_aplicable", []
    hs, probados = [], 0

    def falla(it, texto, detalle):
        hs.append(nuevo_hallazgo("TR-18", "violacion", texto, it["sel"], it["html"], detalle=detalle,
                                 como_corregir="El contenido adicional debe poder cerrarse con Escape, poder recorrerse con el puntero y mantenerse visible."))

    with Proteccion(page):
        for i, it in enumerate(cand["items"]):
            if ctx.debe_saltar():
                break
            probados += 1
            pos = page.evaluate(JS_CENTRAR, i)
            antes = set(page.evaluate(JS_VISIBLES, i))
            page.mouse.move(pos["x"], pos["y"])
            page.wait_for_timeout(200)
            nuevo = _nuevo(page, antes, i)
            if nuevo:
                grande = max(nuevo, key=lambda x: x["area"])
                page.keyboard.press("Escape")
                page.wait_for_timeout(120)
                if page.evaluate(JS_INFO, [x["id"] for x in nuevo]):
                    falla(it, "El contenido que aparece al pasar el puntero no se puede cerrar con Escape",
                          "Sigue visible tras pulsar Escape (salvo que no tape otro contenido, el criterio exige poder descartarlo).")
                page.mouse.move(0, 0)
                page.wait_for_timeout(150)
                page.mouse.move(pos["x"], pos["y"])
                page.wait_for_timeout(200)
                visible = page.evaluate(JS_INFO, [grande["id"]])
                if visible:
                    page.mouse.move(visible[0]["cx"], visible[0]["cy"], steps=8)
                    page.wait_for_timeout(200)
                    if not page.evaluate(JS_INFO, [grande["id"]]):
                        falla(it, "El contenido que aparece desaparece al mover el puntero sobre él",
                              "El usuario no puede pasar el puntero sobre el contenido adicional para leerlo con ampliación de pantalla.")
            page.mouse.move(0, 0)
            page.wait_for_timeout(100)
            antes = set(page.evaluate(JS_VISIBLES, i))  # ahora, al enfocar
            page.evaluate("(i) => window.__botHover[i].focus({preventScroll: true})", i)
            page.wait_for_timeout(150)
            if _nuevo(page, antes, i):
                page.keyboard.press("Escape")
                page.wait_for_timeout(120)
                if _nuevo(page, antes, i):
                    falla(it, "El contenido que aparece al enfocar no se puede cerrar con Escape", "Sigue visible tras pulsar Escape.")
            page.evaluate("() => { if (document.activeElement) document.activeElement.blur(); }")
    if probados == 0:
        return "no_evaluable", []
    return ("infraccion" if hs else "sin_infraccion"), hs, True  # solo se prueba una muestra y no se verifica la persistencia
