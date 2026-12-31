"""Pauta 1.3 (Adaptable): TR-7 (estructura solo visual), TR-8 (orden de lectura), TR-9 (características sensoriales) y TR-10 (orientación).

TR-7, TR-8 y TR-9 solo señalan candidatos para revisión humana; los textos y números que usan están en listas_deteccion.toml y umbrales_deteccion.toml."""
from bot_accesibilidad.analisis.listas import de as listas_de
from bot_accesibilidad.analisis.modulos import criterio
from bot_accesibilidad.analisis.modulos.huella import JS_MENUS
from bot_accesibilidad.analisis.modulos.utilidades import JS_RUTA_UNICA, nuevo_hallazgo

_VIS = "const vis = e => { const r = e.getBoundingClientRect(), cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none'; };"

# ------------------------------------------------------------------ TR-7
JS_ESTRUCTURA = "() => {" + JS_RUTA_UNICA + _VIS + r"""
  const MAXT = {{num:largo_max_texto_corto}}, RAZ = {{num:razon_tamano_titulo_falso}}, MINI = {{num:min_items_lista_falsa}},
        TOPE = {{num:max_candidatos_pagina}}, VIN = {{lista:vineta_falsa}};
  const base = parseFloat(getComputedStyle(document.body).fontSize) || 16, out = [];
  for (const e of document.querySelectorAll('p,div,span,strong,b,em,font,td,li')) {
    if (out.length >= TOPE) break;
    if (e.closest('h1,h2,h3,h4,h5,h6,a,button,label,th,summary,legend,caption,figcaption,[role=heading],[role=button],nav,[role=navigation]')) continue;
    if (e.children.length > 1 || (e.children.length === 1 && !/^(STRONG|B|EM|SPAN|FONT|I)$/.test(e.children[0].tagName))) continue;
    const t = (e.textContent || '').trim().replace(/\s+/g, ' ');
    if (!t || t.length > MAXT || /[.:;,]$/.test(t) || !vis(e)) continue;
    const p = e.parentElement;
    if (!p || [...p.childNodes].some(n => n !== e && n.nodeType === 3 && n.textContent.trim())) continue;  // forma parte de un párrafo
    const cs = getComputedStyle(e), tam = parseFloat(cs.fontSize), negrita = (parseInt(cs.fontWeight) || 400) >= 600;
    const grande = tam >= base * RAZ;
    const solo = negrita && /block|flex|grid/.test(cs.display) && e.nextElementSibling && e.nextElementSibling.textContent.trim().length > t.length * 2;
    if (grande || solo) out.push({tipo: 'titulo', sel: ruta(e), html: e.outerHTML.slice(0, 300), texto: t.slice(0, 80)});
  }
  const hojas = e => [...e.children].filter(c => vis(c) && /^(P|DIV|SPAN|LI|A)$/.test(c.tagName));
  for (const p of document.querySelectorAll('body *')) {
    if (out.length >= TOPE) break;
    if (/^(UL|OL|MENU|DL|NAV|SELECT|TABLE|TBODY|THEAD|TR|SCRIPT|STYLE)$/.test(p.tagName) || !vis(p)) continue;
    let racha = [];
    const cierra = () => { if (racha.length >= MINI && out.length < TOPE) out.push({tipo: 'lista', sel: ruta(racha[0]), html: racha[0].outerHTML.slice(0, 300),
        texto: racha.length + ' elementos seguidos que empiezan con viñeta o número'}); racha = []; };
    for (const c of hojas(p)) { if (VIN.test((c.textContent || '').trim())) racha.push(c); else cierra(); }
    cierra();
    if (p.querySelector(':scope > br') && out.length < TOPE) {
      const lineas = (p.innerText || '').split('\n').filter(l => VIN.test(l.trim()));
      if (lineas.length >= MINI) out.push({tipo: 'lista', sel: ruta(p), html: p.outerHTML.slice(0, 300), texto: lineas.length + ' líneas que empiezan con viñeta o número'});
    }
  }
  return out;
}"""


JS_MENUS_SIN_MARCADO = "() => {" + JS_RUTA_UNICA + JS_MENUS + r"""
  const r = menus(), MINF = {{num:min_enlaces_menu_firme}}, TOP = {{num:max_candidatos_pagina}};
  return {hayMarcados: r.hayMarcados, sin: r.menus.filter(m => !m.marcado).slice(0, TOP).map(m => ({sel: m.sel, html: m.html, n: m.enlaces.length, region: m.region, firme: m.enlaces.length >= MINF}))};
}"""


@criterio("TR-7")
def estructura_solo_visual(page, ctx=None):
    """Busca texto corto que parece un título (grande o en negrita, sin ser un encabezado) y listas hechas con viñetas escritas a mano.
    No puede saber si el texto es de verdad un título: marca candidatos para que una persona los confirme."""
    cand = page.evaluate(listas_de(page, ctx).aplicar(JS_ESTRUCTURA))
    hs = []
    for c in cand:
        if c["tipo"] == "titulo":
            hs.append(nuevo_hallazgo("TR-7", "incompleto", f"Texto que parece un título pero no está marcado como encabezado: «{c['texto']}»", c["sel"], c["html"],
                                     detalle="Es un texto corto, sin punto final, de mayor tamaño o en negrita, y no está dentro de una etiqueta de encabezado (h1 a h6).",
                                     como_corregir="Si es un título, márquelo con la etiqueta de encabezado que corresponda (h2, h3...) en vez de darle solo formato."))
        else:
            hs.append(nuevo_hallazgo("TR-7", "incompleto", "Lista armada con viñetas o números escritos a mano", c["sel"], c["html"],
                                     detalle=c["texto"] + ".", como_corregir="Use una lista real (ul u ol con elementos li) para que los lectores de pantalla anuncien que es una lista."))
    m = page.evaluate(listas_de(page, ctx).aplicar(JS_MENUS_SIN_MARCADO))
    for x in m["sin"]:
        firme = x["firme"] and not m["hayMarcados"]
        hs.append(nuevo_hallazgo("TR-7", "violacion" if firme else "incompleto", f"Bloque de {x['n']} enlaces que parece un menú de navegación pero no está marcado como tal", x["sel"], x["html"],
                                 detalle=f"Está en {x['region']} y casi todo su texto son enlaces, pero no usa nav ni role=navigation." + (" La página no tiene ningún elemento de navegación marcado, por lo que un lector de pantalla no puede reconocer ni saltar al menú." if firme
                                         else " Si es un menú, una tecnología de apoyo no puede reconocerlo."),
                                 como_corregir='Envuelva el menú en un elemento nav (con aria-label si hay más de uno) o use role="navigation".'))
    return ("infraccion" if any(h.tipo == "violacion" for h in hs) else "sin_infraccion"), hs, True


# ------------------------------------------------------------------ TR-8
JS_ORDEN = "() => {" + JS_RUTA_UNICA + _VIS + r"""
  const TOPE = {{num:max_candidatos_pagina}}, out = [];
  for (const e of document.querySelectorAll('body *')) {
    if (out.length >= TOPE) break;
    const cs = getComputedStyle(e), flex = /flex/.test(cs.display), grid = /grid/.test(cs.display);
    if (!flex && !grid) continue;
    const hijos = [...e.children].filter(h => vis(h) && h.textContent.trim().length > 0);
    if (hijos.length < 2) continue;
    const orden = hijos.some(h => getComputedStyle(h).order !== '0'), inversa = /reverse/.test(cs.flexDirection), densa = grid && /dense/.test(cs.gridAutoFlow);
    const ubicados = grid && hijos.some(h => { const s = getComputedStyle(h); return s.gridRowStart !== 'auto' || s.gridColumnStart !== 'auto'; });
    if (!orden && !inversa && !densa && !ubicados) continue;
    const visual = hijos.map((h, i) => ({i, r: h.getBoundingClientRect()})).sort((a, b) => (Math.round(a.r.top / 8) - Math.round(b.r.top / 8)) || (a.r.left - b.r.left));
    if (visual.every((v, k) => v.i === k)) continue;  // el orden visual coincide con el del código
    out.push({sel: ruta(e), html: e.outerHTML.slice(0, 300), causa: orden ? 'la propiedad order' : inversa ? 'una dirección invertida (reverse)' : densa ? 'grid-auto-flow: dense' : 'posiciones explícitas en la grilla'});
  }
  return out;
}"""


@criterio("TR-8")
def orden_de_lectura(page, ctx=None):
    """Contenedores flex o grid donde el orden en pantalla difiere del orden del código (order, reverse, grid-auto-flow: dense, ubicación
    explícita). Los lectores de pantalla y el teclado siguen el orden del código, por lo que una persona debe confirmar si el sentido se conserva."""
    cand = page.evaluate(listas_de(page, ctx).aplicar(JS_ORDEN))
    hs = [nuevo_hallazgo("TR-8", "incompleto", "El orden visual de este bloque difiere del orden del código", c["sel"], c["html"],
                         detalle=f"Se reordena con {c['causa']}. Lea el bloque en el orden del código y verifique que conserva su sentido.",
                         como_corregir="Escriba el contenido en el código en el mismo orden en que debe leerse y evite reordenarlo solo con CSS.") for c in cand]
    return "sin_infraccion", hs, True


# ------------------------------------------------------------------ TR-9
JS_SENSORIAL = "() => {" + JS_RUTA_UNICA + _VIS + r"""
  const VERB = {{lista:verbo_accion}}, SENS = {{lista:palabra_sensorial}}, MAXL = {{num:largo_max_instruccion}}, TOPE = {{num:max_candidatos_pagina}};
  const out = [], els = [];
  for (const e of document.querySelectorAll('p,li,label,legend,span,div,td,figcaption,small,dd')) {
    if (out.length >= TOPE) break;
    if (e.querySelector('p,li,div,ul,ol,table') || e.closest('script,style') || !vis(e)) continue;
    const t = (e.innerText || '').trim().replace(/\s+/g, ' ');
    if (t.length < 12 || t.length > MAXL || !VERB.test(t) || !SENS.test(t)) continue;
    if (els.some(x => x.contains(e) || e.contains(x))) continue;
    els.push(e);
    out.push({sel: ruta(e), html: e.outerHTML.slice(0, 300), texto: t.slice(0, 160)});
  }
  return out;
}"""


@criterio("TR-9")
def caracteristicas_sensoriales(page, ctx=None):
    """Textos cortos que dan una instrucción (verbo de acción) apoyándose en color, forma o ubicación («haga clic en el botón verde»). La instrucción
    debe poder seguirse también sin ver ese rasgo, lo que solo una persona puede juzgar."""
    cand = page.evaluate(listas_de(page, ctx).aplicar(JS_SENSORIAL))
    hs = [nuevo_hallazgo("TR-9", "incompleto", f"Instrucción que parece depender de una característica sensorial: «{c['texto']}»", c["sel"], c["html"],
                         detalle="El texto combina un verbo de acción con una palabra de color, forma, tamaño o ubicación.",
                         como_corregir="Agregue otra referencia que no dependa de ver el elemento, como el nombre o la etiqueta del botón.") for c in cand]
    return "sin_infraccion", hs, True


# ------------------------------------------------------------------ TR-10
JS_ORIENTACION = r"""() => { const MSG = {{lista:giro_dispositivo}}, t = (document.body && document.body.innerText || '').trim();
  return {largo: t.length, aviso: MSG.test(t)}; }"""
JS_BLOQUEO = r"""() => { const BLQ = {{lista:orientacion_bloqueo}};
  return [...document.scripts].some(s => !s.src && BLQ.test(s.textContent || '')); }"""


@criterio("TR-10", fase="final")
def orientacion(page, ctx=None):
    """Mide la página con la ventana en vertical y en horizontal (un teléfono girado). Es infracción si un aviso pide girar el dispositivo en una
    de las orientaciones; queda para revisión si el contenido desaparece en una orientación o si el código intenta bloquear la orientación."""
    lis = listas_de(page, ctx)
    corto, largo, perdida = lis.numero("orientacion_lado_corto_px"), lis.numero("orientacion_lado_largo_px"), lis.numero("orientacion_perdida_contenido_pct")
    original = page.viewport_size or {"width": 1280, "height": 720}
    medidas = {}
    try:
        for nombre, (w, h) in (("vertical", (corto, largo)), ("horizontal", (largo, corto))):
            page.set_viewport_size({"width": w, "height": h})
            page.wait_for_timeout(250)
            medidas[nombre] = page.evaluate(lis.aplicar(JS_ORIENTACION))
        bloqueo = page.evaluate(lis.aplicar(JS_BLOQUEO))
    finally:
        page.set_viewport_size(original)
    v, h = medidas["vertical"], medidas["horizontal"]
    hs = []
    if v["aviso"] != h["aviso"]:
        malo = "vertical" if v["aviso"] else "horizontal"
        hs.append(nuevo_hallazgo("TR-10", "violacion", f"La página pide cambiar la orientación: muestra un aviso en modo {malo}", "body", "",
                                 detalle=f"Con la ventana en {'vertical' if malo == 'vertical' else 'horizontal'} aparece un texto que pide girar el dispositivo.",
                                 como_corregir="Permita usar el contenido en ambas orientaciones, salvo que una sea esencial."))
    else:
        mayor, menor = max(v["largo"], h["largo"]), min(v["largo"], h["largo"])
        if mayor > 0 and menor < mayor * (100 - perdida) / 100:
            hs.append(nuevo_hallazgo("TR-10", "incompleto", "El contenido visible cambia mucho según la orientación", "body", "",
                                     detalle=f"Texto visible: {v['largo']} caracteres en vertical y {h['largo']} en horizontal. Verifique que no se pierda contenido.",
                                     como_corregir="Muestre el mismo contenido en ambas orientaciones."))
    if bloqueo:
        hs.append(nuevo_hallazgo("TR-10", "incompleto", "El código de la página intenta bloquear la orientación", "script", "",
                                 detalle="Se encontró una llamada a screen.orientation.lock en un script de la página.",
                                 como_corregir="Evite bloquear la orientación; si es esencial, documéntelo."))
    return ("infraccion" if any(x.tipo == "violacion" for x in hs) else "sin_infraccion"), hs
