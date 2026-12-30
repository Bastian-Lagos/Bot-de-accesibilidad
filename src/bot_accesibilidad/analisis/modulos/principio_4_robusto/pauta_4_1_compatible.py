"""Pauta 4.1 (Compatible): TR-52 (mensajes de estado)."""
from bot_accesibilidad.analisis.listas import de as listas_de
from bot_accesibilidad.analisis.modulos import criterio
from bot_accesibilidad.analisis.modulos.utilidades import JS_RUTA_UNICA, nuevo_hallazgo

JS_ESTADO = "() => {" + JS_RUTA_UNICA + r"""
  const MSG = {{lista:mensaje_estado}}, CONT = {{lista:contenedor_mensaje}}, MAXL = {{num:largo_max_mensaje_estado}}, TOPE = {{num:max_candidatos_pagina}};
  const vis = e => { const r = e.getBoundingClientRect(), cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none'; };
  const viva = e => !!e.closest('[role=status],[role=alert],[role=log],[role=alertdialog],[aria-live]:not([aria-live=off])');
  const regiones = document.querySelectorAll('[role=status],[role=alert],[role=log],[aria-live]:not([aria-live=off])').length;
  const out = [], vistos = [];
  for (const e of document.querySelectorAll('p,div,span,li,strong,section,aside')) {
    if (out.length >= TOPE) break;
    if (e.children.length > 3 || e.closest('script,style,nav,footer') || !vis(e) || viva(e)) continue;
    const t = (e.innerText || '').trim().replace(/\s+/g, ' ');
    const porTexto = t.length > 3 && t.length <= MAXL && MSG.test(t);
    const porClase = CONT.test((typeof e.className === 'string' ? e.className : '') + ' ' + (e.id || '')) && t.length > 3 && t.length <= MAXL;
    if (!porTexto && !porClase) continue;
    if (vistos.some(x => x.contains(e) || e.contains(x))) continue;
    vistos.push(e); out.push({sel: ruta(e), html: e.outerHTML.slice(0, 300), texto: t.slice(0, 100), por: porTexto ? 'texto' : 'clase'});
  }
  return {out, regiones};
}"""


@criterio("TR-52")
def mensajes_de_estado(page, ctx=None):
    """Textos que parecen mensajes de estado (envío, guardado, carga, resultados) o contenedores de avisos (toast, alerta) que no están dentro de una región role=status,
    role=alert o aria-live. Si el mensaje ya está en la página al cargar, no necesita anunciarse; los que aparecen después de una acción no se pueden ver sin ejecutarla,
    por lo que una persona debe provocarlos y comprobar que un lector de pantalla los anuncia."""
    d = page.evaluate(listas_de(page, ctx).aplicar(JS_ESTADO))
    if not d["out"]:
        return "no_aplicable", []
    hs = [nuevo_hallazgo("TR-52", "incompleto", f"Posible mensaje de estado sin región que lo anuncie: «{c['texto']}»", c["sel"], c["html"],
                         detalle=f"{'El texto' if c['por'] == 'texto' else 'El nombre de clase'} indica un aviso y no está dentro de una región con role=status, role=alert o aria-live. La página tiene {d['regiones']} región(es) de este tipo.",
                         como_corregir='Haga que el contenedor del mensaje exista en la página desde el inicio con role="status" (o role="alert" si es urgente) y cambie su texto, sin mover el foco.') for c in d["out"]]
    return "sin_infraccion", hs, True
