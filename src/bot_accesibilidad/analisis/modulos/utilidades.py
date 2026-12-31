"""Piezas JavaScript compartidas por los módulos de evaluación."""

# Función JS `ruta(e)`: selector CSS único del elemento (ancestros con :nth-of-type, o #id si lo tiene)
JS_RUTA_UNICA = r"""
  const ruta = e => { const p = []; while (e && e.nodeType === 1 && e !== document.documentElement) {
      let s = e.tagName.toLowerCase();
      if (e.id) { p.unshift(s + '#' + CSS.escape(e.id)); break; }
      const hs = e.parentElement ? [...e.parentElement.children].filter(x => x.tagName === e.tagName) : [];
      if (hs.length > 1) s += ':nth-of-type(' + (hs.indexOf(e) + 1) + ')';
      p.unshift(s); e = e.parentElement; }
    return p.join(' > '); };
"""

# Igual que ruta(e) pero atraviesa los shadow DOM: "host >> elemento interno"
JS_RUTA_PROFUNDA = JS_RUTA_UNICA + r"""
  const rutaProf = e => { const partes = []; let n = e; while (n) { partes.unshift(ruta(n));
      const r = n.getRootNode(); n = r instanceof ShadowRoot ? r.host : null; } return partes.join(' >> '); };
"""

# Funciones JS `estilo(e)` (propiedades visuales del elemento, su contenedor y sus pseudoelementos) y `fondo(e)` (color de
# fondo efectivo [r, g, b], o null si hay una imagen o degradado debajo y no se puede calcular).
JS_ESTILO = r"""
  const P = ['outlineStyle', 'outlineWidth', 'outlineColor', 'outlineOffset', 'boxShadow', 'borderTopWidth', 'borderTopStyle',
    'borderTopColor', 'borderBottomWidth', 'borderBottomColor', 'borderLeftWidth', 'borderLeftColor', 'borderRightWidth',
    'borderRightColor', 'backgroundColor', 'color', 'textDecorationLine', 'opacity', 'transform', 'filter', 'clipPath', 'position',
    'width', 'height'];
  const PP = ['outlineStyle', 'outlineWidth', 'boxShadow', 'backgroundColor', 'borderTopColor'];
  const PS = ['content', 'backgroundColor', 'boxShadow', 'outlineStyle', 'borderTopWidth', 'borderTopColor', 'display'];
  const tomar = (cs, ps) => { const o = {}; for (const p of ps) o[p] = cs[p]; return o; };
  const estilo = e => ({el: tomar(getComputedStyle(e), P), padre: e.parentElement ? tomar(getComputedStyle(e.parentElement), PP) : null,
    before: tomar(getComputedStyle(e, '::before'), PS), after: tomar(getComputedStyle(e, '::after'), PS)});
  const fondo = e => { const capas = [];
    for (let n = e; n && n.nodeType === 1; n = n.parentElement) { const cs = getComputedStyle(n);
      if (cs.backgroundImage && cs.backgroundImage !== 'none') return null;
      const m = cs.backgroundColor.match(/[\d.]+/g);
      if (m) { const a = m.length > 3 ? +m[3] : 1; if (a > 0) capas.push([+m[0], +m[1], +m[2], a]); if (a >= 1) break; } }
    let base = [255, 255, 255];
    for (let i = capas.length - 1; i >= 0; i--) { const [r, g, b, a] = capas[i]; base = [r * a + base[0] * (1 - a), g * a + base[1] * (1 - a), b * a + base[2] * (1 - a)]; }
    return base.map(Math.round); };
"""


def js_vis(minimo=0, ge=False, opacidad=None):
    """Función JS `vis(e)`: el elemento se ve (mide más de `minimo` px por lado, o al menos `minimo` si ge=True, no está oculto y,
    opcionalmente, cumple una condición de opacidad). Una sola definición para todos los módulos."""
    op = ">=" if ge else ">"
    extra = f" && {opacidad}" if opacidad else ""
    return (f"const vis = e => {{ const r = e.getBoundingClientRect(), cs = getComputedStyle(e); return r.width {op} {minimo} && "
            f"r.height {op} {minimo} && cs.visibility !== 'hidden' && cs.display !== 'none'{extra}; }};")


def veredicto(hallazgos, sujeto=None):
    """Resultado de un criterio a partir de sus hallazgos: infracción si alguno es violación. `sujeto` agrega el indicador de revisión."""
    r = "infraccion" if any(h.tipo == "violacion" for h in hallazgos) else "sin_infraccion"
    return (r, hallazgos) if sujeto is None else (r, hallazgos, sujeto)


def nuevo_hallazgo(tr, tipo, descripcion, selector, fragmento="", detalle=None, como_corregir=None, ubicacion=None):
    """Hallazgo de un módulo propio (tipo: 'violacion' o 'incompleto', este último para revisión manual)."""
    from bot_accesibilidad.analisis.privacidad import limpiar_html
    from bot_accesibilidad.modelos import Hallazgo
    return Hallazgo(tipo=tipo, regla=f"modulo_{tr}", descripcion=descripcion, selector=selector or "no disponible",
                    fragmento=limpiar_html(fragmento), detalle=detalle, como_corregir=como_corregir, ubicacion=ubicacion)
