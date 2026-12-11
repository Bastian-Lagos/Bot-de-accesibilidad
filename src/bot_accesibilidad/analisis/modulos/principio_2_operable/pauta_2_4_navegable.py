"""Pauta 2.4 (Navegable): TR-27 (orden del foco), TR-30 (foco visible) y TR-31 (apariencia mínima del foco).

TR-31 sigue la redacción de la guía SENADIS («apariencia de enfoque»: tamaño y contraste del indicador), que corresponde en WCAG 2.2
final al criterio 2.4.13. El «foco no oscurecido» (2.4.11 final) no se evalúa aquí.
"""
import re

from bot_accesibilidad import config
from bot_accesibilidad.analisis import color
from bot_accesibilidad.analisis.contexto import Contexto
from bot_accesibilidad.analisis.modulos import criterio
from bot_accesibilidad.analisis.modulos.utilidades import nuevo_hallazgo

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
        hs.append(nuevo_hallazgo(
            "TR-30", "violacion", "El elemento no muestra ningún indicador visible al recibir el foco", p.sel, p.html,
            detalle="Al enfocarlo no cambia el contorno, la sombra, el borde, el fondo, el color ni el subrayado (del elemento, su contenedor "
                    "ni sus pseudoelementos).", como_corregir="Defina un estilo :focus-visible con un contorno visible (outline) y no use outline: none."))
    return ("infraccion" if any(h.tipo == "violacion" for h in hs) else "sin_infraccion"), hs


# ------------------------------------------------------------------ TR-31
_SOMBRA = re.compile(r"(rgba?\([^)]*\))\s+(-?[\d.]+)px\s+(-?[\d.]+)px(?:\s+(-?[\d.]+)px)?(?:\s+(-?[\d.]+)px)?(\s+inset)?")


def _sombras(texto):
    """[(color, grosor)] de las sombras exteriores: el grosor es el radio de extensión, o la mitad del desenfoque si no hay."""
    out = []
    for m in _SOMBRA.finditer(texto or ""):
        if m.group(6):
            continue
        desenfoque, extension = float(m.group(4) or 0), float(m.group(5) or 0)
        out.append((m.group(1), extension if extension else desenfoque / 2))
    return out


def _razon(texto_color, fondo):
    c = color.parse(texto_color)
    if not c or not fondo:
        return None
    return color.contraste(color.mezclar(c, fondo), fondo)


def evaluar_indicador(p):
    """Clasifica el indicador de foco: ua (el del navegador), ok, falla, revisar o ninguno. Devuelve (estado, detalle)."""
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
    return ("infraccion" if any(h.tipo == "violacion" for h in hs) else "sin_infraccion"), hs, any(h.tipo == "incompleto" for h in hs)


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
