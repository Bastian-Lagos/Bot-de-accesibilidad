"""Pauta 2.5 (Modalidades de entrada).

TR-37 (tamaño de objetivo mínimo, 24 px) NO tiene módulo propio: lo evalúa la regla `target-size` de axe-core, que aplica las
excepciones oficiales de espaciado y de enlaces en línea. Un módulo propio sobre-detectaba (marcaba controles pequeños pero
suficientemente separados). Aquí se implementan TR-60 (tamaño de objetivo, 44 px, nivel AAA) y las señales estáticas de TR-32 (gestos), TR-33 (cancelación del puntero),
TR-35 (movimiento del dispositivo) y TR-36 (arrastre): el bot nunca hace clic, arrastra ni mueve el dispositivo, por lo que lee el código y los
escuchas de eventos de la página y deja el resto a revisión humana.
"""
from bot_accesibilidad.analisis.listas import de as listas_de
from bot_accesibilidad.analisis.modulos import criterio
from bot_accesibilidad.analisis.modulos.utilidades import JS_RUTA_UNICA, nuevo_hallazgo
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


# ------------------------------------------------------------------ TR-32, 33, 35 y 36: gestos, cancelación, movimiento y arrastre
_JS_BASE = JS_RUTA_UNICA + r"""
  const TOPE = {{num:max_candidatos_pagina}};
  const vis = e => { const r = e.getBoundingClientRect(), cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none'; };
  const esc = (window.__botEscuchas || []).filter(x => x[1] instanceof Element);
  const marca = e => ((typeof e.className === 'string' ? e.className : '') + ' ' + (e.id || '') + ' ' + (e.getAttribute('src') || '') + ' ' + (e.getAttribute('data-widget') || ''));
"""
JS_GESTOS = "() => {" + _JS_BASE + r"""
  const VIS = {{lista:visor_gestos}}, ALT = {{lista:control_alternativo}}, out = [], vistos = new Set();
  const tiene = c => [...c.querySelectorAll('button,a,[role=button],input[type=button]')].some(b => ALT.test((b.getAttribute('aria-label') || '') + ' ' + (b.title || '') + ' ' + (b.textContent || '') + ' ' + marca(b)));
  for (const e of document.querySelectorAll('div,section,iframe,ul,figure,main')) {
    if (out.length >= TOPE) break;
    if (!VIS.test(marca(e)) || !vis(e) || (e.parentElement && e.parentElement.closest('div,section,iframe,ul,figure') && VIS.test(marca(e.parentElement.closest('div,section,iframe,ul,figure')))) ) continue;
    const alt = e.tagName === 'IFRAME' ? false : tiene(e);
    out.push({sel: ruta(e), html: e.outerHTML.slice(0, 300), tipo: 'visor', alt});
    vistos.add(e);
  }
  for (const [tipo, obj] of esc) {
    if (out.length >= TOPE) break;
    if (!['gesturestart', 'gesturechange'].includes(tipo) || vistos.has(obj) || !vis(obj)) continue;
    vistos.add(obj); out.push({sel: ruta(obj), html: obj.outerHTML.slice(0, 300), tipo: 'gesto', alt: false});
  }
  return out;
}"""


@criterio("TR-32")
def gestos_del_puntero(page, ctx=None):
    """Mapas, carruseles y elementos con escuchas de gestos multitáctiles. Si el visor trae botones de acercar, alejar, siguiente o anterior, se anota que tiene
    una alternativa; si no, o si es un mapa incrustado, queda destacado. El bot no puede ejecutar gestos: una persona debe verificarlo."""
    cand = page.evaluate(listas_de(page, ctx).aplicar(JS_GESTOS))
    hs = []
    for c in cand:
        if c["tipo"] == "visor" and c["alt"]:
            continue  # trae controles de un solo punto
        desc = "Elemento con gestos de varios dedos y sin controles visibles de un solo punto" if c["tipo"] == "gesto" else "Mapa o carrusel sin botones visibles que sustituyan los gestos"
        hs.append(nuevo_hallazgo("TR-32", "incompleto", desc, c["sel"], c["html"],
                                 detalle="Se maneja con gestos (pellizcar para ampliar, deslizar). No se encontraron botones de acercar, alejar, siguiente o anterior dentro o junto al elemento.",
                                 como_corregir="Agregue botones de un solo toque (acercar, alejar, siguiente, anterior) que hagan lo mismo que el gesto."))
    return "sin_infraccion", hs, True


JS_PUNTERO_BAJA = "() => {" + _JS_BASE + r"""
  const ACC = {{lista:codigo_accion_puntero}}, out = [], vistos = new Set();
  const sube = new Set(esc.filter(x => ['click', 'mouseup', 'pointerup', 'touchend'].includes(x[0])).map(x => x[1]));
  for (const [tipo, obj, frag] of esc) {
    if (out.length >= TOPE) break;
    if (!['mousedown', 'pointerdown', 'touchstart'].includes(tipo) || sube.has(obj) || vistos.has(obj) || !vis(obj)) continue;
    if (!ACC.test(frag)) continue;
    vistos.add(obj); out.push({sel: ruta(obj), html: obj.outerHTML.slice(0, 300), tipo, frag: frag.slice(0, 120)});
  }
  for (const e of document.querySelectorAll('[onmousedown],[onpointerdown],[ontouchstart]')) {
    if (out.length >= TOPE) break;
    const c = e.getAttribute('onmousedown') || e.getAttribute('onpointerdown') || e.getAttribute('ontouchstart') || '';
    if (vistos.has(e) || sube.has(e) || !ACC.test(c) || e.hasAttribute('onclick') || !vis(e)) continue;
    vistos.add(e); out.push({sel: ruta(e), html: e.outerHTML.slice(0, 300), tipo: 'atributo', frag: c.slice(0, 120)});
  }
  return out;
}"""


@criterio("TR-33")
def cancelacion_del_puntero(page, ctx=None):
    """Elementos que ejecutan una acción al presionar (mousedown, pointerdown, touchstart) y no al soltar (clic o mouseup), sin forma de cancelar moviendo el
    puntero fuera. Se detecta por el código registrado; el bot no presiona nada, así que una persona debe confirmar que la acción no se completa al bajar."""
    cand = page.evaluate(listas_de(page, ctx).aplicar(JS_PUNTERO_BAJA))
    hs = [nuevo_hallazgo("TR-33", "incompleto", "La acción parece ejecutarse al presionar, no al soltar", c["sel"], c["html"],
                         detalle=f"Escucha {c['tipo']} con código que ejecuta una acción ({c['frag']}…) y sin escuchas de soltar (clic, mouseup o pointerup).",
                         como_corregir="Ejecute la acción al soltar (evento click o pointerup) para que se pueda cancelar sacando el puntero del elemento antes de soltar.") for c in cand]
    return "sin_infraccion", hs, True


JS_MOVIMIENTO = "() => {" + _JS_BASE + r"""
  const MOV = {{lista:movimiento_dispositivo}};
  const reg = (window.__botEscuchas || []).filter(x => ['devicemotion', 'deviceorientation'].includes(x[0])).map(x => x[0]);
  const scripts = [...document.scripts].filter(s => !s.src && MOV.test(s.textContent || '')).length;
  const externos = [...document.scripts].filter(s => s.src && MOV.test(s.src)).map(s => s.src.split('/').pop().slice(0, 60));
  return {reg: [...new Set(reg)], scripts, externos};
}"""


@criterio("TR-35")
def actuacion_por_movimiento(page, ctx=None):
    """Escuchas o código que reaccionan al movimiento del dispositivo (agitar, inclinar). No se puede saber si la función tiene una alternativa por
    interfaz estándar, por lo que se señala para que una persona lo confirme."""
    d = page.evaluate(listas_de(page, ctx).aplicar(JS_MOVIMIENTO))
    if not (d["reg"] or d["scripts"] or d["externos"]):
        return "no_aplicable", []
    partes = ([f"escuchas de {', '.join(d['reg'])}"] if d["reg"] else []) + ([f"{d['scripts']} script(s) con código de movimiento"] if d["scripts"] else []) + \
             ([f"biblioteca(s) externa(s): {', '.join(d['externos'])}"] if d["externos"] else [])
    return "sin_infraccion", [nuevo_hallazgo("TR-35", "incompleto", "La página reacciona al movimiento del dispositivo", "html", "",
                                             detalle="Se encontró " + "; ".join(partes) + ". Verifique que cada función activada por movimiento tenga un botón u otro control equivalente.",
                                             como_corregir="Ofrezca un control en pantalla para cada función que se active agitando o inclinando el dispositivo, y permita desactivar el movimiento.")], True


JS_ARRASTRE = "() => {" + _JS_BASE + r"""
  const ARR = {{lista:arrastre}}, ALT = {{lista:control_alternativo}}, out = [], vistos = new Set();
  const poner = (e, motivo) => { if (out.length < TOPE && !vistos.has(e) && vis(e)) { vistos.add(e); out.push({sel: ruta(e), html: e.outerHTML.slice(0, 300), motivo}); } };
  for (const e of document.querySelectorAll('[draggable=true]')) poner(e, 'tiene el atributo draggable');
  for (const [tipo, obj] of esc) if (tipo === 'dragstart' || tipo === 'drop') poner(obj, 'escucha eventos de arrastre');
  for (const e of document.querySelectorAll('[class],[id]')) if (ARR.test(marca(e))) poner(e, 'su nombre indica que se opera arrastrando');
  for (const e of document.querySelectorAll('[role=slider]:not(input)')) poner(e, 'es un deslizador personalizado');
  const botones = [...document.querySelectorAll('button,[role=button]')].filter(b => ALT.test((b.getAttribute('aria-label') || '') + ' ' + (b.title || '') + ' ' + (b.textContent || ''))).length;
  return {out, botones};
}"""


@criterio("TR-36")
def movimientos_de_arrastre(page, ctx=None):
    """Elementos que se operan arrastrando (draggable, eventos de arrastre, listas ordenables, deslizadores personalizados). El bot no arrastra: señala los candidatos
    y anota si hay botones de subir, bajar o mover en la página; una persona debe confirmar que existe una alternativa de un solo toque."""
    d = page.evaluate(listas_de(page, ctx).aplicar(JS_ARRASTRE))
    if not d["out"]:
        return "no_aplicable", []
    aviso = f" La página tiene {d['botones']} botón(es) de subir, bajar o mover." if d["botones"] else " No se encontraron botones de subir, bajar o mover."
    hs = [nuevo_hallazgo("TR-36", "incompleto", "Elemento que parece operarse arrastrando", c["sel"], c["html"], detalle=f"Este elemento {c['motivo']}." + aviso,
                         como_corregir="Ofrezca una alternativa de un solo toque o clic (botones de subir y bajar, campo numérico) que haga lo mismo que arrastrar.") for c in d["out"]]
    return "sin_infraccion", hs, True
