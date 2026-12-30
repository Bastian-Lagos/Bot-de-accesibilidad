"""Pauta 3.1 (Legible): TR-56 (idioma de las partes)."""
import re

from bot_accesibilidad.analisis.listas import de as listas_de
from bot_accesibilidad.analisis.modulos import criterio
from bot_accesibilidad.analisis.modulos.utilidades import JS_RUTA_UNICA, nuevo_hallazgo

IDIOMAS = {"es": "español", "en": "inglés", "pt": "portugués", "fr": "francés"}
LISTAS = {"es": "palabras_vacias_es", "en": "palabras_vacias_en", "pt": "palabras_vacias_pt", "fr": "palabras_vacias_fr"}

JS_PASAJES = "() => {" + JS_RUTA_UNICA + r"""
  const MINP = {{num:palabras_min_idioma}}, MAX = 400, out = [];
  const raiz = (document.documentElement.getAttribute('lang') || '').trim().toLowerCase().split('-')[0];
  for (const e of document.querySelectorAll('p,li,td,th,dd,blockquote,figcaption,h1,h2,h3,h4,h5,h6,span,div,a,button,label')) {
    if (out.length >= MAX) break;
    if (e.closest('script,style,code,pre,[translate=no],.notranslate')) continue;
    if ([...e.children].some(c => /^(P|LI|DIV|UL|OL|TABLE|BLOCKQUOTE|H[1-6])$/.test(c.tagName))) continue;
    const t = (e.innerText || '').trim().replace(/\s+/g, ' ');
    if (t.split(' ').length < MINP || t.length > 600) continue;
    const r = e.getBoundingClientRect(); if (r.width === 0 || r.height === 0) continue;
    const m = e.closest('[lang]'), lang = m ? (m.getAttribute('lang') || '').trim().toLowerCase().split('-')[0] : raiz;
    out.push({sel: ruta(e), html: e.outerHTML.slice(0, 300), texto: t.slice(0, 300), lang, declarado: !!m && m !== document.documentElement});
  }
  return {raiz, pasajes: out};
}"""


def _cuenta(vista, nombre, texto):
    return len(vista.regex(nombre).findall(texto))


@criterio("TR-56")
def idioma_de_las_partes(page, ctx=None):
    """Pasajes de varias palabras escritos en un idioma distinto al declarado para ellos (la página o el ancestro con `lang`) y sin marcar. Reconoce español,
    inglés, portugués y francés por sus palabras más comunes (`palabras_vacias_*`); es una pista, no un detector de idiomas. Nombres propios y términos
    técnicos aislados no se señalan porque se exige un mínimo de palabras y de coincidencias."""
    L = listas_de(page, ctx)
    d = page.evaluate(L.aplicar(JS_PASAJES))
    if not d["raiz"] or d["raiz"] not in IDIOMAS:
        return "no_evaluable", []  # sin idioma de la página (lo señala axe-core) o un idioma que no se sabe reconocer
    minimo, pct, tope = L.numero("coincidencias_min_idioma"), L.numero("proporcion_min_palabras_vacias_pct"), L.numero("max_candidatos_pagina")
    hs, marcados = [], []
    for p in d["pasajes"]:
        if len(hs) >= tope:
            break
        esperado = p["lang"] if p["lang"] in IDIOMAS else d["raiz"]
        if any(p["texto"] in m for m in marcados):
            continue  # ya está dentro de un pasaje señalado
        palabras = max(1, len(re.findall(r"\w+", p["texto"])))
        puntaje = {i: _cuenta(L, LISTAS[i], p["texto"]) for i in IDIOMAS}
        otro = max((i for i in IDIOMAS if i != esperado), key=lambda i: puntaje[i])
        if puntaje[otro] >= minimo and puntaje[otro] * 100 >= pct * palabras and puntaje[otro] >= 2 * max(1, puntaje[esperado]):
            marcados.append(p["texto"])
            hs.append(nuevo_hallazgo(
                "TR-56", "incompleto", f"Pasaje que parece estar en {IDIOMAS[otro]} sin marcar su idioma: «{p['texto'][:80]}»", p["sel"], p["html"],
                detalle=f"La página (o su contenedor) declara {IDIOMAS[esperado]} y este texto contiene palabras típicas del {IDIOMAS[otro]}.",
                como_corregir=f'Agregue el atributo lang="{otro}" al elemento que contiene el pasaje, salvo que sea un nombre propio o un término técnico.'))
    return "sin_infraccion", hs, True
