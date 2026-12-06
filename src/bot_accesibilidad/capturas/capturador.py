"""Capturas de pantalla de los elementos con infracción: una por criterio y sitio, con el elemento resaltado.

Reglas de seguridad y calidad:
- el recorte nunca supera CAPTURA_MAX_ANCHO x CAPTURA_MAX_ALTO; un elemento demasiado grande no se captura;
- nunca se fotografía un campo de formulario y se ocultan los valores de los campos cercanos;
- el resaltado es una capa superpuesta (no depende del CSS del sitio ni se recorta por contenedores con overflow);
- cada captura se verifica: si no contiene el resaltado rojo, se descarta y se registra el motivo.
"""
import logging
from collections import Counter
from pathlib import Path

from bot_accesibilidad import config

log = logging.getLogger(__name__)

JS_MEDIR = r"""async (sel) => {
  let e; try { e = document.querySelector(sel); } catch (x) { return {error: 'selector inválido'}; }
  if (!e) return {error: 'elemento no encontrado (posible marco incrustado o shadow DOM)'};
  if (/^(INPUT|TEXTAREA|SELECT)$/.test(e.tagName) || e.isContentEditable) return {error: 'campo de formulario'};
  let n = 0;  // elemento sin tamaño (p. ej. un encabezado vacío): se usa su contenedor
  while ((!e.getBoundingClientRect().width || !e.getBoundingClientRect().height) && e.parentElement && n++ < 3) e = e.parentElement;
  if (/^(HTML|BODY)$/.test(e.tagName)) return {error: 'elemento sin tamaño visible'};
  window.__botObjetivo = e;
  e.scrollIntoView({block: 'center', inline: 'center', behavior: 'instant'});
  // esperar a que termine cualquier animación de desplazamiento o de aparición antes de medir
  await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 150))));
  const r = e.getBoundingClientRect();
  if (!r.width || !r.height) return {error: 'elemento sin tamaño visible'};
  return {x: r.x, y: r.y, w: r.width, h: r.height};
}"""

JS_RESALTAR = r"""(c) => {
  const e = window.__botObjetivo, mar = 3;
  const st = document.createElement('style'); st.id = 'bot-mascara';  // oculta valores de campos cercanos
  st.textContent = 'input,textarea,select{color:transparent!important;text-shadow:none!important}';
  document.head.appendChild(st);
  window.__botOcultos = [];  // cabeceras o barras fijas que taparían el elemento durante la captura
  for (const o of document.querySelectorAll('body *')) {
    if (o === e || o.contains(e) || e.contains(o)) continue;
    const pos = getComputedStyle(o).position;
    if (pos !== 'fixed' && pos !== 'sticky') continue;
    const r = o.getBoundingClientRect();
    if (r.right > c.x && r.left < c.x + c.width && r.bottom > c.y && r.top < c.y + c.height) {
      window.__botOcultos.push([o, o.style.visibility]); o.style.visibility = 'hidden';
    }
  }
  const r = e.getBoundingClientRect(), d = document.createElement('div'); d.id = 'bot-resaltado';
  d.style.cssText = 'position:fixed;box-sizing:border-box;border:3px solid #d00;pointer-events:none;z-index:2147483647;' +
    'left:' + (r.left - mar) + 'px;top:' + (r.top - mar) + 'px;width:' + (r.width + 2 * mar) + 'px;height:' + (r.height + 2 * mar) + 'px';
  document.documentElement.appendChild(d);
}"""

JS_RESTAURAR = r"""() => {
  for (const id of ['bot-mascara', 'bot-resaltado']) { const x = document.getElementById(id); if (x) x.remove(); }
  for (const [o, v] of (window.__botOcultos || [])) o.style.visibility = v;
  window.__botOcultos = []; window.__botObjetivo = null;
}"""


def plan_clip(caja, vp, max_w=config.CAPTURA_MAX_ANCHO, max_h=config.CAPTURA_MAX_ALTO,
              margen=config.CAPTURA_MARGEN, margen_min=config.CAPTURA_MARGEN_MIN):
    """Calcula el recorte (con margen de contexto) o indica por qué no se puede capturar. Devuelve (clip, error)."""
    w, h = caja["w"], caja["h"]
    m = min(margen, (max_w - w) // 2, (max_h - h) // 2)  # el margen se reduce si el elemento es grande
    if m < margen_min:
        return None, "elemento demasiado grande"
    if caja["x"] < 0 or caja["y"] < 0 or caja["x"] + w > vp["width"] or caja["y"] + h > vp["height"]:
        return None, "elemento fuera del área visible"
    ancho, alto = w + 2 * m, h + 2 * m
    # si el elemento está cerca del borde de la ventana (p. ej. en el pie de página), se desplaza el recorte
    x0 = max(0, min(caja["x"] - m, vp["width"] - ancho))
    y0 = max(0, min(caja["y"] - m, vp["height"] - alto))
    return {"x": x0, "y": y0, "width": ancho, "height": alto}, None


def tiene_resaltado(ruta, minimo=30):
    """True si la imagen contiene píxeles del rojo del resaltado."""
    from PIL import Image
    with Image.open(ruta) as im:
        d = im.convert("RGB").tobytes()  # R,G,B,R,G,B...
    return sum(1 for i in range(0, len(d), 3) if d[i] > 180 and d[i + 1] < 70 and d[i + 2] < 70) >= minimo


class Capturador:
    def __init__(self, base, subcarpeta, prefijo):
        """base: carpeta de salida; subcarpeta: ruta relativa (p. ej. Reporte_27_11_2026/capturas)."""
        self.base, self.sub, self.prefijo = Path(base), subcarpeta, prefijo
        self.hechos, self.intentos, self.exitos, self.motivos = set(), 0, 0, Counter()

    def capturar(self, page, res):
        """Una captura por criterio (res: {tr_id: ResultadoCriterio}); prueba hasta N hallazgos hasta lograrla."""
        for tr, x in res.items():
            if tr in self.hechos:
                continue
            candidatos = [h for h in x.hallazgos if h.tipo == "violacion"][:config.CAPTURA_INTENTOS_POR_CRITERIO]
            for h in candidatos:
                self.intentos += 1
                ruta, motivo = self._tomar(page, h.selector, tr)
                if ruta:
                    h.captura = ruta
                    self.hechos.add(tr)
                    self.exitos += 1
                    break
                self.motivos[motivo] += 1
                log.info(f"  captura omitida ({tr}): {motivo}")

    def _tomar(self, page, selector, tr):
        """Devuelve (ruta relativa, None) o (None, motivo)."""
        if selector in ("", "html", "no disponible"):
            return None, "sin selector utilizable"
        archivo = None
        try:
            caja = page.evaluate(JS_MEDIR, selector)
            if caja.get("error"):
                return None, caja["error"]
            clip, error = plan_clip(caja, page.viewport_size)
            if error:
                return None, error
            page.evaluate(JS_RESALTAR, clip)
            (self.base / self.sub).mkdir(parents=True, exist_ok=True)
            nombre = f"{self.prefijo}_{tr}.png"
            archivo = self.base / self.sub / nombre
            page.screenshot(path=str(archivo), clip=clip)
            if not tiene_resaltado(archivo):
                archivo.unlink(missing_ok=True)
                return None, "sin resaltado visible"
            return f"{self.sub}/{nombre}", None
        except Exception as e:
            if archivo:
                archivo.unlink(missing_ok=True)
            return None, f"error: {str(e).splitlines()[0][:80]}"
        finally:
            try:
                page.evaluate(JS_RESTAURAR)
            except Exception:
                pass
