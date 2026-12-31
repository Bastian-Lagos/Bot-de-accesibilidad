"""Ejecución de axe-core en la página y conversión de sus resultados a criterios de la matriz."""
import logging
import re

from bot_accesibilidad import config
from bot_accesibilidad.analisis.privacidad import limpiar_html
from bot_accesibilidad.modelos import Hallazgo

log = logging.getLogger(__name__)

# "best-practice" se incluye para alcanzar reglas útiles que axe-core no etiqueta como WCAG (ver MAPEO_EXTRA)
AXE_TAGS = ["wcag2a", "wcag2aa", "wcag2aaa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]
# Reglas de axe-core sin etiqueta WCAG propia que se asocian a un criterio de la matriz
MAPEO_EXTRA = {"empty-heading": ["TR-29"]}
# axe-core no repite en la regla AAA lo que ya falla en la AA (lo da por «aprobado» para no duplicar el reporte). Pero un texto que no
# cumple AA tampoco cumple AAA, así que toda infracción de la regla de la izquierda también cuenta para el criterio de la derecha.
IMPLICA = {"color-contrast": ["TR-58"]}
VACIO = {"n": [], "p": [], "i": [], "v": []}
# Reglas cuyo resultado trae una medición útil para verificar a mano (razón de contraste, colores, tamaños)
REGLAS_CON_DETALLE = {"color-contrast", "color-contrast-enhanced", "target-size"}
# Espera a que terminen las animaciones y transiciones finitas, para no medir colores a mitad de un efecto de aparición
JS_ANIMACIONES = """async () => {
  const fin = document.getAnimations().filter(a => { const t = a.effect && a.effect.getComputedTiming ? a.effect.getComputedTiming() : null;
    return t && isFinite(t.endTime) && a.playState === 'running'; }).map(a => a.finished.catch(() => {}));
  await Promise.race([Promise.all(fin), new Promise(r => setTimeout(r, 3000))]);
}"""

JS_AXE = """async ([tags, PRECARGA_MS]) => {
  // preload.timeout: axe espera los metadatos de cada <audio>/<video> (hasta 10 s si el archivo no carga); se acota para no frenar la página
  const r = await axe.run(document, {runOnly: {type: 'tag', values: tags}, preload: {assets: ['cssom', 'media'], timeout: PRECARGA_MS},
    resultTypes: ['violations', 'incomplete', 'passes', 'inapplicable']});
  // Reglas obsoletas (duplicate-id, para el criterio 4.1.1): solo corren si se piden por nombre
  const o = await axe.run(document, {runOnly: {type: 'rule', values: ['duplicate-id', 'duplicate-id-active']}, preload: false,
    resultTypes: ['violations', 'passes', 'inapplicable']});
  const f = (a, n) => a.map(x => ({id: x.id, tags: x.tags, help: x.help, url: x.helpUrl, impact: x.impact,
    nodes: x.nodes.slice(0, n).map(k => ({sel: k.target.join(' '), html: k.html, fix: k.failureSummary}))}));
  return {v: f(r.violations.concat(o.violations), 100), i: f(r.incomplete, 20),
    p: f(r.passes.concat(o.passes), 0), n: f(r.inapplicable.concat(o.inapplicable), 0)};
}"""


def wcag_de_tags(tags):
    return [".".join(m.groups()) for t in tags if (m := re.fullmatch(r"wcag(\d)(\d)(\d+)", t))]


def _detalle(regla_id, fix):
    """Texto de la medición de axe-core (sin la frase introductoria) para las reglas que la traen."""
    if regla_id not in REGLAS_CON_DETALLE or not fix:
        return None
    texto = re.sub(r"^(Fix|Corre[gj]|Arregl)[^:]*:\s*", "", " ".join(fix.split()))
    return texto[:300] or None


def ejecutar_axe(page, axe_js, axe_es=None):
    """Devuelve (resultados | None, errores). Reintenta una vez si la página navegó durante la evaluación."""
    errores = []
    for intento in (1, 2):
        try:
            page.evaluate(JS_ANIMACIONES)
            page.evaluate(axe_js)  # evaluate no está sujeto a la CSP de la página (add_script_tag sí lo está)
            if axe_es:
                page.evaluate("(l) => axe.configure({locale: l})", axe_es)  # descripciones en español
            for marco in page.frames[1:]:  # axe-core solo analiza los marcos (iframe) donde también está cargado
                try:
                    # Un marco bloqueado o con error (file://, chrome-error://) no tiene contexto de ejecución y evaluate() esperaría para siempre
                    if marco.is_detached() or not marco.url.startswith(("http://", "https://", "about:srcdoc")):
                        continue
                    marco.wait_for_load_state("domcontentloaded", timeout=3000)
                    marco.evaluate(axe_js)
                    if axe_es:
                        marco.evaluate("(l) => axe.configure({locale: l})", axe_es)
                except Exception as e:  # un marco que no responde no impide analizar el resto
                    log.debug(f"  axe-core no se pudo cargar en un marco de {page.url}: {e}")
            return page.evaluate(JS_AXE, [AXE_TAGS, config.AXE_PRECARGA_MS]), errores
        except Exception as e:
            msg = f"axe-core falló en {page.url} (intento {intento}): {str(e).splitlines()[0][:200]}"
            log.warning("  " + msg)
            errores.append(msg)
            if intento == 1:
                try:
                    page.wait_for_load_state("load", timeout=10_000)
                    page.wait_for_timeout(1000)
                except Exception:
                    pass
    return None, errores


def aplicar_resultados(axe, matriz, res):
    """Vuelca los resultados de axe-core en res ({tr_id: ResultadoCriterio})."""
    por_wcag = {}
    for m in matriz:
        por_wcag.setdefault(m["wcag"], []).append(m["id"])
    for clave, resultado in (("n", "no_aplicable"), ("p", "sin_infraccion"), ("i", "sin_infraccion"), ("v", "infraccion")):
        for regla in axe[clave]:
            destinos = {tr for w in wcag_de_tags(regla["tags"]) for tr in por_wcag.get(w, [])}
            destinos |= set(MAPEO_EXTRA.get(regla["id"], []))
            for tr in sorted(destinos):
                x = res[tr]
                x.poner(resultado, "axe_core")
                if clave in ("i", "v"):
                    if clave == "i":
                        x.sujeto = True
                    for n in regla["nodes"]:
                        if len(x.hallazgos) < config.MAX_HALLAZGOS:
                            x.hallazgos.append(Hallazgo(
                                tipo="violacion" if clave == "v" else "incompleto", regla=regla["id"], descripcion=regla["help"],
                                impacto=regla["impact"], selector=n["sel"] or "no disponible", fragmento=limpiar_html(n["html"]),
                                ayuda_url=regla["url"], como_corregir=" ".join((n["fix"] or "").split()) or None,
                                detalle=_detalle(regla["id"], n["fix"])))
    for regla in axe["v"]:  # una infracción de nivel AA que implica también una de nivel AAA
        for tr in IMPLICA.get(regla["id"], []):
            x = res[tr]
            x.poner("infraccion", "axe_core")
            for n in regla["nodes"]:
                if len(x.hallazgos) < config.MAX_HALLAZGOS:
                    x.hallazgos.append(Hallazgo(
                        tipo="violacion", regla=regla["id"], descripcion=regla["help"], impacto=regla["impact"],
                        selector=n["sel"] or "no disponible", fragmento=limpiar_html(n["html"]), ayuda_url=regla["url"],
                        como_corregir=" ".join((n["fix"] or "").split()) or None,
                        detalle="También incumple el nivel AAA (7:1 para texto normal). " + (_detalle(regla["id"], n["fix"]) or "")))
