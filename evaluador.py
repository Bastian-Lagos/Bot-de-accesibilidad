"""Carga de la matriz, evaluación de criterios (axe-core y módulos propios), consolidación y puntuación."""
import csv
import hashlib
import math
import re
from pathlib import Path

AXE_SHA256 = "b511cd9dec01c76f4b2ad1723b66b6db37d4c2eb4ed199076e1829d9ee7b75e3"  # axe-core 4.10.2
# "best-practice" se incluye para alcanzar reglas útiles que axe-core no etiqueta como WCAG (ver MAPEO_EXTRA)
AXE_ES_SHA256 = "c25e489d1883af7c83df95a0acebd599c3b841e36eb0224c61bebc6635f11e2b"  # locales/es.json de axe-core 4.10.2
AXE_TAGS = ["wcag2a", "wcag2aa", "wcag2aaa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]
# Reglas de axe-core sin etiqueta WCAG propia que se asocian a un criterio de la matriz
MAPEO_EXTRA = {"empty-heading": ["TR-29"]}
RANGO = {"no_evaluable": 0, "no_aplicable": 1, "sin_infraccion": 2, "infraccion": 3}
MAX_FRAGMENTO, MAX_HALLAZGOS = 500, 100


# --------------------------------------------------------------- matriz
def cargar_matriz(ruta):
    """Devuelve (criterios, sha256). Rechaza matrices incompletas o cuyos puntajes no sumen 100."""
    ruta = Path(ruta)
    if not ruta.exists():
        raise ValueError(f"No existe la matriz de trazabilidad: {ruta}")
    filas = list(csv.DictReader(open(ruta, encoding="utf-8")))
    if len(filas) != 60:
        raise ValueError(f"La matriz debe tener 60 criterios (tiene {len(filas)})")
    for f in filas:
        if not all(f.get(k) for k in ("id", "fuente", "exigencia", "referencia_wcag", "nivel", "via_verificacion")):
            raise ValueError(f"Campos incompletos en {f.get('id')}")
        f["puntaje"], f["esfuerzo"] = float(f["puntaje"]), float(f["esfuerzo"])
        f["wcag"] = f["referencia_wcag"].split()[0]  # "1.4.3 Contraste" -> "1.4.3"
    for campo in ("puntaje", "esfuerzo"):
        if abs(sum(f[campo] for f in filas) - 100) > 0.05:
            raise ValueError(f"Los valores de '{campo}' no suman 100")
    return filas, hashlib.sha256(ruta.read_bytes()).hexdigest()


def verificar_axe(ruta):
    if hashlib.sha256(Path(ruta).read_bytes()).hexdigest() != AXE_SHA256:
        raise ValueError("La copia local de axe-core no coincide con el resumen esperado")


def verificar_axe_es(ruta):
    if hashlib.sha256(Path(ruta).read_bytes()).hexdigest() != AXE_ES_SHA256:
        raise ValueError("El archivo de idioma de axe-core (axe_es.json) no coincide con el resumen esperado")


def tiene_manual(via):
    v = via.lower()
    return "manual" in v or "verificacion" in v or "verificación" in v


# ------------------------------------------------------------------- axe-core
JS_AXE = """async (tags) => {
  const r = await axe.run(document, {runOnly: {type: 'tag', values: tags},
    resultTypes: ['violations', 'incomplete', 'passes', 'inapplicable']});
  // Reglas obsoletas (duplicate-id, para el criterio 4.1.1): solo corren si se piden por nombre
  const o = await axe.run(document, {runOnly: {type: 'rule', values: ['duplicate-id', 'duplicate-id-active']},
    resultTypes: ['violations', 'passes', 'inapplicable']});
  const f = (a, n) => a.map(x => ({id: x.id, tags: x.tags, help: x.help, url: x.helpUrl, impact: x.impact,
    nodes: x.nodes.slice(0, n).map(k => ({sel: k.target.join(' '), html: k.html, fix: k.failureSummary}))}));
  return {v: f(r.violations.concat(o.violations), 100), i: f(r.incomplete, 20),
    p: f(r.passes.concat(o.passes), 0), n: f(r.inapplicable.concat(o.inapplicable), 0)};
}"""


def limpiar_html(h):
    """Nunca persistir valores de campos de formulario."""
    h = re.sub(r'(\svalue\s*=\s*)("[^"]*"|\'[^\']*\')', r'\1"[valor omitido]"', h or "")
    return h[:MAX_FRAGMENTO]


def wcag_de_tags(tags):
    return [".".join(m.groups()) for t in tags if (m := re.fullmatch(r"wcag(\d)(\d)(\d+)", t))]


# ------------------------------------------------- módulos propios (demo: 3 criterios)
JS_OBJETIVOS = """(min) => {
  const sel = 'a[href],button,input:not([type=hidden]),select,textarea,[role=button],[role=link]';
  const ruta = e => { const p = []; while (e && e.nodeType === 1 && e !== document.documentElement) {
      let s = e.tagName.toLowerCase();
      if (e.id) { p.unshift(s + '#' + CSS.escape(e.id)); break; }
      const hs = e.parentElement ? [...e.parentElement.children].filter(x => x.tagName === e.tagName) : [];
      if (hs.length > 1) s += ':nth-of-type(' + (hs.indexOf(e) + 1) + ')';
      p.unshift(s); e = e.parentElement; }
    return p.join(' > '); };
  let n = 0; const out = [];
  for (const e of document.querySelectorAll(sel)) {
    const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
    if (!r.width || !r.height || cs.visibility === 'hidden' || cs.display === 'none') continue;
    if (e.tagName === 'A' && cs.display === 'inline') continue;  // excepción: enlaces en línea
    n++;
    if (r.width < min || r.height < min) out.push({sel: ruta(e), html: e.outerHTML});
  }
  return {n, out: out.slice(0, 100)};
}"""
JS_REFLUJO = "() => ({w: document.documentElement.scrollWidth, c: document.documentElement.clientWidth})"


def _hallazgo(tr, desc, sel, html, fix=None):
    return {"tipo": "violacion", "regla": f"modulo_{tr}", "descripcion": desc, "impacto": None,
            "selector": sel or "no disponible", "fragmento": limpiar_html(html), "ayuda_url": None,
            "como_corregir": fix, "captura": None}


def modulos_escritorio(page):
    """TR-37 (24 px) y TR-60 (44 px). Heurísticas: requieren revisión."""
    res = {}
    for tr, minimo in (("TR-37", 24), ("TR-60", 44)):
        d = page.evaluate(JS_OBJETIVOS, minimo)
        if d["n"] == 0:
            res[tr] = ("no_aplicable", [])
        else:
            hs = [_hallazgo(tr, f"Objetivo de puntero menor a {minimo}x{minimo} px", o["sel"], o["html"],
                         f"Aumente el área interactiva a al menos {minimo}x{minimo} px (alto y ancho) o deje espacio suficiente alrededor.") for o in d["out"]]
            res[tr] = ("infraccion" if hs else "sin_infraccion", hs)
    return res


def modulo_reflujo(page):
    """TR-15: el contenido debe adaptarse a 320 px de ancho sin desplazamiento horizontal."""
    res = {}
    page.set_viewport_size({"width": 320, "height": 640})  # se evalúa al final y el contexto se cierra
    page.wait_for_timeout(500)
    d = page.evaluate(JS_REFLUJO)
    if d["w"] > d["c"] + 1:
        res["TR-15"] = ("infraccion", [_hallazgo("TR-15", f"Desplazamiento horizontal a 320 px ({d['w']} > {d['c']})", "html", "",
                                          "Use anchos relativos y permita que el contenido se reorganice en pantallas estrechas.")])
    else:
        res["TR-15"] = ("sin_infraccion", [])
    return res


# ------------------------------------------------------------- capturas de pantalla
JS_RESALTAR = """(sel) => {
  let e; try { e = document.querySelector(sel); } catch (x) { return null; }
  if (!e || /^(INPUT|TEXTAREA|SELECT)$/.test(e.tagName) || e.isContentEditable) return null;  // sin campos de formulario
  let n = 0;  // elemento sin tamaño (p. ej. un encabezado vacío): se muestra su contenedor
  while ((!e.getBoundingClientRect().width || !e.getBoundingClientRect().height) && e.parentElement && n++ < 3) e = e.parentElement;
  if (/^(HTML|BODY)$/.test(e.tagName)) return null;
  e.scrollIntoView({block: 'center', inline: 'center'});
  const r = e.getBoundingClientRect();
  if (!r.width || !r.height) return null;
  const st = document.createElement('style'); st.id = 'bot-mascara';  // oculta valores de campos cercanos
  st.textContent = 'input,textarea,select{color:transparent!important;text-shadow:none!important}';
  document.head.appendChild(st);
  window.__botPrev = [e, e.style.outline, e.style.outlineOffset];
  e.style.outline = '3px solid #d00'; e.style.outlineOffset = '2px';
  return {x: r.x, y: r.y, w: r.width, h: r.height};
}"""
JS_RESTAURAR = """() => { const s = document.getElementById('bot-mascara'); if (s) s.remove();
  if (window.__botPrev) { const [e, o, f] = window.__botPrev; e.style.outline = o; e.style.outlineOffset = f; window.__botPrev = null; } }"""


class Capturador:
    """Una captura por criterio y sitio: el primer elemento con infracción, resaltado en rojo y con margen de contexto."""

    def __init__(self, carpeta, prefijo):
        self.carpeta, self.prefijo, self.hechos = Path(carpeta), prefijo, set()

    def capturar(self, page, res):
        for tr, x in res.items():
            if tr in self.hechos:
                continue
            for h in [h for h in x["hallazgos"] if h["tipo"] == "violacion"][:3]:
                ruta = self._tomar(page, h["selector"], tr)
                if ruta:
                    h["captura"] = ruta
                    self.hechos.add(tr)
                    break

    def _tomar(self, page, selector, tr):
        if selector in ("", "html", "no disponible"):
            return None
        try:
            caja = page.evaluate(JS_RESALTAR, selector)
            if not caja:
                return None
            vp, m = page.viewport_size, 60
            x0, y0 = max(0, caja["x"] - m), max(0, caja["y"] - m)
            clip = {"x": x0, "y": y0, "width": min(caja["w"] + 2 * m, 700, vp["width"] - x0),
                    "height": min(caja["h"] + 2 * m, 400, vp["height"] - y0)}
            self.carpeta.mkdir(parents=True, exist_ok=True)
            nombre = f"{self.prefijo}_{tr}.png"
            page.screenshot(path=str(self.carpeta / nombre), clip=clip)
            return f"capturas/{nombre}"
        except Exception:
            return None
        finally:
            try:
                page.evaluate(JS_RESTAURAR)
            except Exception:
                pass


# ------------------------------------------------------------- consolidación
def analizar_pagina(page, matriz, axe_js, axe_es=None, capturador=None):
    """Devuelve {tr_id: {resultado, sujeto, fuente, hallazgos}} para los 60 criterios."""
    por_wcag = {}
    for m in matriz:
        por_wcag.setdefault(m["wcag"], []).append(m["id"])
    res = {m["id"]: {"resultado": "no_evaluable", "sujeto": False, "fuente": None, "hallazgos": []} for m in matriz}

    def poner(tr, r, fuente):
        x = res[tr]
        if RANGO[r] > RANGO[x["resultado"]]:
            x["resultado"] = r  # infracción tiene precedencia
        x["fuente"] = fuente if x["fuente"] in (None, fuente) else "ambas"

    try:
        page.add_script_tag(content=axe_js)
        if axe_es:
            page.evaluate("(l) => axe.configure({locale: l})", axe_es)  # descripciones en español
        axe = page.evaluate(JS_AXE, AXE_TAGS)
        for clave, resultado in (("n", "no_aplicable"), ("p", "sin_infraccion"), ("i", "sin_infraccion"), ("v", "infraccion")):
            for regla in axe[clave]:
                destinos = {tr for w in wcag_de_tags(regla["tags"]) for tr in por_wcag.get(w, [])}
                destinos |= set(MAPEO_EXTRA.get(regla["id"], []))
                for tr in sorted(destinos):
                    poner(tr, resultado, "axe_core")
                    if clave in ("i", "v"):
                        if clave == "i":
                            res[tr]["sujeto"] = True
                        for n in regla["nodes"]:
                            if len(res[tr]["hallazgos"]) < MAX_HALLAZGOS:
                                res[tr]["hallazgos"].append({
                                    "tipo": "violacion" if clave == "v" else "incompleto", "regla": regla["id"],
                                    "descripcion": regla["help"], "impacto": regla["impact"],
                                    "selector": n["sel"] or "no disponible", "fragmento": limpiar_html(n["html"]),
                                        "ayuda_url": regla["url"], "captura": None,
                                        "como_corregir": " ".join((n["fix"] or "").split()) or None})
    except Exception as e:  # los criterios de axe quedan no evaluables
        print(f"  ! axe-core falló: {e}")
    for paso in ("escritorio", "capturas", "reflujo"):  # el reflujo cambia el tamaño de la ventana: va al final
        try:
            if paso == "capturas":
                if capturador:
                    capturador.capturar(page, res)
                continue
            for tr, (r, hs) in (modulos_escritorio if paso == "escritorio" else modulo_reflujo)(page).items():
                poner(tr, r, "modulo_propio")
                res[tr]["hallazgos"].extend(hs)
        except Exception as e:
            print(f"  ! paso '{paso}' falló: {e}")
    for m in matriz:  # componente manual => sujeto a revisión
        x = res[m["id"]]
        if tiene_manual(m["via_verificacion"]) and x["resultado"] in ("infraccion", "sin_infraccion"):
            x["sujeto"] = True
    return res


# --------------------------------------------------------------- puntuación
def agregar_sitio(paginas, matriz):
    """paginas: lista de {url, res}. Devuelve (info por criterio, puntaje, esfuerzo, excluidos)."""
    info, num_p, den_p, num_e, den_e, excl = {}, 0.0, 0.0, 0.0, 0.0, []
    for m in matriz:
        rs = [(p["url"], p["res"][m["id"]]) for p in paginas]
        N = sum(r["resultado"] in ("infraccion", "sin_infraccion") for _, r in rs)
        A = sum(r["resultado"] == "sin_infraccion" for _, r in rs)
        hall = [dict(h, url=u) for u, r in rs for h in r["hallazgos"] if h["tipo"] == "violacion"]
        info[m["id"]] = {"N": N, "A": A, "fallos": len(hall), "hallazgos": hall,
                         "sujeto": any(r["sujeto"] for _, r in rs),
                         "paginas_infr": sum(r["resultado"] == "infraccion" for _, r in rs)}
        if N == 0:
            motivo = "no aplicable" if any(r["resultado"] == "no_aplicable" for _, r in rs) else "no evaluable"
            excl.append((m["id"], motivo))
            continue
        f = A / N
        num_p += m["puntaje"] * f; den_p += m["puntaje"]
        num_e += m["esfuerzo"] * (1 - f); den_e += m["esfuerzo"]
        info[m["id"]]["f"] = f
    if not den_p:
        return info, None, None, excl
    return info, 100 * num_p / den_p, 100 * num_e / den_e, excl


def estrellas(puntaje):
    return None if puntaje is None else max(1, min(5, math.ceil(puntaje / 20)))
