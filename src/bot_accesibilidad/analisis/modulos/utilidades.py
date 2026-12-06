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
