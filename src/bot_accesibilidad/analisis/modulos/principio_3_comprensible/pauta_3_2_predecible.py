"""Pauta 3.2 (Predecible): TR-39 (al recibir el foco) y TR-40 (al recibir entradas)."""
from bot_accesibilidad.analisis.listas import de as listas_de
from bot_accesibilidad.analisis.contexto import Contexto
from bot_accesibilidad.analisis.modulos import criterio
from bot_accesibilidad.analisis.modulos.utilidades import JS_RUTA_UNICA, nuevo_hallazgo

TIPOS = {"navegacion": "intentó llevar a otra dirección", "ventana": "intentó abrir una ventana nueva",
         "envio": "intentó enviar datos", "dialogo": "mostró un diálogo"}

JS_CAMBIOS = "() => {" + JS_RUTA_UNICA + r"""
  const esc = window.__botEscuchas || [], codigo = new Map();
  for (const [t, el, src] of esc) if ((t === 'change' || t === 'input') && el && el.nodeType === 1) codigo.set(el, (codigo.get(el) || '') + ' ' + src);
  const NAV = {{lista:codigo_navegacion}};
  const campos = document.querySelectorAll('select,input[type=radio],input[type=checkbox]'), out = [];
  for (const e of campos) {
    const attr = e.getAttribute('onchange') || '';
    if (!attr && !codigo.has(e)) continue;
    const src = attr + ' ' + (codigo.get(e) || ''), form = e.form;
    const hayBoton = !!(form && form.querySelector('button:not([type=button]):not([type=reset]),input[type=submit],input[type=image]'));
    const nav = NAV.test(src), sinBoton = !!(form && !hayBoton);
    if (nav || sinBoton) out.push({sel: ruta(e), html: e.outerHTML.slice(0, 500), nav, sinBoton});
  }
  return {n: campos.length, out: out.slice(0, 50)};
}"""


@criterio("TR-39")
def al_recibir_el_foco(page, ctx=None):
    """Durante el recorrido con Tab, enfocar un elemento no debe abrir ventanas, cambiar de página, enviar datos ni mostrar diálogos.
    La protección del recorrido bloquea esos intentos, de modo que el bot no los sufre; solo quedan registrados."""
    ctx = ctx or Contexto(page)
    if not ctx.interaccion:
        return "no_evaluable", []
    rec = ctx.teclado()
    if rec.terminado == "sin_enfocables":
        return "no_aplicable", []
    if rec.terminado in ("saltado", "desactivado"):
        return "no_evaluable", []
    hs = [nuevo_hallazgo("TR-39", "violacion", f"Al recibir el foco, la página {TIPOS.get(tipo, tipo)}", sel, "",
                         detalle=f"{detalle}. El bot lo bloqueó y siguió.",
                         como_corregir="No dispare cambios de contexto con el evento de foco; espere a que el usuario active el control.")
          for sel, tipo, detalle in rec.cambios]
    return ("infraccion" if hs else "sin_infraccion"), hs


@criterio("TR-40")
def al_recibir_entradas(page, ctx=None):
    """Sin escribir en campos (no está permitido), detecta listas y casillas que reaccionan a un cambio navegando o sin botón de envío."""
    d = page.evaluate(listas_de(page, ctx).aplicar(JS_CAMBIOS))
    if d["n"] == 0:
        return "no_aplicable", []
    hs = [nuevo_hallazgo("TR-40", "incompleto", "Campo que reacciona al cambiar su valor" + (" navegando o enviando" if o["nav"] else ""),
                         o["sel"], o["html"],
                         detalle=("Su código de cambio parece navegar o enviar. " if o["nav"] else "") +
                                 ("Está en un formulario sin botón de envío. " if o["sinBoton"] else "") +
                                 "Verifique que se avise al usuario antes de provocar un cambio de contexto.")
          for o in d["out"]]
    return "sin_infraccion", hs, True
