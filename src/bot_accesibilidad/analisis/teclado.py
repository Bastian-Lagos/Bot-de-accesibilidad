"""Recorrido de la página con el teclado (Tab), una sola vez por página, compartido por varios criterios.

Solo se pulsa Tab, Shift+Tab y Escape: nunca Enter, espacio ni clics, de modo que no se activa nada. El ritmo está limitado
(TECLADO_PULSACIONES_POR_SEGUNDO) y se reduce solo si la página tarda en responder. Para no caer en bucles infinitos, el
recorrido termina al volver al primer elemento, al salir del contenido, al detectar un foco atrapado, al repetirse elementos
sin avanzar, al pasar el tiempo máximo de la página o, como último recurso, tras TECLADO_MAX_SEGURIDAD pulsaciones.
Mientras dura, la protección bloquea navegaciones y envíos de datos (ver proteccion.py).
"""
import logging
import time
from collections import Counter
from dataclasses import dataclass, field

from bot_accesibilidad import config
from bot_accesibilidad.analisis.modulos.utilidades import JS_ESTILO, JS_RUTA_PROFUNDA
from bot_accesibilidad.analisis.proteccion import Proteccion

log = logging.getLogger(__name__)

JS_PREPARAR = "() => {" + JS_RUTA_PROFUNDA + JS_ESTILO + r"""
  window.__botAntes = new Map();
  const SEL = 'a[href],button,input:not([type=hidden]),select,textarea,summary,iframe,[tabindex],[contenteditable=""],[contenteditable=true],audio[controls],video[controls]';
  let esperados = 0;
  for (const e of document.querySelectorAll(SEL)) {
    const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
    if (!r.width || !r.height || cs.visibility === 'hidden' || cs.display === 'none' || e.disabled) continue;
    if (e.tabIndex >= 0) esperados++;
    window.__botAntes.set(e, estilo(e));  // estado sin foco, para compararlo después
  }
  return {esperados};
}"""

# Al enfocar, muchos sitios animan el indicador (transition sobre box-shadow, outline o color). Medirlo de inmediato da valores a medias
# («sombra de 0 px»); por eso se espera a que terminen las animaciones finitas del elemento y, por si el cambio no es una transición CSS,
# se repite la lectura hasta que dos seguidas coincidan (máximo ~300 ms). Si no se estabiliza, `estable` es falso y los criterios de foco
# no lo toman como prueba de infracción.
JS_PARADA = "async () => {" + JS_RUTA_PROFUNDA + JS_ESTILO + r"""
  let a = document.activeElement;
  while (a && a.shadowRoot && a.shadowRoot.activeElement) a = a.shadowRoot.activeElement;
  if (!a || a === document.body || a === document.documentElement) return null;
  const esp = ms => new Promise(r => setTimeout(r, ms));
  let estable = true;
  try {
    const fin = a.getAnimations({subtree: true}).filter(x => { const t = x.effect && x.effect.getComputedTiming(); return t && isFinite(t.endTime); });
    if (fin.length) await Promise.race([Promise.allSettled(fin.map(x => x.finished)), esp(600)]);
    let previo = JSON.stringify(estilo(a));
    estable = false;
    for (let i = 0; i < 10; i++) { await esp(30); const actual = JSON.stringify(estilo(a)); if (actual === previo) { estable = true; break; } previo = actual; }
  } catch (e) { estable = true; }
  const r = a.getBoundingClientRect();
  return {sel: rutaProf(a), tag: a.tagName.toUpperCase(), rol: a.getAttribute('role'), tabindex: a.tabIndex, attrTab: a.getAttribute('tabindex'),
    rect: {x: r.x, y: r.y + window.scrollY, w: r.width, h: r.height}, visible: r.width > 0 && r.height > 0,
    antes: (window.__botAntes && window.__botAntes.get(a)) || null, despues: estilo(a), fondo: fondo(a), fondoPadre: a.parentElement ? fondo(a.parentElement) : null, html: a.outerHTML.slice(0, 500), estable};
}"""


@dataclass
class Parada:
    n: int
    sel: str
    tag: str
    rol: str | None
    tabindex: int
    attr_tab: str | None
    rect: dict
    visible: bool
    antes: dict | None
    despues: dict
    fondo: list | None
    fondo_padre: list | None
    html: str
    estable: bool = True  # el estilo dejó de cambiar tras el foco (las transiciones terminaron)


@dataclass
class Recorrido:
    paradas: list = field(default_factory=list)
    terminado: str = "pendiente"  # ciclo | salio | atrapado | atrapado_marco | tab_bloqueado | ciclo_parcial | saltado | sin_enfocables | desactivado
    atrapado: Parada | None = None
    cambios: list = field(default_factory=list)  # (selector del elemento enfocado, tipo, detalle): lo que la página intentó hacer al enfocar
    esperados: int = 0


def _a_parada(info, n):
    return Parada(n=n, sel=info["sel"], tag=info["tag"], rol=info["rol"], tabindex=info["tabindex"], attr_tab=info["attrTab"],
                  rect=info["rect"], visible=info["visible"], antes=info["antes"], despues=info["despues"],
                  fondo=info["fondo"], fondo_padre=info["fondoPadre"], html=info["html"], estable=info.get("estable", True))


def _puede_salir(page, sel):
    """El foco sigue en `sel`: prueba Shift+Tab y Escape. True si alguna tecla lo mueve a otro elemento."""
    for tecla in ("Shift+Tab", "Escape"):
        page.keyboard.press(tecla)
        info = page.evaluate(JS_PARADA)
        if info is None or info["sel"] != sel:
            return True
    return False


def recorrer(page, ctx):
    rec = Recorrido()
    if not ctx.interaccion:
        rec.terminado = "desactivado"
        return rec
    rec.esperados = page.evaluate(JS_PREPARAR)["esperados"]
    intervalo, primera, previa, repetidas, marco, sin_foco = 1.0 / config.TECLADO_PULSACIONES_POR_SEGUNDO, None, None, 0, 0, 0
    vistos = Counter()
    with Proteccion(page) as prot:
        for _ in range(config.TECLADO_MAX_SEGURIDAD):
            if ctx.debe_saltar():
                rec.terminado = "saltado"
                break
            t0, n_eventos = time.monotonic(), len(prot.eventos)
            page.keyboard.press("Tab")
            info = page.evaluate(JS_PARADA)
            prot.recoger()
            for tipo, detalle in prot.eventos[n_eventos:]:  # lo que la página intentó hacer al recibir el foco
                rec.cambios.append((info["sel"] if info else (previa or "página"), tipo, detalle))
            if info is None:  # el foco no está en ningún elemento: salió del contenido (o aún no entró)
                if rec.paradas:
                    rec.terminado = "salio"
                    break
                sin_foco += 1
                if sin_foco >= 2:
                    rec.terminado = "sin_enfocables"
                    break
                continue
            sel = info["sel"]
            if sel == previa:  # el foco no se movió con Tab
                if info["tag"] == "IFRAME":  # puede estar recorriendo el contenido del marco
                    marco += 1
                    if marco > config.TECLADO_MAX_PULSACIONES_MARCO:
                        rec.terminado, rec.atrapado = "atrapado_marco", rec.paradas[-1]
                        break
                else:
                    repetidas += 1
                    if repetidas >= 2:
                        if _puede_salir(page, sel):
                            rec.terminado, rec.atrapado = "tab_bloqueado", rec.paradas[-1]  # Tab no avanza pero otra tecla sí sale
                        else:
                            rec.terminado, rec.atrapado = "atrapado", rec.paradas[-1]
                        break
            else:
                repetidas = marco = 0
                if sel == primera and rec.paradas:
                    rec.terminado = "ciclo"  # volvió al primer elemento: recorrido completo
                    break
                vistos[sel] += 1
                if vistos[sel] > 2:
                    rec.terminado = "ciclo_parcial"  # se repite un tramo sin avanzar
                    break
                rec.paradas.append(_a_parada(info, len(rec.paradas) + 1))
                primera = primera or sel
                previa = sel
            elapsed = time.monotonic() - t0
            if elapsed > 0.3:  # la página responde lento: se espacian más las pulsaciones
                intervalo = min(1.0, intervalo * 1.5)
            page.wait_for_timeout(max(0.0, intervalo - elapsed) * 1000)
        else:
            rec.terminado = "ciclo_parcial"  # tope de seguridad
    try:
        page.evaluate("() => { if (document.activeElement) document.activeElement.blur(); window.scrollTo(0, 0); }")
    except Exception:
        pass
    if rec.terminado == "pendiente":
        rec.terminado = "salio"
    log.info(f"  recorrido de teclado: {len(rec.paradas)} elementos ({rec.terminado})")
    return rec
