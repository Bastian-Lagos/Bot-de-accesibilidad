"""Pauta 2.3 (Convulsiones y reacciones físicas): TR-24 (tres destellos o por debajo del umbral).

Medir los destellos de verdad exige muestrear fotogramas de la página, algo lento que queda para el modo de revisión profunda
(docs/modo_revision_profunda.md). Hoy el bot solo detecta *candidatos*: animaciones CSS que alternan color u opacidad más de tres veces por
segundo y medios que podrían contener destellos (video con reproducción automática, GIF, canvas).
"""
from bot_accesibilidad.analisis.modulos import criterio
from bot_accesibilidad.analisis.modulos.utilidades import JS_RUTA_UNICA, nuevo_hallazgo

MAX_ELEMENTOS = 15
AREA_UMBRAL = 341 * 256  # px²: ≈ 25 % de un campo visual de 10° a 1024×768 (el umbral de «destello general» de WCAG)
PROPIEDADES = ("opacity", "background-color", "backgroundColor", "color", "visibility", "filter", "border-color", "borderColor", "outline-color", "outlineColor")

JS_DESTELLOS = r"""(props) => {
""" + JS_RUTA_UNICA + r"""
  const vis = e => { const r = e.getBoundingClientRect(), cs = getComputedStyle(e); return r.width > 1 && r.height > 1 && cs.visibility !== 'hidden' && cs.display !== 'none'; };
  const out = {rapidas: [], medios: []};
  const visto = new Set();
  for (const a of document.getAnimations()) {
    const e = a.effect && a.effect.target; if (!e || visto.has(e) || a.transitionProperty || !vis(e)) continue;
    const t = a.effect.getComputedTiming(), ciclo = t.duration;
    if (!(typeof ciclo === 'number' && ciclo > 0 && ciclo <= 333) || !(t.iterations === Infinity || t.iterations * ciclo >= 1000)) continue;  // > 3 ciclos por segundo
    const tocadas = new Set(); try { for (const k of a.effect.getKeyframes()) for (const p of Object.keys(k)) tocadas.add(p); } catch (x) {}
    const rel = props.filter(p => tocadas.has(p)); if (!rel.length) continue;
    visto.add(e); const r = e.getBoundingClientRect();
    out.rapidas.push({sel: ruta(e), html: e.outerHTML.slice(0, 300), ciclo: Math.round(ciclo), hz: Math.round(10000 / ciclo) / 10, area: Math.round(r.width * r.height), props: rel.slice(0, 3).join(', ')});
  }
  for (const e of document.querySelectorAll('video[autoplay],canvas,img[src*=".gif" i],img[src*=".apng" i]')) {
    if (!vis(e)) continue; const r = e.getBoundingClientRect(); if (r.width * r.height < 4000) continue;
    out.medios.push({sel: ruta(e), html: e.outerHTML.slice(0, 200), tipo: e.tagName.toLowerCase(), area: Math.round(r.width * r.height)});
    if (out.medios.length >= 15) break;
  }
  return out;
}"""


@criterio("TR-24")
def tres_destellos(page, ctx=None):
    """Infracción: animación CSS infinita que alterna color u opacidad a más de 3 Hz sobre un área mayor al umbral (≈ 341×256 px). Si el área es
    menor, o si solo hay medios que podrían tener destellos (video automático, GIF, canvas), queda como candidato para revisión."""
    d = page.evaluate(JS_DESTELLOS, list(PROPIEDADES))
    hs = []
    for a in d["rapidas"][:MAX_ELEMENTOS]:
        grande = a["area"] >= AREA_UMBRAL
        hs.append(nuevo_hallazgo(
            "TR-24", "violacion" if grande else "incompleto", "Animación que alterna color u opacidad más de 3 veces por segundo", a["sel"], a["html"],
            detalle=f"Cambia {a['props']} cada {a['ciclo']} ms (≈ {a['hz']:g} ciclos por segundo) sobre {a['area']} px²" +
                    (f"; supera el área de {AREA_UMBRAL} px² a partir de la cual se considera un destello general." if grande else
                     f"; es menor que el área de {AREA_UMBRAL} px², por lo que podría quedar bajo el umbral. Confirme con el analizador de destellos (PEAT)."),
            como_corregir="Reduzca la frecuencia a menos de 3 destellos por segundo, disminuya el área que cambia o elimine el efecto."))
    for m in d["medios"]:
        if len(hs) < MAX_ELEMENTOS:
            hs.append(nuevo_hallazgo("TR-24", "incompleto", "Contenido animado que podría contener destellos", m["sel"], m["html"],
                                     detalle=f"{m['tipo']} de {m['area']} px². El bot no muestrea fotogramas (modo de revisión profunda pendiente).",
                                     como_corregir="Verifique que el contenido no destelle más de 3 veces por segundo (por ejemplo, con la herramienta PEAT)."))
    if not hs:
        return "no_aplicable", []  # sin animaciones ni medios animados no puede haber destellos
    return ("infraccion" if any(h.tipo == "violacion" for h in hs) else "sin_infraccion"), hs
