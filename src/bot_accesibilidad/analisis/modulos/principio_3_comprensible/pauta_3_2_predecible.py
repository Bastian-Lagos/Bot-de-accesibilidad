"""Pauta 3.2 (Predecible): TR-39 (al recibir el foco) y TR-40 (al recibir entradas)."""
from bot_accesibilidad.analisis.listas import de as listas_de
from bot_accesibilidad.analisis.contexto import Contexto
from bot_accesibilidad import config
from bot_accesibilidad.analisis.modulos import criterio
from bot_accesibilidad.analisis.modulos.huella import mas_frecuente, orden_distinto, parecidos_pct
from bot_accesibilidad.analisis.modulos.utilidades import JS_RUTA_UNICA, nuevo_hallazgo

TIPOS = {"navegacion": "intentó llevar a otra dirección", "ventana": "intentó abrir una ventana nueva",
         "envio": "intentó enviar datos", "dialogo": "mostró un diálogo"}

JS_CAMBIOS = "() => {" + JS_RUTA_UNICA + r"""
  const esc = window.__botEscuchas || [], codigo = new Map();
  for (const [t, el, src] of esc) if ((t === 'change' || t === 'input') && el && el.nodeType === 1) codigo.set(el, (codigo.get(el) || '') + ' ' + src);
  const NAV = {{lista:codigo_navegacion}};
  const campos = document.querySelectorAll('select,input[type=radio],input[type=checkbox]'), out = [];
  for (const e of campos) {
    const attr = e.getAttribute('onchange') || '';
    if (!attr && !codigo.has(e)) continue;
    const src = attr + ' ' + (codigo.get(e) || ''), form = e.form;
    const hayBoton = !!(form && form.querySelector('button:not([type=button]):not([type=reset]),input[type=submit],input[type=image]'));
    const nav = NAV.test(src), sinBoton = !!(form && !hayBoton);
    if (nav || sinBoton) out.push({sel: ruta(e), html: e.outerHTML.slice(0, 500), nav, sinBoton});
  }
  return {n: campos.length, out: out.slice(0, 50)};
}"""


@criterio("TR-39")
def al_recibir_el_foco(page, ctx=None):
    """Durante el recorrido con Tab, enfocar un elemento no debe abrir ventanas, cambiar de página, enviar datos ni mostrar diálogos.
    La protección del recorrido bloquea esos intentos, de modo que el bot no los sufre; solo quedan registrados."""
    ctx = ctx or Contexto(page)
    if not ctx.interaccion:
        return "no_evaluable", []
    rec = ctx.teclado()
    if rec.terminado == "sin_enfocables":
        return "no_aplicable", []
    if rec.terminado in ("saltado", "desactivado"):
        return "no_evaluable", []
    hs = [nuevo_hallazgo("TR-39", "violacion", f"Al recibir el foco, la página {TIPOS.get(tipo, tipo)}", sel, "",
                         detalle=f"{detalle}. El bot lo bloqueó y siguió.",
                         como_corregir="No dispare cambios de contexto con el evento de foco; espere a que el usuario active el control.")
          for sel, tipo, detalle in rec.cambios]
    return ("infraccion" if hs else "sin_infraccion"), hs


@criterio("TR-40")
def al_recibir_entradas(page, ctx=None):
    """Sin escribir en campos (no está permitido), detecta listas y casillas que reaccionan a un cambio navegando o sin botón de envío."""
    d = page.evaluate(listas_de(page, ctx).aplicar(JS_CAMBIOS))
    if d["n"] == 0:
        return "no_aplicable", []
    hs = [nuevo_hallazgo("TR-40", "incompleto", "Campo que reacciona al cambiar su valor" + (" navegando o enviando" if o["nav"] else ""),
                         o["sel"], o["html"],
                         detalle=("Su código de cambio parece navegar o enviar. " if o["nav"] else "") +
                                 ("Está en un formulario sin botón de envío. " if o["sinBoton"] else "") +
                                 "Verifique que se avise al usuario antes de provocar un cambio de contexto.")
          for o in d["out"]]
    return "sin_infraccion", hs, True


# ------------------------------------------------------------------ TR-57: controles visibles
JS_CONTROLES_OCULTOS = "() => {" + JS_RUTA_UNICA + r"""
  const TOPE = {{num:max_candidatos_pagina}}, out = [], vistos = new Set();
  const re = /^(.*?):(hover|focus-within|focus-visible|focus)([^\s>+~]*)\s*[>+~ ]\s*(.+)$/;
  const oculto = e => { const cs = getComputedStyle(e), r = e.getBoundingClientRect(); return cs.visibility === 'hidden' || cs.display === 'none' || parseFloat(cs.opacity) === 0 || r.width === 0 || r.height === 0; };
  const reglas = [];
  const recorre = lista => { for (const r of lista) { if (r.cssRules && r.selectorText === undefined) { try { recorre(r.cssRules); } catch (e) {} } else if (r.selectorText) reglas.push(r.selectorText); } };
  for (const h of document.styleSheets) { try { recorre(h.cssRules); } catch (e) {} }  // las hojas de otro origen no se pueden leer
  for (const sel of reglas) for (const parte of sel.split(',')) {
    const m = parte.trim().match(re);
    if (!m) continue;
    let objetivos = [];
    try { objetivos = [...document.querySelectorAll(m[4])]; } catch (e) { continue; }
    for (const e of objetivos) {
      if (out.length >= TOPE) break;
      if (vistos.has(e) || e.closest('nav,[role=menu],[role=navigation],[role=menubar],[role=tooltip],[role=dialog]') || !oculto(e)) continue;
      const interactivo = e.matches('a[href],button,[role=button],input,select,textarea') ? e : e.querySelector('a[href],button,[role=button],input:not([type=hidden]),select,textarea');
      if (!interactivo) continue;
      vistos.add(e); out.push({sel: ruta(e), html: e.outerHTML.slice(0, 300), pseudo: m[2]});
    }
  }
  return out;
}"""


@criterio("TR-57")
def controles_visibles(page, ctx=None):
    """Controles (enlaces, botones, campos) que están ocultos por defecto y las hojas de estilo muestran solo con :hover o :focus de su contenedor. El bot no pasa el puntero
    por encima: lee las reglas CSS que se pueden consultar (las de otro origen no) y excluye menús de navegación y cuadros emergentes. Una persona debe confirmar si el control se descubre sin esa interacción."""
    cand = page.evaluate(listas_de(page, ctx).aplicar(JS_CONTROLES_OCULTOS))
    hs = [nuevo_hallazgo("TR-57", "incompleto", "Control que solo aparece al pasar el puntero o al enfocar", c["sel"], c["html"],
                         detalle=f"Está oculto por defecto y una regla de estilo lo muestra con :{c['pseudo']} de su contenedor. Quien no usa puntero, o usa ampliación de pantalla, puede no encontrarlo.",
                         como_corregir="Deje el control visible (aunque sea con menos énfasis) o ofrezca otro botón siempre visible que haga lo mismo.") for c in cand]
    return "sin_infraccion", hs, True


# ------------------------------------------------------------------ criterios que comparan páginas (se resuelven al terminar el recorrido del sitio)
def _cadena(xs, tope=8):
    return " › ".join(xs[:tope]) + (" …" if len(xs) > tope else "")


@criterio("TR-41", fase="sitio")
def navegacion_coherente(paginas, vista):
    """Los bloques de navegación que se repiten (menús, navegación del pie) deben mantener el mismo orden relativo de sus enlaces en cada página.
    Se compara cada bloque con el orden más frecuente del sitio; agregar o quitar enlaces no cuenta, solo que los comunes cambien de lugar.
    Las páginas excepcionales (acceso, formularios, configuración) no se comparan. Si solo hay dos páginas con el menú, no se sabe cuál es la que se desvía:
    se señala la que no es la primera y el detalle lo advierte para que una persona revise ambas."""
    pmin, minimo, pct = vista.numero("paginas_min_comparacion"), vista.numero("min_comunes_navegacion"), vista.numero("similitud_min_navegacion_pct")
    con = [p for p in paginas if p.huella and not p.huella.get("excepcional")]
    if len(con) < pmin:
        return None
    claves = {}
    for p in con:
        for b in p.huella["bloques"]:
            claves.setdefault((b["region"], b["nombre"]), []).append((p, b))
    salida = {p.url: ("no_aplicable", [], True) for p in paginas}
    for (region, nombre), lista in claves.items():
        if len({p.url for p, _ in lista}) < pmin:
            continue
        ref, veces = mas_frecuente([tuple(b["enlaces"]) for _, b in lista])
        url_ref = next(p.url for p, b in lista if tuple(b["enlaces"]) == ref)
        for p, b in lista:
            if parecidos_pct(ref, b["enlaces"]) < pct:
                continue  # es otro mecanismo (otra sección del sitio)
            previo = salida[p.url]
            salida[p.url] = ("sin_infraccion", previo[1], True) if previo[0] == "no_aplicable" else previo
            cambio = orden_distinto(list(ref), b["enlaces"], minimo)
            if cambio and len(salida[p.url][1]) < config.MAX_HALLAZGOS:
                donde = {"cabecera": "la cabecera", "pie": "el pie de página", "lateral": "el panel lateral", "principal": "el contenido principal"}.get(region, "la página")
                h = nuevo_hallazgo("TR-41", "violacion", f"El orden de los enlaces de la navegación de {donde} cambia respecto de las demás páginas", b["sel"], "",
                                   detalle=(f"En la mayoría de las páginas: {_cadena(cambio[0])}. " if veces > 1 else f"En {url_ref}: {_cadena(cambio[0])}. ") + f"En esta página: {_cadena(cambio[1])}."
                                           + (f" Bloque: «{nombre}»." if nombre else "")
                                           + ("" if veces > 1 else " Con tan pocas páginas no se sabe cuál es la que se desvía: revise ambas."),
                                   como_corregir="Mantenga el mismo orden relativo de los enlaces de navegación en todas las páginas (puede agregar enlaces, pero no reordenar los existentes).")
                salida[p.url] = ("infraccion", salida[p.url][1] + [h], True)
    return salida


NOMBRE_FUNCION = {"buscar": "la búsqueda", "inicio": "el enlace a la página de inicio", "acceso": "el acceso o inicio de sesión",
                  "idioma": "el cambio de idioma", "imprimir": "la función de imprimir"}


@criterio("TR-42", fase="sitio")
def identificacion_coherente(paginas, vista):
    """Los componentes con la misma función (buscar, ir al inicio, acceder, cambiar de idioma, imprimir) deben llamarse igual en todas las páginas.
    Se señala el nombre que difiere del más frecuente del sitio; que la función sea realmente la misma lo confirma una persona."""
    pmin = vista.numero("paginas_min_comparacion")
    tope = vista.numero("max_candidatos_pagina")
    con = [p for p in paginas if p.huella]
    if len(con) < pmin:
        return None
    salida = {p.url: ("no_aplicable", [], True) for p in paginas}
    for clave, nombre in NOMBRE_FUNCION.items():
        tienen = [(p, p.huella["funciones"][clave]) for p in con if clave in p.huella["funciones"]]
        if len(tienen) < pmin:
            continue
        habitual, veces = mas_frecuente([f["nombre"] for _, f in tienen])
        for p, f in tienen:
            if salida[p.url][0] == "no_aplicable":
                salida[p.url] = ("sin_infraccion", [], True)
            if f["nombre"] != habitual and len(salida[p.url][1]) < tope:
                h = nuevo_hallazgo("TR-42", "incompleto", f"Para {nombre} esta página usa «{f['texto']}» y otras páginas usan «{habitual}»", f["sel"], "",
                                   detalle=f"El nombre más frecuente es «{habitual}» ({veces} de {len(tienen)} páginas que lo tienen). Verifique que sea la misma función y que el cambio de nombre no se justifique.",
                                   como_corregir="Use el mismo nombre (texto y nombre accesible) para la misma función en todas las páginas.")
                salida[p.url] = ("sin_infraccion", salida[p.url][1] + [h], True)
    return salida


@criterio("TR-43", fase="sitio")
def ayuda_consistente(paginas, vista):
    """Los mecanismos de ayuda (contacto, soporte, preguntas frecuentes, chat) que se repiten deben estar en el mismo lugar relativo en cada página:
    se compara su zona (cabecera, pie, lateral o contenido) y su orden con el más frecuente del sitio."""
    pmin = vista.numero("paginas_min_comparacion")
    con = [p for p in paginas if p.huella]
    if len(con) < pmin:
        return None
    salida = {p.url: ("no_aplicable", [], True) for p in paginas}
    ayudas = {}
    for p in con:
        for a in p.huella["ayuda"]:
            ayudas.setdefault(a["texto"], {}).setdefault(p.url, a)
    for texto, por_pagina in ayudas.items():
        if len(por_pagina) < pmin:
            continue
        habitual, veces = mas_frecuente([a["region"] for a in por_pagina.values()])
        for url, a in por_pagina.items():
            if salida[url][0] == "no_aplicable":
                salida[url] = ("sin_infraccion", [], True)
            if a["region"] != habitual and len(salida[url][1]) < config.MAX_HALLAZGOS:
                h = nuevo_hallazgo("TR-43", "incompleto", f"El mecanismo de ayuda «{texto}» está en otra zona que en las demás páginas", a["sel"], "",
                                   detalle=f"Aquí está en {a['region']}; en {veces} de {len(por_pagina)} páginas está en {habitual}.",
                                   como_corregir="Ubique el mecanismo de ayuda en el mismo lugar relativo (por ejemplo, siempre en la cabecera o siempre en el pie) en todas las páginas.")
                salida[url] = ("sin_infraccion", salida[url][1] + [h], True)
    secuencias = {p.url: [a["texto"] for a in p.huella["ayuda"]] for p in con if p.huella["ayuda"]}
    if len(secuencias) >= pmin:
        ref, _ = mas_frecuente([tuple(s) for s in secuencias.values()])
        for url, s in secuencias.items():
            cambio = orden_distinto(list(ref), s, 2)
            if cambio and len(salida[url][1]) < config.MAX_HALLAZGOS:
                h = nuevo_hallazgo("TR-43", "incompleto", "El orden de los mecanismos de ayuda cambia respecto de las demás páginas", "no disponible", "",
                                   detalle=f"En la mayoría de las páginas: {_cadena(cambio[0])}. En esta página: {_cadena(cambio[1])}.",
                                   como_corregir="Mantenga el mismo orden relativo de los mecanismos de ayuda en todas las páginas.")
                salida[url] = ("sin_infraccion", salida[url][1] + [h], True)
    return salida
