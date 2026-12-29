"""Pauta 1.4 (Distinguible): TR-11 (color como único medio), TR-14 (texto al 200 %), TR-15 (reflujo a 320 px), TR-16 (contraste de componentes),
TR-17 (espaciado del texto), TR-54 (imágenes de texto) y TR-18 (contenido que aparece al pasar el puntero o enfocar)."""
from bot_accesibilidad.analisis.listas import de as listas_de
from bot_accesibilidad import config
from bot_accesibilidad.analisis import ubicacion
from bot_accesibilidad.analisis.contexto import Contexto
from bot_accesibilidad.analisis.modulos import criterio
from bot_accesibilidad.analisis.modulos.utilidades import JS_ESTILO, JS_RUTA_UNICA, nuevo_hallazgo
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


# ------------------------------------------------------------------ TR-12: control del audio
JS_CONTROL_AUDIO = r"""() => {
  const t = x => ((x.getAttribute('aria-label') || '') + ' ' + (x.title || '') + ' ' + (x.textContent || '')).trim();
  const CTRL = {{lista:control_audio}};
  return [...document.querySelectorAll('button,[role=button],a,input[type=button],input[type=checkbox],input[type=range]')]
    .filter(x => { const r = x.getBoundingClientRect(); return r.width > 1 && r.height > 1 && CTRL.test(t(x)); }).length;
}"""


@criterio("TR-12")
def control_del_audio(page, ctx=None):
    """Audio que se inicia solo con sonido (atributo `autoplay` sin `muted`, o reproductor incrustado con autoplay=1 sin silencio) y que
    dura más de 3 s: debe tener controles o un botón visible para pausarlo o silenciarlo. Complementa la regla `no-autoplay-audio` de
    axe-core, que solo mide medios con duración conocida. Si la duración se desconoce, queda para revisión (sujeto a revisión)."""
    from bot_accesibilidad.analisis.modulos.principio_1_perceptible.pauta_1_2_multimedia_dependiente_del_tiempo import (
        _h, _mayuscula, _nombre_medio, inventario)
    medios = [m for m in inventario(page, ctx) if m["tipo"] in ("audio", "video", "tercero")]
    if not medios:
        return "no_aplicable", []
    botones = page.evaluate(listas_de(page, ctx).aplicar(JS_CONTROL_AUDIO))
    hs, auto = [], 0
    for m in medios:
        suena = (m["autoplay"] or m["reproduciendo"]) and not m["silencio"]
        if not suena or (m["duracion"] is not None and m["duracion"] <= 3):
            continue
        auto += 1
        if m["tipo"] == "tercero":  # los reproductores de terceros traen sus propios controles; lo dudoso es que arranquen con sonido
            hs.append(_h("TR-12", "incompleto", f"El {_nombre_medio(m)} se inicia solo, con sonido", m,
                         "La dirección incluye autoplay=1 y no pide silencio (mute=1).",
                         "Evite el inicio automático con sonido; si es indispensable, inicie en silencio (mute=1)."))
        elif not m["controles"] and botones == 0:
            hs.append(_h("TR-12", "violacion", f"{_mayuscula(_nombre_medio(m))} que suena solo, sin controles ni un botón para pausarlo o silenciarlo", m,
                         "Tiene autoplay, no está silenciado y la página no muestra controles de pausa, detención ni volumen." +
                         (f" Dura {m['duracion']} s." if m["duracion"] else " No se pudo conocer su duración."),
                         "Agregue el atributo controls o un botón visible al comienzo de la página que lo pause o silencie; mejor aún, no lo inicie automáticamente."))
    return ("infraccion" if any(h.tipo == "violacion" for h in hs) else "sin_infraccion"), hs


# ------------------------------------------------------------------ TR-11: información solo por color
JS_COLOR = "() => {" + JS_RUTA_UNICA + r"""
  const TOPE = {{num:max_candidatos_pagina}}, out = [];
  const vis = e => { const r = e.getBoundingClientRect(), cs = getComputedStyle(e); return r.width >= 6 && r.height >= 6 && cs.visibility !== 'hidden' && cs.display !== 'none'; };
  for (const e of document.querySelectorAll('a[href],button,[role=button],[role=link],[onclick]')) {
    if (out.length >= TOPE) break;
    if (!vis(e)) continue;
    const nombre = (e.getAttribute('aria-label') || e.getAttribute('title') || e.getAttribute('aria-labelledby') || e.textContent || '').trim();
    if (nombre || e.querySelector('img,svg,canvas,input,i,[class*=icon],[class*=fa-]')) continue;
    const cs = getComputedStyle(e), m = cs.backgroundColor.match(/[\d.]+/g);
    if (!m || (m.length > 3 && +m[3] === 0)) continue;
    out.push({sel: ruta(e), html: e.outerHTML.slice(0, 300), color: cs.backgroundColor,
              hermanos: [...e.parentElement.children].filter(h => h !== e && h.tagName === e.tagName && !(h.textContent || '').trim()).length});
  }
  return out;
}"""


@criterio("TR-11")
def uso_del_color(page, ctx=None):
    """Controles sin texto ni ícono que solo se distinguen por su color de fondo (muestras de color, «pastillas»). Si el color es lo único que
    diferencia un control de otro, quien no percibe colores no puede saber qué hace cada uno. El resto del criterio lo cubre axe-core
    (`link-in-text-block`); la información transmitida solo con color en otros contextos requiere revisión humana."""
    cand = page.evaluate(listas_de(page, ctx).aplicar(JS_COLOR))
    hs = [nuevo_hallazgo("TR-11", "incompleto", "Control sin texto que solo se distingue por su color", c["sel"], c["html"],
                         detalle=f"Tiene fondo de color ({c['color']}) y ningún texto, ícono ni nombre accesible." +
                                 (f" Hay {c['hermanos']} controles iguales a su lado, que solo cambian de color." if c["hermanos"] else ""),
                         como_corregir="Agregue un texto o un nombre accesible (aria-label) que diga qué hace o qué representa, además del color.") for c in cand]
    return "sin_infraccion", hs, True


# ------------------------------------------------------------------ TR-14 y TR-17: texto recortado al ampliar o espaciar
JS_RECORTES = "() => {" + JS_RUTA_UNICA + r"""
  const MIN = {{num:alto_min_recorte_px}}, out = [];
  for (const e of document.body.querySelectorAll('*')) {
    const cs = getComputedStyle(e);
    if (!/hidden|clip/.test(cs.overflowY) || cs.display === 'none' || cs.display === 'inline') continue;
    if (e.clientHeight < 10 || e.scrollHeight <= e.clientHeight + MIN) continue;  // colapsados (acordeones) no cuentan
    if ((e.textContent || '').trim().length < 10) continue;
    const puntos = cs.textOverflow === 'ellipsis' || (cs.webkitLineClamp && cs.webkitLineClamp !== 'none');
    out.push({sel: ruta(e), html: e.outerHTML.slice(0, 300), puntos, extra: e.scrollHeight - e.clientHeight});
  }
  return out.slice(0, 60);
}"""
BASE = {"width": 1280, "height": 720}


def _nuevos_recortes(antes, despues):
    vistos = {a["sel"] for a in antes}
    return [d for d in despues if d["sel"] not in vistos]


@criterio("TR-14", fase="final")
def texto_ampliado(page, ctx=None):
    """Simula ampliar el texto al 200 % (la ventana se reduce a la mitad del ancho, que produce el mismo diseño) y señala el texto que queda
    recortado y no lo estaba antes: altura fija con desbordamiento oculto (infracción) o recorte con puntos suspensivos (revisión)."""
    lis = listas_de(page, ctx)
    ancho = lis.numero("zoom_texto_ancho_px")
    page.set_viewport_size(BASE)
    page.wait_for_timeout(250)
    antes = page.evaluate(lis.aplicar(JS_RECORTES))
    try:
        page.set_viewport_size({"width": ancho, "height": BASE["height"] // 2})
        page.wait_for_timeout(500)
        despues = page.evaluate(lis.aplicar(JS_RECORTES))
    finally:
        page.set_viewport_size(BASE)
    hs = [nuevo_hallazgo("TR-14", "incompleto" if r["puntos"] else "violacion",
                         "Al ampliar el texto al 200 %, parte del texto queda " + ("cortado con puntos suspensivos" if r["puntos"] else "oculta"),
                         r["sel"], r["html"], detalle=f"El contenedor tiene {r['extra']} px de texto fuera de su altura y oculta el resto.",
                         como_corregir="No fije la altura del contenedor; use altura mínima (min-height) para que crezca con el texto.") for r in _nuevos_recortes(antes, despues)]
    return ("infraccion" if any(h.tipo == "violacion" for h in hs) else "sin_infraccion"), hs, True


CSS_ESPACIADO = "* { line-height: 1.5 !important; letter-spacing: 0.12em !important; word-spacing: 0.16em !important; } p { margin-bottom: 2em !important; }"
JS_PONER_CSS = "(css) => { const s = new CSSStyleSheet(); s.replaceSync(css); window.__botHoja = s; document.adoptedStyleSheets = [...document.adoptedStyleSheets, s]; }"
JS_QUITAR_CSS = "() => { document.adoptedStyleSheets = document.adoptedStyleSheets.filter(s => s !== window.__botHoja); }"


@criterio("TR-17", fase="final")
def espaciado_del_texto(page, ctx=None):
    """Aplica los espaciados mínimos que WCAG exige tolerar (interlineado 1,5, letras 0,12, palabras 0,16 y párrafos 2 veces el tamaño) con una hoja de estilo
    temporal (no está sujeta a las restricciones de contenido de la página) y señala el texto que queda recortado y no lo estaba."""
    lis = listas_de(page, ctx)
    page.set_viewport_size(BASE)
    page.wait_for_timeout(250)
    antes = page.evaluate(lis.aplicar(JS_RECORTES))
    try:
        page.evaluate(JS_PONER_CSS, CSS_ESPACIADO)
        page.wait_for_timeout(300)
        despues = page.evaluate(lis.aplicar(JS_RECORTES))
    finally:
        page.evaluate(JS_QUITAR_CSS)
    hs = [nuevo_hallazgo("TR-17", "incompleto" if r["puntos"] else "violacion",
                         "Al aumentar el espaciado del texto, parte del texto queda " + ("cortado con puntos suspensivos" if r["puntos"] else "oculta"),
                         r["sel"], r["html"], detalle=f"Con interlineado 1,5 y espaciado ampliado, {r['extra']} px de texto quedan fuera de la altura del contenedor.",
                         como_corregir="No fije la altura ni el ancho de los contenedores de texto; deje que crezcan con el contenido.") for r in _nuevos_recortes(antes, despues)]
    return ("infraccion" if any(h.tipo == "violacion" for h in hs) else "sin_infraccion"), hs, True


# ------------------------------------------------------------------ TR-16: contraste de campos de formulario
JS_CONTRASTE_COMPONENTES = "() => {" + JS_RUTA_UNICA + JS_ESTILO + r"""
  const RAZ = {{num:razon_contraste_componentes}}, TOPE = {{num:max_candidatos_pagina}} * 3, out = [];
  const rgba = s => { const m = (s || '').match(/[\d.]+/g); return m ? [+m[0], +m[1], +m[2], m.length > 3 ? +m[3] : 1] : [0, 0, 0, 0]; };
  const lum = c => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
  const contraste = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  let n = 0;
  const campos = 'input:not([type=hidden]):not([type=checkbox]):not([type=radio]):not([type=submit]):not([type=button]):not([type=reset]):not([type=image]):not([type=file]),select,textarea';
  for (const e of document.querySelectorAll(campos)) {
    const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
    if (r.width < 10 || r.height < 10 || cs.visibility === 'hidden' || cs.display === 'none') continue;
    n++;
    const fp = fondo(e.parentElement || e);
    if (!fp) { if (out.length < TOPE) out.push({sel: ruta(e), html: e.outerHTML.slice(0, 300), tipo: 'imagen'}); continue; }
    const lados = ['Top', 'Right', 'Bottom', 'Left'].map(s => ({w: parseFloat(cs['border' + s + 'Width']) || 0, st: cs['border' + s + 'Style'], c: rgba(cs['border' + s + 'Color'])}));
    const borde = lados.filter(l => l.w > 0 && !/none|hidden/.test(l.st) && l.c[3] > 0);
    const propio = rgba(cs.backgroundColor);
    const ratioB = borde.length ? Math.max(...borde.map(l => contraste(l.c, fp))) : 0;
    const ratioF = propio[3] > 0 ? contraste(propio, fp) : 0;
    if (ratioB >= RAZ || ratioF >= RAZ || (cs.boxShadow && cs.boxShadow !== 'none') || (cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) > 0)) continue;
    if (out.length < TOPE) out.push({sel: ruta(e), html: e.outerHTML.slice(0, 300), tipo: borde.length ? 'borde' : 'sin_limite', ratio: Math.round(Math.max(ratioB, ratioF) * 100) / 100});
  }
  return {n, out};
}"""


@criterio("TR-16")
def contraste_de_componentes(page, ctx=None):
    """Los campos de formulario deben distinguirse del fondo con un contraste de al menos 3:1 (borde o relleno). El fondo se calcula subiendo por
    los elementos contenedores hasta el primero con color (y, si no, el fondo de la página o blanco). Si hay imagen o degradado detrás, queda para revisión."""
    d = page.evaluate(listas_de(page, ctx).aplicar(JS_CONTRASTE_COMPONENTES))
    if d["n"] == 0:
        return "no_aplicable", []
    hs = []
    for c in d["out"]:
        if c["tipo"] == "imagen":
            hs.append(nuevo_hallazgo("TR-16", "incompleto", "No se pudo calcular el contraste de un campo: hay una imagen o degradado detrás", c["sel"], c["html"],
                                     detalle="Mida el contraste del borde del campo con el fondo a mano.", como_corregir="Use un borde de al menos 3:1 respecto del fondo."))
        elif c["tipo"] == "borde":
            hs.append(nuevo_hallazgo("TR-16", "violacion", f"El borde del campo tiene poco contraste con el fondo ({c['ratio']}:1, se exige 3:1)", c["sel"], c["html"],
                                     detalle="Ni el borde ni el relleno del campo alcanzan el contraste mínimo de 3:1 con el fondo que lo rodea.",
                                     como_corregir="Oscurezca el borde del campo hasta alcanzar al menos 3:1 con el fondo."))
        else:
            hs.append(nuevo_hallazgo("TR-16", "incompleto", "El campo no tiene un borde ni un relleno que lo distinga del fondo", c["sel"], c["html"],
                                     detalle="No se encontró borde, relleno, sombra ni contorno. Verifique que se reconozca dónde escribir.",
                                     como_corregir="Dele al campo un borde o un relleno con contraste de al menos 3:1."))
    return ("infraccion" if any(h.tipo == "violacion" for h in hs) else "sin_infraccion"), hs, True


# ------------------------------------------------------------------ TR-54: imágenes de texto
JS_IMAGEN_TEXTO = "() => {" + JS_RUTA_UNICA + r"""
  const LOGO = {{lista:logotipo}}, NOM = {{lista:imagen_texto_nombre}}, MINP = {{num:palabras_min_alt_imagen_texto}}, TOPE = {{num:max_candidatos_pagina}};
  const out = []; let n = 0;
  for (const e of document.querySelectorAll('img,input[type=image]')) {
    const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
    if (r.width < 30 || r.height < 12 || cs.visibility === 'hidden' || cs.display === 'none') continue;
    n++;
    const alt = (e.getAttribute('alt') || '').trim(), nombre = ((e.currentSrc || e.src || '').split('?')[0].split('/').pop() || '');
    if (LOGO.test(alt + ' ' + nombre + ' ' + (typeof e.className === 'string' ? e.className : '') + ' ' + e.id)) continue;
    const frase = alt.split(/\s+/).filter(w => /[a-zñáéíóú]{2,}/i.test(w)).length >= MINP;
    if ((frase || (NOM.test(nombre) && alt)) && out.length < TOPE) out.push({sel: ruta(e), html: e.outerHTML.slice(0, 300), alt: alt.slice(0, 100), tipo: frase ? 'frase' : 'nombre'});
  }
  for (const e of document.querySelectorAll('a,button,h1,h2,h3,h4,h5,h6,p,span,li')) {
    if (out.length >= TOPE) break;
    const cs = getComputedStyle(e);
    if (!cs.backgroundImage.startsWith('url') || !(e.textContent || '').trim()) continue;
    if (parseFloat(cs.textIndent) <= -500 || parseFloat(cs.fontSize) === 0)
      out.push({sel: ruta(e), html: e.outerHTML.slice(0, 300), alt: e.textContent.trim().slice(0, 100), tipo: 'fondo'});
  }
  return {n, out};
}"""


@criterio("TR-54")
def imagenes_de_texto(page, ctx=None):
    """Señala imágenes que probablemente contienen texto: alt largo en forma de frase, nombre de archivo de banner o título, y texto ocultado con
    una imagen de fondo. Los logotipos se excluyen. Sin reconocimiento de texto (OCR) el bot no ve el contenido de la imagen: solo marca candidatos."""
    d = page.evaluate(listas_de(page, ctx).aplicar(JS_IMAGEN_TEXTO))
    if d["n"] == 0 and not d["out"]:
        return "no_aplicable", []
    detalles = {"frase": "El texto alternativo es una frase completa, típico de una imagen que contiene texto.",
                "nombre": "El nombre del archivo sugiere un banner, título o cartel.",
                "fondo": "El texto real está oculto (sangría negativa o tamaño cero) y se muestra una imagen de fondo en su lugar."}
    hs = [nuevo_hallazgo("TR-54", "incompleto", f"Posible imagen de texto: «{c['alt']}»" if c["alt"] else "Posible imagen de texto", c["sel"], c["html"],
                         detalle=detalles[c["tipo"]] + " Abra la imagen y verifique si el texto podría escribirse como texto real.",
                         como_corregir="Escriba el texto como texto real con CSS; use imágenes de texto solo si son un logotipo o su aspecto es esencial.") for c in d["out"]]
    return "sin_infraccion", hs, True
