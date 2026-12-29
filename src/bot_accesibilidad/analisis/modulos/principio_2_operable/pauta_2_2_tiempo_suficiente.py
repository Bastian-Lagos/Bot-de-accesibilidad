"""Pauta 2.2 (Tiempo suficiente): TR-22 (tiempo ajustable) y TR-23 (pausar, detener, ocultar).

Ambos son heurísticos: el bot no espera a que venza un temporizador ni interactúa con los controles. Detecta *señales* en el código y en la
página (temporizadores largos registrados al cargar, textos de «su sesión expirará», contadores regresivos, animaciones infinitas,
carruseles que cambian solos) y busca botones para extender, pausar o reanudar, en español y en inglés.
"""
import re

from bot_accesibilidad.analisis.listas import de as listas_de
from bot_accesibilidad import config
from bot_accesibilidad.analisis.modulos import criterio
from bot_accesibilidad.analisis.modulos.utilidades import JS_RUTA_UNICA, nuevo_hallazgo

MAX_ELEMENTOS = 20

# ------------------------------------------------------------------ TR-22
JS_TIEMPO = r"""() => {
""" + JS_RUTA_UNICA + r"""
  const vis = e => { const r = e.getBoundingClientRect(), cs = getComputedStyle(e); return r.width > 1 && r.height > 1 && cs.visibility !== 'hidden' && cs.display !== 'none'; };
  const nom = x => ((x.getAttribute('aria-label') || '') + ' ' + (x.title || '') + ' ' + (x.value || '') + ' ' + (x.textContent || '')).trim();
  const EXT = {{lista:extender_tiempo}};
  const botones = [...document.querySelectorAll('button,[role=button],a,input[type=button],input[type=submit]')].filter(vis).filter(x => EXT.test(nom(x)));
  const TEXTO = {{lista:texto_limite_tiempo}};
  const textos = [];
  for (const e of document.querySelectorAll('body *')) {
    if (e.children.length > 3 || !vis(e) || ['SCRIPT', 'STYLE', 'NOSCRIPT'].includes(e.tagName)) continue;
    const t = (e.innerText || '').trim(); if (t.length < 8 || t.length > 200) continue;
    if (TEXTO.test(t)) textos.push({sel: ruta(e), html: e.outerHTML.slice(0, 300), texto: t.slice(0, 120)});
    if (textos.length >= 10) break;
  }
  const contadores = [...document.querySelectorAll('[role=timer],[class*=countdown i],[id*=countdown i],[class*=temporizador i],[id*=temporizador i]')].filter(vis)
    .slice(0, 5).map(e => ({sel: ruta(e), html: e.outerHTML.slice(0, 300)}));
  const meta = [...document.querySelectorAll('meta[http-equiv=refresh i]')].map(m => m.getAttribute('content') || '').filter(c => parseInt(c) > 0);
  return {temporizadores: window.__botTemporizadores || [], cortos: window.__botTemporizadoresCortos || [], extension: botones.length, textos, contadores, meta};
}"""


@criterio("TR-22")
def tiempo_ajustable(page, ctx=None):
    """Señales de un límite de tiempo: (1) temporizadores de 20 s o más cuyo código recarga, redirige o cierra la sesión; (2) textos de
    «su sesión expirará» o «tiempo restante»; (3) contadores regresivos. Si hay señales sin ningún botón visible para extender el tiempo,
    el temporizador de código es infracción; las demás señales quedan como candidatas. Sin señales, el criterio se da por no aplicable
    (no se puede asegurar que no exista un límite, solo que no se detectó). La recarga por <meta refresh> la evalúa axe-core."""
    L = listas_de(page, ctx)
    codigo_sesion = L.regex("codigo_sesion")
    d = page.evaluate(L.aplicar(JS_TIEMPO))
    hs, hay_codigo = [], False
    sin_ext = d["extension"] == 0
    for fn, ms, codigo in d["temporizadores"]:
        if not codigo_sesion.search(codigo):
            continue
        hay_codigo = True
        if len(hs) < MAX_ELEMENTOS:
            hs.append(nuevo_hallazgo(
                "TR-22", "violacion" if sin_ext else "incompleto", "La página programa una acción (recarga, redirección o cierre de sesión) tras un tiempo",
                "script", codigo, detalle=f"{fn}(…, {ms / 1000:g} s). " + ("No hay un botón visible para extender el tiempo." if sin_ext else
                                                                          "Hay un botón para extender el tiempo; verifique que funcione."),
                como_corregir="Avise antes de que venza el tiempo y permita extenderlo (al menos 10 veces), o desactivar el límite."))
    for fn, ms, codigo in d.get("cortos", []):  # menos de 20 s: no se exige aviso, pero la acción es drástica y se deja a revisión
        if codigo_sesion.search(codigo) and len(hs) < MAX_ELEMENTOS:
            hs.append(nuevo_hallazgo(
                "TR-22", "incompleto", "La página programa una acción (recarga, redirección o cierre de sesión) en menos de 20 segundos", "script", codigo,
                detalle=f"{fn}(…, {ms / 1000:g} s). Es un plazo muy corto: verifique si el usuario alcanza a leer o actuar y si puede ajustarlo.",
                como_corregir="Evite recargar, redirigir o cerrar la sesión en plazos tan cortos, o permita ajustarlos."))
    for t in d["textos"]:
        if len(hs) < MAX_ELEMENTOS:
            hs.append(nuevo_hallazgo("TR-22", "incompleto", "Texto que anuncia un límite de tiempo", t["sel"], t["html"],
                                     detalle=f"Dice: «{t['texto']}».", como_corregir="Verifique que el usuario pueda extender, ajustar o desactivar ese límite."))
    for c in d["contadores"]:
        if len(hs) < MAX_ELEMENTOS:
            hs.append(nuevo_hallazgo("TR-22", "incompleto", "Contador regresivo o temporizador visible", c["sel"], c["html"],
                                     como_corregir="Verifique que el usuario pueda extender, ajustar o desactivar el tiempo."))
    if not hs:
        return "no_aplicable", []
    return ("infraccion" if any(h.tipo == "violacion" for h in hs) else "sin_infraccion"), hs


# ------------------------------------------------------------------ TR-23
JS_MOVIMIENTO = r"""(opc) => {
""" + JS_RUTA_UNICA + r"""
  const vis = e => { const r = e.getBoundingClientRect(), cs = getComputedStyle(e); return r.width > 1 && r.height > 1 && cs.visibility !== 'hidden' && cs.display !== 'none' && cs.opacity !== '0'; };
  const nom = x => ((x.getAttribute('aria-label') || '') + ' ' + (x.title || '') + ' ' + (x.value || '') + ' ' + (x.textContent || '')).trim();
  const PAUSA = {{lista:pausar_animacion}};
  const controles = [...document.querySelectorAll('button,[role=button],a,input[type=button],input[type=checkbox],[role=switch]')].filter(vis).filter(x => PAUSA.test(nom(x)))
    .map(x => ({sel: ruta(x), txt: nom(x).slice(0, 40)}));
  const CARGA = {{lista:indicador_carga}};
  const info = {controles, animaciones: [], carruseles: [], videos: [], gifs: [], smil: 0};
  const visto = new Set();
  for (const a of document.getAnimations()) {
    const e = a.effect && a.effect.target; if (!e || visto.has(e) || !vis(e) || a.playState !== 'running') continue;
    const t = a.effect.getComputedTiming(); if (a.transitionProperty) continue;  // transiciones: no son movimiento continuo
    if (!(t.iterations === Infinity || (isFinite(t.endTime) && t.endTime > 5000))) continue;
    const marca = (e.className && e.className.baseVal !== undefined ? e.className.baseVal : e.className) + ' ' + e.id + ' ' + (e.parentElement ? e.parentElement.className : '');
    if (CARGA.test(marca) || e.closest('[role=progressbar],[role=status],[aria-busy=true]')) continue;
    const r = e.getBoundingClientRect(); if (r.width * r.height < 100) continue;  // iconos diminutos
    visto.add(e);
    info.animaciones.push({sel: ruta(e), html: e.outerHTML.slice(0, 300), w: Math.round(r.width), h: Math.round(r.height),
      nombre: a.animationName || 'animación web', dur: Math.round(t.duration)});
  }
  const SELC = '[class*=carousel i],[class*=slider i],[class*=swiper i],[class*=slick i],[class*=marquee i],[class*=ticker i],[data-ride=carousel],[data-bs-ride],[data-autoplay]';
  const sig = e => { const hijos = [...e.querySelectorAll('*')].slice(0, 200);
    return (e.innerText || '').slice(0, 400) + '#' + hijos.map(x => (x.className && x.className.baseVal !== undefined ? '' : x.className) + (x.getAttribute('aria-hidden') || '') + (x.getAttribute('style') || '')).join('|'); };
  window.__botSig = [];  // firmas del contenido de cada carrusel, para comparar tras esperar
  for (const e of document.querySelectorAll(SELC)) {
    if (!vis(e) || (e.parentElement && e.parentElement.closest(SELC))) continue;  // solo el carrusel exterior
    const r = e.getBoundingClientRect(); if (r.width * r.height < 4000) continue;
    const s = ruta(e);
    info.carruseles.push({sel: s, html: e.outerHTML.slice(0, 300), w: Math.round(r.width), h: Math.round(r.height)});
    window.__botSig.push([s, sig(e)]);
    if (info.carruseles.length >= 8) break;
  }
  for (const v of document.querySelectorAll('video')) {
    if (!vis(v) || !(v.autoplay || v.hasAttribute('autoplay')) ) continue;
    const r = v.getBoundingClientRect();
    info.videos.push({sel: ruta(v), html: v.outerHTML.slice(0, 300), controles: v.controls, mudo: v.muted || v.hasAttribute('muted'), bucle: v.loop, w: Math.round(r.width), h: Math.round(r.height)});
  }
  for (const i of document.querySelectorAll('img[src*=".gif" i]')) if (vis(i) && i.naturalWidth > 32) info.gifs.push({sel: ruta(i), html: i.outerHTML.slice(0, 300)});
  info.gifs = info.gifs.slice(0, 10);
  info.smil = document.querySelectorAll('svg animate,svg animateTransform,svg animateMotion').length;
  return info;
}"""
JS_CAMBIOS = r"""() => {
""" + JS_RUTA_UNICA + r"""
  const sig = e => { const hijos = [...e.querySelectorAll('*')].slice(0, 200);
    return (e.innerText || '').slice(0, 400) + '#' + hijos.map(x => (x.className && x.className.baseVal !== undefined ? '' : x.className) + (x.getAttribute('aria-hidden') || '') + (x.getAttribute('style') || '')).join('|'); };
  const antes = Object.fromEntries(window.__botSig || []);
  return Object.entries(antes).filter(([s, v]) => { const e = [...document.querySelectorAll('*')].find(x => ruta(x) === s); return e && sig(e) !== v; }).map(x => x[0]);
}"""


@criterio("TR-23")
def pausar_detener_ocultar(page, ctx=None):
    """Movimiento que dura más de 5 s: animaciones CSS infinitas, carruseles que cambian solos (se confirma esperando 5,5 s), videos con
    reproducción automática, GIF y animaciones SVG. Debe existir un botón visible para pausar, detener u ocultar (se busca en español e
    inglés: pausar, detener, reanudar, pause, stop...). Si no hay ninguno, es infracción; si lo hay, queda para comprobar que funciona y
    que, tras pausar, siga visible un control para reanudar. Se excluyen los indicadores de carga y los íconos diminutos."""
    info = page.evaluate(listas_de(page, ctx).aplicar(JS_MOVIMIENTO), {})
    hs = []
    carruseles_vivos = set()
    if info["carruseles"] and not (ctx is not None and ctx.debe_saltar()):
        page.wait_for_timeout(config.ESPERA_MOVIMIENTO_MS)  # los carruseles que no cambian solos no se pueden distinguir de otro modo
        carruseles_vivos = set(page.evaluate(JS_CAMBIOS))
    hay_control = bool(info["controles"])
    ctl = ", ".join(f"«{c['txt']}»" for c in info["controles"][:3])

    def hallazgo(tipo_def, desc, e, detalle):
        confirmado = tipo_def == "confirmado"
        tipo = "violacion" if confirmado and not hay_control else "incompleto"
        det = detalle + (" No se encontró ningún botón visible para pausar, detener u ocultarlo." if not hay_control
                         else f" La página tiene controles como {ctl}; compruebe que detienen este movimiento.")
        hs.append(nuevo_hallazgo("TR-23", tipo, desc, e["sel"], e["html"], detalle=det,
                                 como_corregir="Agregue un botón visible que pause, detenga u oculte el movimiento, y otro para reanudarlo. También puede respetar "
                                               "la preferencia del sistema «reducir movimiento» (prefers-reduced-motion)."))
    for a in info["animaciones"][:MAX_ELEMENTOS]:
        hallazgo("confirmado", "Animación que se repite sin fin", a, f"Animación «{a['nombre']}» de {a['dur']} ms por ciclo, sobre un elemento de {a['w']}×{a['h']} px.")
    for c in info["carruseles"]:
        if len(hs) >= MAX_ELEMENTOS:
            break
        vivo = c["sel"] in carruseles_vivos
        hallazgo("confirmado" if vivo else "candidato", "Carrusel o cinta que cambia sola" if vivo else "Posible carrusel o cinta con movimiento automático", c,
                 (f"Su contenido cambió solo en {config.ESPERA_MOVIMIENTO_MS / 1000:g} s. " if vivo else "No se detectó cambio en el tiempo observado. ") + f"Mide {c['w']}×{c['h']} px.")
    for v in info["videos"]:
        if len(hs) >= MAX_ELEMENTOS:
            break
        if v["controles"]:
            continue
        hallazgo("confirmado" if v["mudo"] and v["bucle"] else "candidato", "Video con reproducción automática y sin controles", v,
                 f"Video de {v['w']}×{v['h']} px con autoplay" + (", sin sonido y en bucle." if v["mudo"] and v["bucle"] else "."))
    for g in info["gifs"]:
        if len(hs) < MAX_ELEMENTOS:
            hallazgo("candidato", "Imagen GIF que podría estar animada", g, "El bot no puede saber si el GIF tiene animación.")
    if info["smil"] and len(hs) < MAX_ELEMENTOS:
        hs.append(nuevo_hallazgo("TR-23", "incompleto", "Animaciones SVG (SMIL) en la página", "svg", "", detalle=f"Hay {info['smil']} elementos de animación SVG.",
                                 como_corregir="Compruebe si el movimiento dura más de 5 s y ofrezca un control para detenerlo."))
    hay_movimiento = bool(info["animaciones"] or info["carruseles"] or info["videos"] or info["gifs"] or info["smil"])
    if not hay_movimiento:
        return "no_aplicable", []
    return ("infraccion" if any(h.tipo == "violacion" for h in hs) else "sin_infraccion"), hs
