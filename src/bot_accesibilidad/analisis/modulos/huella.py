"""Huella de una página: los datos que se comparan entre páginas para TR-28, TR-41, TR-42 y TR-43.

Se extrae al terminar el análisis de cada página (solo lectura del DOM: no hace clic, no escribe ni envía nada) y se guarda en memoria.
Cuando termina el recorrido del sitio, los módulos de fase «sitio» (pautas 2.4 y 3.2) comparan las huellas. La huella no se guarda en la
base de datos.

Estructura: {"vias": {...}, "bloques": [...], "ayuda": [...], "funciones": {...}}.
"""
from bot_accesibilidad.analisis.listas import de as listas_de
from bot_accesibilidad.analisis.modulos.utilidades import JS_RUTA_UNICA

# Detección de menús de navegación, con o sin marcado: los marcados (nav, role=navigation) y los bloques casi solo de enlaces que están en la
# cabecera, el pie o el tercio superior de la página. Define `menus()`; lo usan esta huella y TR-7. Requiere JS_RUTA_UNICA.
JS_MENUS = r"""
  const TOPE = {{num:max_enlaces_huella}}, MINNAV = {{num:min_enlaces_navegacion}}, DENS = {{num:densidad_min_enlaces_menu_pct}}, ZONA = {{num:zona_superior_menu_pct}};
  const MIGAS = {{lista:via_migas}};
  const vis = e => { const r = e.getBoundingClientRect(), cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none'; };
  const norm = t => (t || '').trim().replace(/\s+/g, ' ').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  const region = e => e.closest('header,[role=banner]') ? 'cabecera' : e.closest('footer,[role=contentinfo]') ? 'pie'
    : e.closest('aside,[role=complementary]') ? 'lateral' : e.closest('main,[role=main]') ? 'principal' : 'otra';
  const nombre = e => norm(e.getAttribute('aria-label') || e.innerText || e.textContent || e.value || e.title || e.placeholder || '').slice(0, 80);
  const texto = e => (e.getAttribute('aria-label') || e.innerText || e.textContent || e.value || e.title || e.placeholder || '').trim().replace(/\s+/g, ' ').slice(0, 80);
  const esMigas = e => MIGAS.test(e.getAttribute('aria-label') || '') || MIGAS.test(typeof e.className === 'string' ? e.className : '') || MIGAS.test(e.id || '');
  const enlacesDe = c => { const v = new Set(), r = [];
    for (const a of c.querySelectorAll('a[href]')) { if (!vis(a)) continue; const t = nombre(a); if (!t || v.has(t)) continue; v.add(t); r.push(t); if (r.length >= TOPE) break; }
    return r; };
  const menus = () => {
    const marcados = [...document.querySelectorAll('nav, [role=navigation]')], out = [];
    for (const nav of marcados) {
      if (!vis(nav) || esMigas(nav)) continue;  // las migas cambian en cada página
      const en = enlacesDe(nav);
      if (en.length >= MINNAV) out.push({marcado: true, region: region(nav), nombre: norm(nav.getAttribute('aria-label') || ''), enlaces: en, sel: ruta(nav), html: nav.outerHTML.slice(0, 300)});
    }
    const limite = Math.max(document.documentElement.scrollHeight, 1) * ZONA / 100, elegidos = [];
    for (const c of document.body.querySelectorAll('ul, ol, div, section, aside, header, footer, td')) {
      if (elegidos.some(x => x.contains(c)) || marcados.some(m => m.contains(c) || c.contains(m)) || !vis(c) || esMigas(c)) continue;
      const links = [...c.querySelectorAll('a[href]')].filter(vis);
      if (links.length < MINNAV || links.length > 80) continue;
      const total = (c.innerText || '').replace(/\s+/g, '').length;
      if (!total) continue;
      const enl = links.reduce((n, a) => n + (a.innerText || '').replace(/\s+/g, '').length, 0);
      if (100 * enl / total < DENS) continue;
      const r = c.getBoundingClientRect();
      if (!(c.closest('header,[role=banner],footer,[role=contentinfo]') || (r.top + window.scrollY) < limite)) continue;
      const en = enlacesDe(c);
      if (en.length < MINNAV) continue;
      elegidos.push(c);
      out.push({marcado: false, region: region(c), nombre: '', enlaces: en, sel: ruta(c), html: c.outerHTML.slice(0, 300)});
    }
    return {menus: out, hayMarcados: marcados.some(vis)};
  };
"""

JS_HUELLA = "() => {" + JS_RUTA_UNICA + JS_MENUS + r"""
  const BUSQ = {{lista:funcion_buscar}}, INI = {{lista:funcion_inicio}}, ACC = {{lista:funcion_acceso}}, IDI = {{lista:funcion_idioma}},
        IMP = {{lista:funcion_imprimir}}, AYU = {{lista:mecanismo_ayuda}}, MAPA = {{lista:via_mapa_sitio}}, IND = {{lista:via_indice}},
        EXC = {{lista:pagina_excepcional}}, MINCAMPOS = {{num:min_campos_pagina_excepcional}};
  const bloques = menus().menus;

  // vías para llegar a una página
  const interactivos = [...document.querySelectorAll('a[href], button, [role=button], input[type=submit], input[type=button], input[type=search], input[type=text], [role=search]')].filter(vis);
  const hay = (re, e) => re.test(texto(e)) || re.test(e.getAttribute('title') || '') || re.test(e.getAttribute('placeholder') || '');
  const buscador = !!(document.querySelector('[role=search], input[type=search]')
    || interactivos.some(e => (e.tagName === 'INPUT' || e.tagName === 'BUTTON') && hay(BUSQ, e)));
  const mapa = [...document.querySelectorAll('a[href]')].some(a => MAPA.test(texto(a)) || MAPA.test(a.getAttribute('href') || ''));
  const migas = [...document.querySelectorAll('[aria-label], [class], [id]')].some(e => (MIGAS.test(e.getAttribute('aria-label') || '')
    || MIGAS.test(typeof e.className === 'string' ? e.className : '') || MIGAS.test(e.id || '')) && vis(e));
  const indice = [...document.querySelectorAll('a[href]')].some(a => vis(a) && IND.test(texto(a)));

  // mecanismos de ayuda y su posición respecto del resto del contenido
  const ayuda = [], total = interactivos.length || 1;
  interactivos.forEach((e, i) => {
    if (ayuda.length >= 20) return;
    const t = texto(e);
    if (t && t.length <= 60 && AYU.test(t)) ayuda.push({texto: norm(t), region: region(e), posicion: Math.round(100 * i / total), sel: ruta(e)});
  });

  // componentes con la misma función (cómo se llaman)
  const funciones = {};
  const buscar = [['buscar', BUSQ, e => e.tagName === 'INPUT' || e.tagName === 'BUTTON' || e.getAttribute('role') === 'search' || e.tagName === 'A'],
                  ['inicio', INI, e => e.tagName === 'A'], ['acceso', ACC, e => e.tagName === 'A' || e.tagName === 'BUTTON'],
                  ['idioma', IDI, e => e.tagName === 'A' || e.tagName === 'BUTTON'], ['imprimir', IMP, e => e.tagName === 'A' || e.tagName === 'BUTTON']];
  for (const [clave, re, ok] of buscar) {
    for (const e of interactivos) {
      if (!ok(e)) continue;
      const t = texto(e);
      if (!t || t.length > 40 || !re.test(t)) continue;
      funciones[clave] = {nombre: norm(t), texto: t, region: region(e), sel: ruta(e)};
      break;
    }
  }
  // páginas excepcionales (acceso, formularios, configuración): no obligan a mantener el orden de la navegación
  let excepcional = '';
  if ([...document.querySelectorAll('input[type=password]')].some(vis)) excepcional = 'tiene un campo de contraseña (acceso)';
  else {
    const campos = f => [...f.querySelectorAll('input, select, textarea')].filter(c => vis(c) && !/^(hidden|submit|button|image|reset|search)$/i.test(c.type || '')).length;
    if ([...document.forms].some(f => campos(f) >= MINCAMPOS)) excepcional = `tiene un formulario con ${MINCAMPOS} campos o más`;
    else {
      const h1 = document.querySelector('h1'), donde = norm(decodeURIComponent(location.pathname).replace(/[-_/.]+/g, ' ') + ' ' + document.title + ' ' + (h1 ? h1.innerText : ''));
      if (EXC.test(donde)) excepcional = 'su dirección o título indica acceso, formulario o configuración';
    }
  }
  return {excepcional, vias: {navegacion: bloques.length > 0, busqueda: buscador, mapa, migas, indice}, bloques, ayuda, funciones};
}"""


def extraer(page, ctx=None):
    """Huella de la página actual (ver el docstring del módulo)."""
    return page.evaluate(listas_de(page, ctx).aplicar(JS_HUELLA))


# ------------------------------------------------------------------ comparación entre páginas (sin listas: solo ordena y cuenta)
def mas_frecuente(valores):
    """El valor más repetido (el primero en aparecer si hay empate) y cuántas veces aparece."""
    cuenta = {}
    for v in valores:
        cuenta[v] = cuenta.get(v, 0) + 1
    mejor = max(cuenta.values())
    return next(v for v in cuenta if cuenta[v] == mejor), mejor


def orden_distinto(ref, otra, minimo):
    """Compara el orden de los elementos que dos listas tienen en común. Devuelve (en el orden de ref, en el orden de otra) si hay al menos
    `minimo` elementos en común y su orden relativo difiere; si no, None. Agregar o quitar elementos no cuenta como cambio de orden."""
    en_otra, en_ref = set(otra), set(ref)
    a, b = [x for x in ref if x in en_otra], [x for x in otra if x in en_ref]
    return (a, b) if len(a) >= minimo and a != b else None


def parecidos_pct(a, b):
    """Porcentaje de elementos en común respecto de la lista más corta."""
    return 100 * len(set(a) & set(b)) / max(1, min(len(set(a)), len(set(b))))
