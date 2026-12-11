"""Texto "dónde está" de cada hallazgo, para investigadores no técnicos.

Se construye solo con lo que el usuario ve en la página (texto, etiquetas, secciones y encabezados), nunca con los
nombres internos del código (clases, identificadores), que suelen carecer de significado. Es determinista y no usa IA.
"""
import logging

from bot_accesibilidad import config

log = logging.getLogger(__name__)

JS_UBICACION = r"""(sels) => {
  const TAG = {A:'enlace', BUTTON:'botón', IMG:'imagen', SVG:'ícono o gráfico', IFRAME:'contenido incrustado', VIDEO:'video',
    AUDIO:'audio', H1:'encabezado', H2:'encabezado', H3:'encabezado', H4:'encabezado', H5:'encabezado', H6:'encabezado',
    P:'párrafo', LI:'elemento de lista', UL:'lista', OL:'lista numerada', TABLE:'tabla', TD:'celda de tabla',
    TH:'celda de encabezado', LABEL:'etiqueta de formulario', FORM:'formulario', SELECT:'lista desplegable',
    TEXTAREA:'campo de texto', NAV:'menú de navegación', HEADER:'encabezado de página', FOOTER:'pie de página',
    MAIN:'contenido principal', ASIDE:'barra lateral', SECTION:'sección', ARTICLE:'artículo', FIGURE:'figura',
    CANVAS:'gráfico', OBJECT:'objeto incrustado'};
  const ROL = {button:'botón', link:'enlace', img:'imagen', heading:'encabezado', tab:'pestaña', menuitem:'elemento de menú',
    checkbox:'casilla de verificación', radio:'opción', switch:'interruptor', textbox:'campo de texto',
    combobox:'lista desplegable', slider:'control deslizante', dialog:'ventana de diálogo', alert:'aviso'};
  const REG = {HEADER:'el encabezado de la página', NAV:'el menú de navegación', MAIN:'el contenido principal',
    FOOTER:'el pie de página', ASIDE:'la barra lateral', FORM:'un formulario'};
  const REGROL = {banner:'el encabezado de la página', navigation:'el menú de navegación', main:'el contenido principal',
    contentinfo:'el pie de página', complementary:'la barra lateral', search:'el buscador', form:'un formulario'};
  const limpiar = t => (t || '').replace(/\s+/g, ' ').trim();
  // solo texto con sentido: descarta "123", "x", códigos y símbolos
  const legible = t => { t = limpiar(t); return /[A-Za-zÁÉÍÓÚÜáéíóúüÑñ]{3,}/.test(t) ? (t.length > 60 ? t.slice(0, 59) + '…' : t) : ''; };
  const heads = [...document.querySelectorAll('h1,h2,h3,h4,h5,h6,[role=heading]')];
  const alto = Math.max(document.documentElement.scrollHeight, 1);
  return sels.map(sel => {
    let e; try { e = document.querySelector(sel); } catch (x) { return null; }
    if (!e) return null;
    const tag = e.tagName.toUpperCase(), rol = e.getAttribute('role');
    let tipo;
    if (rol && ROL[rol]) tipo = ROL[rol];
    else if (tag === 'INPUT') {
      const t = (e.type || 'text').toLowerCase();
      tipo = ['submit', 'button', 'reset', 'image'].includes(t) ? 'botón' : t === 'checkbox' ? 'casilla de verificación' : t === 'radio' ? 'opción' : 'campo de formulario';
    } else tipo = TAG[tag] || (limpiar(e.textContent) ? 'texto' : 'bloque de contenido');
    const texto = legible(e.getAttribute('aria-label')) || (tag === 'IMG' ? legible(e.getAttribute('alt')) : legible(e.textContent))
      || legible(e.getAttribute('title')) || (tag === 'SVG' ? legible((e.querySelector('title') || {}).textContent) : '');
    let seccion = '';
    for (let p = e.parentElement; p; p = p.parentElement) {
      const r = p.getAttribute('role'), tg = p.tagName.toUpperCase();
      if (r && REGROL[r]) { seccion = REGROL[r]; break; }
      if ((tg === 'HEADER' || tg === 'FOOTER') && p.closest('article,section,main,aside,nav,[role=main]')) continue;
      if (REG[tg]) { seccion = REG[tg]; break; }
      if (tg === 'SECTION' || r === 'region') { const l = legible(p.getAttribute('aria-label')); if (l) { seccion = 'la región «' + l + '»'; break; } }
    }
    let encabezado = '';
    if (/^H[1-6]$/.test(tag) || rol === 'heading') encabezado = legible(e.textContent);
    else for (const h of heads) {
      if (h === e || h.contains(e)) continue;
      if (h.compareDocumentPosition(e) & Node.DOCUMENT_POSITION_FOLLOWING) { const t = legible(h.textContent); if (t) encabezado = t; }
    }
    const r = e.getBoundingClientRect();
    const visible = r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden';
    const pct = Math.round(Math.min(Math.max((r.top + window.scrollY) / alto, 0), 1) * 100);
    return {tipo, texto, seccion, encabezado, pct, visible};
  });
}"""


def _mayuscula(t):
    return t[:1].upper() + t[1:]


def formatear(d):
    """Convierte los datos del navegador en un texto de hasta tres líneas."""
    if not d:
        return "No determinada (el elemento está en un marco incrustado o ya no existe en la página)"
    tipo, texto = d["tipo"], d["texto"]
    if texto:
        l1 = f"{_mayuscula(tipo)} «{texto}»"
    elif tipo == "encabezado":
        l1 = "Encabezado vacío (sin texto)"
    elif tipo == "imagen":
        l1 = "Imagen sin texto alternativo"
    elif tipo in ("enlace", "botón"):
        l1 = f"{_mayuscula(tipo)} sin texto"
    else:
        l1 = _mayuscula(tipo)
    l2 = " · ".join(p for p in (f"En {d['seccion']}" if d["seccion"] else "",
                                 f"después del encabezado «{d['encabezado']}»" if d["encabezado"] else "") if p)
    if not d["visible"]:
        l3 = "Elemento oculto o sin tamaño en la página"
    else:
        zona = "parte superior" if d["pct"] < 34 else "parte central" if d["pct"] < 67 else "parte inferior"
        l3 = f"{_mayuscula(zona)} de la página (≈{d['pct']} %)"
    return "\n".join(x for x in (l1, l2, l3) if x)


def describir_hallazgos(page, hallazgos):
    """Completa h.ubicacion de una lista de hallazgos (con la ventana en su tamaño actual)."""
    hallazgos = [h for h in hallazgos if not h.ubicacion]
    if hallazgos:
        for h, d in zip(hallazgos, page.evaluate(JS_UBICACION, [h.selector for h in hallazgos])):
            h.ubicacion = formatear(d)


def describir(page, res, tope=config.UBICACIONES_POR_CRITERIO):
    """Completa h.ubicacion de los primeros hallazgos de cada criterio. Debe ejecutarse antes de las capturas."""
    # primero las infracciones y luego los elementos por revisar, hasta `tope` por criterio
    describir_hallazgos(page, [h for x in res.values() for h in sorted(x.hallazgos, key=lambda h: h.tipo != "violacion")[:tope]])
