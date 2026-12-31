"""Pauta 2.4 (Navegable): TR-27 (orden del foco), TR-29 (encabezados y etiquetas), TR-30 (foco visible), TR-31 (apariencia mínima del foco)
y TR-55 (propósito de los enlaces).

TR-31 sigue la redacción de la guía SENADIS («apariencia de enfoque»: tamaño y contraste del indicador), que corresponde en WCAG 2.2
final al criterio 2.4.13. El «foco no oscurecido» (2.4.11 final) no se evalúa aquí.
"""
import re

from bot_accesibilidad import config
from bot_accesibilidad.analisis import color
from bot_accesibilidad.analisis.contexto import Contexto
from bot_accesibilidad.analisis.listas import de as listas_de
from bot_accesibilidad.analisis.modulos import criterio
from bot_accesibilidad.analisis.modulos.utilidades import JS_RUTA_UNICA, js_vis, nuevo_hallazgo, veredicto

MAX_HALLAZGOS = config.MAX_HALLAZGOS


def _px(valor):
    m = re.match(r"-?[\d.]+", valor or "")
    return float(m.group()) if m else 0.0


def cambios(antes, despues):
    """Propiedades visuales que cambiaron entre el estado sin foco y el enfocado (elemento, contenedor y pseudoelementos)."""
    if not antes:
        return None
    out = []
    for g in ("el", "padre", "before", "after"):
        if not (antes.get(g) and despues.get(g)):
            continue
        contorno = despues[g].get("outlineStyle") not in (None, "none", "hidden")
        for k in despues[g]:
            if k.startswith("outline") and k != "outlineStyle" and not contorno:
                continue  # sin contorno, que cambie su ancho, color o distancia no se ve (Chrome ajusta outline-offset al enfocar)
            if antes[g].get(k) != despues[g][k]:
                out.append(f"{g}.{k}")
    return out


def _contorno_visible(d):
    return d["outlineStyle"] not in ("none", "hidden") and _px(d["outlineWidth"]) > 0


def _recorrido(ctx):
    """Devuelve el recorrido de teclado o None si no se puede evaluar (sin interacción o recorrido omitido)."""
    if not ctx.interaccion:
        return None
    rec = ctx.teclado()
    return None if rec.terminado in ("saltado", "desactivado") else rec


# ------------------------------------------------------------------ TR-30
@criterio("TR-30")
def foco_visible(page, ctx=None):
    """El elemento enfocado debe mostrar un cambio visible (contorno, sombra, borde, fondo, color o subrayado)."""
    rec = _recorrido(ctx or Contexto(page))
    if rec is None:
        return "no_evaluable", []
    if not rec.paradas:
        return "no_aplicable", []
    hs = []
    for p in rec.paradas:
        if len(hs) >= MAX_HALLAZGOS:
            break
        if not p.visible:
            hs.append(nuevo_hallazgo("TR-30", "incompleto", "El elemento recibe el foco pero no es visible", p.sel, p.html,
                                     detalle="Mide 0 de ancho o alto. Puede ser un control personalizado con otro elemento que lo representa."))
            continue
        cambio = cambios(p.antes, p.despues)
        if cambio is None or _contorno_visible(p.despues["el"]) or cambio:
            continue
        if not p.estable:
            hs.append(nuevo_hallazgo("TR-30", "incompleto", "No se pudo medir el indicador de foco", p.sel, p.html,
                                     detalle="El estilo seguía cambiando al medirlo (transición o animación); verifique a mano si se ve el foco."))
            continue
        hs.append(nuevo_hallazgo(
            "TR-30", "violacion", "El elemento no muestra ningún indicador visible al recibir el foco", p.sel, p.html,
            detalle="Al enfocarlo no cambia el contorno, la sombra, el borde, el fondo, el color ni el subrayado (del elemento, su contenedor "
                    "ni sus pseudoelementos).", como_corregir="Defina un estilo :focus-visible con un contorno visible (outline) y no use outline: none."))
    return veredicto(hs, True) if any(h.tipo == "incompleto" for h in hs) else veredicto(hs)


# ------------------------------------------------------------------ TR-31
_SOMBRA = re.compile(r"(rgba?\([^)]*\))\s+(-?[\d.]+)px\s+(-?[\d.]+)px(?:\s+(-?[\d.]+)px)?(?:\s+(-?[\d.]+)px)?(\s+inset)?")


def _sombras(texto):
    """[(color, grosor)] de las sombras exteriores: el grosor es el radio de extensión, o la mitad del desenfoque si no hay."""
    out = []
    for m in _SOMBRA.finditer(texto or ""):
        if m.group(6):
            continue
        desenfoque, extension = float(m.group(4) or 0), float(m.group(5) or 0)
        grosor = extension if extension else desenfoque / 2
        if grosor > 0:  # una sombra de 0 px (0 0 0 0) no se ve: no es un indicador
            out.append((m.group(1), grosor))
    return out


def _razon(texto_color, fondo):
    c = color.parse(texto_color)
    if not c or not fondo:
        return None
    return color.contraste(color.mezclar(c, fondo), fondo)


def evaluar_indicador(p):
    """Clasifica el indicador de foco: ua (el del navegador), ok, falla, revisar o ninguno. Devuelve (estado, detalle).
    Si el estilo seguía cambiando al medirlo (transición que no terminó), una falla no es concluyente y pasa a revisar."""
    estado, detalle = _clasificar_indicador(p)
    if estado == "falla" and not getattr(p, "estable", True):
        return "revisar", "El indicador seguía cambiando al medirlo (transición o animación); no se pudo medir su valor final. " + detalle
    return estado, detalle


def _clasificar_indicador(p):
    d, a = p.despues["el"], (p.antes or {}).get("el", {})
    if d["outlineStyle"] == "auto":
        return "ua", ""
    candidatos = []  # (tipo, grosor, color, fondo con el que se compara)
    if _contorno_visible(d):
        candidatos.append(("contorno", _px(d["outlineWidth"]), d["outlineColor"], p.fondo_padre))
    candidatos += [("sombra", g, c, p.fondo_padre) for c, g in _sombras(d["boxShadow"])]
    for lado in ("Top", "Bottom", "Left", "Right"):
        w, c = _px(d[f"border{lado}Width"]), d[f"border{lado}Color"]
        if w > 0 and (w != _px(a.get(f"border{lado}Width")) or c != a.get(f"border{lado}Color")):
            candidatos.append(("borde", w, c, p.fondo))
    if not candidatos:
        return ("revisar", "El indicador se limita a un cambio de color, fondo o subrayado.") if cambios(p.antes, p.despues) else ("ninguno", "")
    peor = None
    for tipo, grosor, col, fondo in candidatos:
        razon = _razon(col, fondo)
        if razon is None:
            return "revisar", "No se pudo calcular el contraste (fondo con imagen, degradado o color no interpretable)."
        if grosor >= config.FOCO_GROSOR_MIN_PX and razon >= config.FOCO_CONTRASTE_MIN:
            return "ok", ""
        if peor is None or (grosor, razon) > peor[1:]:
            peor = (tipo, grosor, razon)
    tipo, grosor, razon = peor
    return "falla", f"Indicador de tipo {tipo}: {grosor:g} px de grosor y contraste {razon:.1f}:1 (mínimo {config.FOCO_GROSOR_MIN_PX} px y {config.FOCO_CONTRASTE_MIN:g}:1)."


@criterio("TR-31")
def apariencia_del_foco(page, ctx=None):
    """El indicador de foco definido por la página debe medir al menos 2 px y contrastar 3:1. El del navegador se da por válido."""
    rec = _recorrido(ctx or Contexto(page))
    if rec is None:
        return "no_evaluable", []
    if not rec.paradas:
        return "no_aplicable", []
    hs = []
    for p in rec.paradas:
        if len(hs) >= MAX_HALLAZGOS or not p.visible or not p.despues:
            continue
        estado, detalle = evaluar_indicador(p)
        if estado == "falla":
            hs.append(nuevo_hallazgo("TR-31", "violacion", "El indicador de foco es demasiado delgado o de poco contraste", p.sel, p.html,
                                     detalle=detalle, como_corregir="Use un contorno de al menos 2 px con un contraste de 3:1 respecto del fondo."))
        elif estado == "revisar":
            hs.append(nuevo_hallazgo("TR-31", "incompleto", "No se pudo medir el indicador de foco", p.sel, p.html, detalle=detalle))
    return veredicto(hs, any(h.tipo == "incompleto" for h in hs))


# ------------------------------------------------------------------ TR-27
@criterio("TR-27")
def orden_del_foco(page, ctx=None):
    """Señala para revisión: tabindex positivo y retrocesos grandes del foco. El orden lógico es un juicio humano."""
    rec = _recorrido(ctx or Contexto(page))
    if rec is None:
        return "no_evaluable", []
    if not rec.paradas:
        return "no_aplicable", []
    hs, previa = [], None
    for p in rec.paradas:
        if len(hs) >= 40:
            break
        if p.attr_tab and p.attr_tab.lstrip("-").isdigit() and int(p.attr_tab) > 0:
            hs.append(nuevo_hallazgo("TR-27", "incompleto", "El elemento usa un tabindex positivo", p.sel, p.html,
                                     detalle=f"tabindex={p.attr_tab} altera el orden natural del foco.",
                                     como_corregir="Use tabindex=0 y deje que el orden del código marque el orden del foco."))
        if previa and previa.visible and p.visible and previa.rect["y"] - p.rect["y"] > config.FOCO_SALTO_ATRAS_PX:
            hs.append(nuevo_hallazgo("TR-27", "incompleto", "El foco retrocede mucho respecto del elemento anterior", p.sel, p.html,
                                     detalle=f"Sube {previa.rect['y'] - p.rect['y']:.0f} px respecto del elemento anterior (se señala sobre {config.FOCO_SALTO_ATRAS_PX} px)."))
        previa = p
    return "sin_infraccion", hs, True


# ------------------------------------------------------------------ TR-29: encabezados y etiquetas
_JS_AUX = r"""
  const TOPE = {{num:max_candidatos_pagina}};
  """ + js_vis() + r"""
  const norm = t => t.trim().replace(/\s+/g, ' ').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  const solo = (re, t) => t.replace(new RegExp(re.source, 'gi'), '').replace(/[\W_\d]+/g, '') === '';
"""
JS_ENCABEZADOS = "() => {" + JS_RUTA_UNICA + _JS_AUX + r"""
  const GEN = {{lista:titulo_generico}}, ETQ = {{lista:etiqueta_generica}}, MAXH = {{num:largo_max_encabezado}};
  const hs = [], campos = [], out = [];
  for (const h of document.querySelectorAll('h1,h2,h3,h4,h5,h6,[role=heading]')) {
    const t = (h.innerText || h.textContent || '').trim().replace(/\s+/g, ' ');
    if (!t || !vis(h)) continue;  // los vacíos los evalúa axe-core
    hs.push({e: h, t, k: norm(t) + '|' + (h.getAttribute('aria-level') || h.tagName)});
  }
  const cuenta = {};
  for (const h of hs) cuenta[h.k] = (cuenta[h.k] || 0) + 1;
  for (const h of hs) {
    if (out.length >= TOPE) break;
    const motivos = [];
    if (solo(GEN, h.t)) motivos.push('generico');
    if (h.t.length > MAXH) motivos.push('largo');
    if (cuenta[h.k] > 1) motivos.push('repetido:' + cuenta[h.k]);
    if (motivos.length) out.push({tipo: 'encabezado', sel: ruta(h.e), html: h.e.outerHTML.slice(0, 300), texto: h.t.slice(0, 100), motivos});
  }
  const CAMPOS = 'input:not([type=hidden]):not([type=submit]):not([type=button]):not([type=reset]):not([type=image]),select,textarea';
  for (const e of document.querySelectorAll(CAMPOS)) {
    if (!vis(e)) continue;
    let t = [...(e.labels || [])].map(l => l.textContent).join(' ');
    const lb = e.getAttribute('aria-labelledby');
    if (!t.trim() && lb) t = lb.split(/\s+/).map(i => { const x = document.getElementById(i); return x ? x.textContent : ''; }).join(' ');
    if (!t.trim()) t = e.getAttribute('aria-label') || e.title || '';
    t = t.trim().replace(/\s+/g, ' ');
    if (t) campos.push({e, t, k: norm(t), tipo: e.type});
  }
  const c2 = {};
  for (const c of campos) if (!/radio|checkbox/.test(c.tipo)) c2[c.k] = (c2[c.k] || 0) + 1;
  for (const c of campos) {
    if (out.length >= TOPE) break;
    const motivos = [];
    if (solo(ETQ, c.t)) motivos.push('generico');
    if (!/radio|checkbox/.test(c.tipo) && c2[c.k] > 1) motivos.push('repetido:' + c2[c.k]);
    if (motivos.length) out.push({tipo: 'etiqueta', sel: ruta(c.e), html: c.e.outerHTML.slice(0, 300), texto: c.t.slice(0, 100), motivos});
  }
  return {n: hs.length + campos.length, out};
}"""


@criterio("TR-29")
def encabezados_y_etiquetas(page, ctx=None):
    """Además de los encabezados vacíos (axe-core), señala encabezados y etiquetas de campo que no describen nada («Título», «Campo»), encabezados muy
    largos y textos idénticos repetidos en varios encabezados o campos, que no permiten distinguirlos. Una persona debe juzgar si describen su contenido."""
    d = page.evaluate(listas_de(page, ctx).aplicar(JS_ENCABEZADOS))
    if d["n"] == 0:
        return "no_aplicable", []
    que = {"generico": "es genérico y no describe el contenido", "largo": "es demasiado largo para ser un título"}
    hs = []
    for c in d["out"]:
        razones = [que[m] if m in que else f"el mismo texto se repite {m.split(':')[1]} veces" for m in c["motivos"]]
        nombre = "encabezado" if c["tipo"] == "encabezado" else "etiqueta de campo"
        hs.append(nuevo_hallazgo("TR-29", "incompleto", f"El {nombre} «{c['texto']}» podría no describir su propósito", c["sel"], c["html"],
                                 detalle=f"Este {nombre}: " + "; ".join(razones) + ".",
                                 como_corregir="Escriba un texto que diga de qué trata la sección o qué se debe ingresar, y que se distinga de los demás."))
    return "sin_infraccion", hs, True


# ------------------------------------------------------------------ TR-55: propósito de los enlaces
JS_ENLACES = "() => {" + JS_RUTA_UNICA + _JS_AUX + r"""
  const GEN = {{lista:enlace_generico}}, MINC = {{num:largo_min_contexto_enlace}}, out = [], textos = {};
  const enlaces = [...document.querySelectorAll('a[href]')].filter(vis).map(a => ({a, t: (a.innerText || a.textContent || '').trim().replace(/\s+/g, ' ')})).filter(x => x.t && x.t.length <= 200);
  for (const x of enlaces) { const k = norm(x.t); (textos[k] = textos[k] || new Set()).add(x.a.href); }
  for (const {a, t} of enlaces) {
    if (out.length >= TOPE) break;
    const generico = solo(GEN, t), url = /^(https?:\/\/|www\.)/i.test(t), k = norm(t);
    const repetido = t.length <= 25 && textos[k].size > 1;
    if (!generico && !url && !repetido) continue;
    const etiquetado = !!(a.getAttribute('aria-label') || a.getAttribute('aria-labelledby') || a.getAttribute('aria-describedby') || (a.title && a.title.length > t.length));
    const bloque = a.closest('li,p,td,th,dd,article,section,div'), resto = bloque ? (bloque.innerText || '').replace(t, '').trim().length : 0;
    out.push({sel: ruta(a), html: a.outerHTML.slice(0, 300), texto: t.slice(0, 100), generico, url, repetido: repetido ? textos[k].size : 0, etiquetado, contexto: resto >= MINC});
  }
  return {n: enlaces.length, out};
}"""


@criterio("TR-55")
def proposito_de_los_enlaces(page, ctx=None):
    """Enlaces cuyo texto no dice adónde llevan («clic aquí», «leer más», una dirección web) o que se repiten con el mismo texto hacia destinos distintos.
    Es infracción solo si se combinan los factores: texto genérico, sin nombre accesible ni descripción y sin texto alrededor que lo explique;
    si hay contexto en el mismo párrafo, ítem o celda, o el enlace está etiquetado, queda para revisión (WCAG 2.4.4 lo admite)."""
    d = page.evaluate(listas_de(page, ctx).aplicar(JS_ENLACES))
    if d["n"] == 0:
        return "no_aplicable", []
    hs = []
    for o in d["out"]:
        firme = o["generico"] and not o["etiquetado"] and not o["contexto"]
        razones = (["es un texto genérico"] if o["generico"] else []) + (["es una dirección web"] if o["url"] else []) + \
                  ([f"el mismo texto lleva a {o['repetido']} destinos distintos"] if o["repetido"] else [])
        hs.append(nuevo_hallazgo("TR-55", "violacion" if firme else "incompleto", f"El texto del enlace «{o['texto']}» no dice adónde lleva", o["sel"], o["html"],
                                 detalle="El texto " + " y ".join(razones) + "." + (" No tiene texto alrededor ni nombre accesible que lo explique." if firme else
                                         " Verifique si el contexto o el nombre accesible explican su destino."),
                                 como_corregir="Escriba un texto que diga adónde lleva o qué hace (por ejemplo, «Descargar el formulario de postulación»), o agregue aria-label."))
    return veredicto(hs, True)


# ------------------------------------------------------------------ TR-28: múltiples vías (compara las páginas del sitio)
VIAS = {"navegacion": "menú de navegación", "busqueda": "buscador", "mapa": "mapa del sitio", "migas": "migas de pan", "indice": "índice o directorio"}


@criterio("TR-28", fase="sitio")
def multiples_vias(paginas, vista):
    """El sitio debe ofrecer más de una vía para llegar a sus páginas (menú de navegación, buscador, mapa del sitio, migas de pan, índice).
    Se cuentan las vías detectadas en cualquiera de las páginas evaluadas. Con menos de las exigidas es infracción si se evaluaron suficientes
    páginas y queda a revisión si fueron pocas. No se consideran las páginas excepcionales (acceso, formularios, configuración, pagos), que WCAG 2.4.5 exceptúa por ser pasos de un proceso."""
    con = [p for p in paginas if p.huella and not p.huella.get("excepcional")]  # los accesos, formularios y configuraciones se excluyen
    if not con:
        return None
    minimo, pmin = vista.numero("vias_minimas"), vista.numero("paginas_min_vias")
    presentes = [k for k in VIAS if any(p.huella["vias"].get(k) for p in con)]
    if len(presentes) >= minimo:
        return {p.url: ("sin_infraccion" if p in con else "no_aplicable", [], True) for p in paginas}
    firme = len(con) >= pmin
    faltan = ", ".join(VIAS[k] for k in VIAS if k not in presentes)
    detalle = (f"En las {len(con)} páginas evaluadas solo se detectó: {', '.join(VIAS[k] for k in presentes) or 'ninguna vía'}. Se exigen al menos {minimo} vías distintas "
               f"(no se encontró: {faltan}). El bot solo ve lo que hay en las páginas que visitó; verifique en el sitio completo.")
    h = nuevo_hallazgo("TR-28", "violacion" if firme else "incompleto", "El sitio parece ofrecer una sola vía para llegar a sus páginas", "no disponible", "",
                       detalle=detalle, como_corregir="Agregue otra vía además de la actual: un buscador, un mapa del sitio, migas de pan o un índice de contenidos.",
                       ubicacion="Todo el sitio")
    resultado = "infraccion" if firme else "sin_infraccion"
    return {p.url: ((resultado, [h] if p is con[0] else [], True) if p in con else ("no_aplicable", [], True)) for p in paginas}
