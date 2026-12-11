"""Pauta 2.1 (Accesible por teclado): TR-19 (teclado), TR-20 (sin trampas), TR-21 (atajos de una tecla) y TR-59 (sin excepción).

Modo de revisión profunda (pendiente): para TR-21 se podrían pulsar letras sueltas y observar si algo cambia. Hoy no se hace
porque podría activar acciones de la página. Ver docs/modo_revision_profunda.md.
"""
from dataclasses import replace

from bot_accesibilidad.analisis.contexto import Contexto
from bot_accesibilidad.analisis.modulos import criterio
from bot_accesibilidad.analisis.modulos.utilidades import JS_RUTA_UNICA, nuevo_hallazgo

JS_CLICABLES = "() => {" + JS_RUTA_UNICA + r"""
  const esc = window.__botEscuchas || [];
  const CLIC = new Set(['click', 'dblclick', 'mousedown', 'mouseup', 'pointerdown', 'pointerup', 'touchstart', 'touchend']);
  const conClic = new Set();
  for (const [t, el] of esc) if (CLIC.has(t) && el && el.nodeType === 1) conClic.add(el);
  const NATIVO = 'a[href],button,input:not([type=hidden]),select,textarea,summary,iframe,label,audio[controls],video[controls],[contenteditable=""],[contenteditable=true]';
  const INTERACTIVO = 'a[href],button,[role=button],[role=link],[role=menuitem],[role=tab],[role=checkbox],[role=radio],summary,label,[tabindex]:not([tabindex="-1"])';
  const enfocable = e => e.matches(NATIVO) || (e.hasAttribute('tabindex') && e.tabIndex >= 0);
  const cubierto = e => !!e.parentElement && !!e.parentElement.closest(INTERACTIVO);
  const vp = innerWidth * innerHeight;
  const out = {onclick: [], listeners: [], cursor: [], hook: !!window.__botEscuchas};
  let n = 0;
  for (const e of document.body.querySelectorAll('*')) {
    if (++n > 6000) break;
    if (['SCRIPT', 'STYLE', 'NOSCRIPT'].includes(e.tagName.toUpperCase()) || enfocable(e) || cubierto(e)) continue;
    const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
    if (!r.width || !r.height || cs.visibility === 'hidden' || cs.display === 'none') continue;
    const info = () => ({sel: ruta(e), html: e.outerHTML.slice(0, 500)}), grande = r.width * r.height > 0.6 * vp;
    if (e.hasAttribute('onclick')) { if (out.onclick.length < 50) out.onclick.push(info()); continue; }
    if (conClic.has(e) && !grande) { if (out.listeners.length < 50) out.listeners.push(info()); continue; }
    if (cs.cursor === 'pointer' && !grande && !e.querySelector(INTERACTIVO) && !(e.parentElement && getComputedStyle(e.parentElement).cursor === 'pointer')) {
      if (out.cursor.length < 50) out.cursor.push(info());
    }
  }
  return out;
}"""

JS_ATAJOS = r"""() => {
  const esc = window.__botEscuchas || [], T = new Set(['keydown', 'keypress', 'keyup']), cuenta = {};
  for (const [t, el] of esc) if (T.has(t) && (el === document || el === window || el === document.body || el === document.documentElement)) cuenta[t] = (cuenta[t] || 0) + 1;
  const teclas = [...document.querySelectorAll('[accesskey]')].map(e => ({sel: e.tagName.toLowerCase() + (e.id ? '#' + CSS.escape(e.id) : ''), tecla: e.getAttribute('accesskey'), html: e.outerHTML.slice(0, 300)}));
  return {hook: !!window.__botEscuchas, globales: cuenta, teclas: teclas.slice(0, 50)};
}"""


def _clicables(ctx):
    """Elementos con acción de clic que no se alcanzan con el teclado (se calcula una vez por página: lo usan TR-19 y TR-59)."""
    def calcular():
        d = ctx.page.evaluate(JS_CLICABLES)
        hs = [nuevo_hallazgo("TR-19", "violacion", "Elemento con acción de clic que no se puede alcanzar con el teclado", o["sel"], o["html"],
                             detalle="Tiene un atributo onclick pero no es un enlace, botón ni campo, y no se puede enfocar con Tab.",
                             como_corregir="Use un <button> o un <a href>, o agregue tabindex=0, un rol (role) y el manejo de Enter y Espacio.")
              for o in d["onclick"]]
        hs += [nuevo_hallazgo("TR-19", "incompleto", "Elemento con un escucha de clic que no se puede enfocar con el teclado", o["sel"], o["html"],
                              detalle="La página le asignó un evento de clic con JavaScript, pero no es enfocable. Puede ser un contenedor sin función propia.")
               for o in d["listeners"]]
        hs += [nuevo_hallazgo("TR-19", "incompleto", "Elemento que parece clicable (cursor de mano) pero no se puede enfocar", o["sel"], o["html"],
                              detalle="Muestra el cursor de mano pero no es un enlace, botón ni campo. Verifique si realiza alguna acción.")
               for o in d["cursor"]]
        return hs
    return ctx.memo("clicables", calcular)


def _teclado(ctx, tr):
    hs = [replace(h, regla=f"modulo_{tr}") for h in _clicables(ctx)]  # el mismo análisis sirve a ambos criterios
    infraccion = any(h.tipo == "violacion" for h in hs)
    return ("infraccion" if infraccion else "sin_infraccion"), hs, True  # no se puede probar toda la operación con teclado


@criterio("TR-19")
def teclado(page, ctx=None):
    return _teclado(ctx or Contexto(page), "TR-19")


@criterio("TR-59")
def teclado_sin_excepcion(page, ctx=None):
    return _teclado(ctx or Contexto(page), "TR-59")


@criterio("TR-20")
def sin_trampa_de_teclado(page, ctx=None):
    """Recorre la página con Tab. Hay trampa si el foco no sale de un elemento ni con Tab, Shift+Tab ni Escape."""
    ctx = ctx or Contexto(page)
    if not ctx.interaccion:
        return "no_evaluable", []
    rec = ctx.teclado()
    if rec.terminado == "sin_enfocables":
        return "no_aplicable", []
    if rec.terminado in ("saltado", "desactivado"):
        return "no_evaluable", []
    a = rec.atrapado
    if rec.terminado == "atrapado":
        return "infraccion", [nuevo_hallazgo("TR-20", "violacion", "El foco del teclado queda atrapado en este elemento", a.sel, a.html,
                                             detalle="El foco no sale con Tab, Shift+Tab ni Escape.",
                                             como_corregir="Permita salir del componente con Tab o Escape, o con un control visible para cerrarlo.")], False
    hs = []
    if rec.terminado == "tab_bloqueado":
        hs.append(nuevo_hallazgo("TR-20", "incompleto", "Este elemento no deja avanzar con Tab", a.sel, a.html,
                                 detalle="Tab no mueve el foco, pero Shift+Tab o Escape sí lo sacan. Revise si hay una salida evidente."))
    elif rec.terminado == "atrapado_marco":
        hs.append(nuevo_hallazgo("TR-20", "incompleto", "El foco permanece dentro de un marco incrustado (iframe)", a.sel, a.html,
                                 detalle="Tras muchas pulsaciones de Tab el foco sigue dentro del marco. Revise si se puede salir con el teclado."))
    elif rec.terminado == "ciclo_parcial":
        hs.append(nuevo_hallazgo("TR-20", "incompleto", "El recorrido con Tab repite un tramo sin avanzar", rec.paradas[-1].sel if rec.paradas else "html",
                                 detalle="Es posible que una parte de la página no se alcance con el teclado. Revise el recorrido a mano."))
    return "sin_infraccion", hs, bool(hs)


@criterio("TR-21")
def atajos_de_una_tecla(page, ctx=None):
    """Detecta atajos de teclado globales y accesskey, sin pulsar teclas. Siempre queda para revisión manual."""
    ctx = ctx or Contexto(page)
    d = page.evaluate(JS_ATAJOS)
    hs = []
    if d["globales"]:
        resumen = ", ".join(f"{t}: {n}" for t, n in sorted(d["globales"].items()))
        hs.append(nuevo_hallazgo("TR-21", "incompleto", "La página registra escuchas de teclado globales", "html",
                                 detalle=f"Eventos de teclado en toda la página ({resumen}). Verifique que ningún atajo se active con una sola letra, "
                                         "número o símbolo, o que se pueda desactivar o cambiar."))
    hs += [nuevo_hallazgo("TR-21", "incompleto", f"Atajo de teclado definido con accesskey=«{k['tecla']}»", k["sel"], k["html"],
                          detalle="Los accesskey pueden chocar con los atajos del lector de pantalla o del navegador.") for k in d["teclas"]]
    return "sin_infraccion", hs, True
