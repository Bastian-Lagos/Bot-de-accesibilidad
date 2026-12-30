"""Pauta 3.3 (Asistencia de entrada): TR-44 (identificación de errores), TR-46 (sugerencias), TR-47 (prevención de errores), TR-48 (autenticación accesible)
y TR-49 (entrada redundante).

Regla de seguridad: el bot nunca escribe en un campo ni envía un formulario, de modo que no puede provocar ni ver un error de validación. Estos
módulos leen la estructura de cada formulario (campos obligatorios, formatos, zonas de avisos, palabras de la operación, pruebas de verificación) y la
entregan como lista de formularios por revisar, con los datos que la persona revisora necesita. Solo el bloqueo del pegado en campos de acceso se marca como infracción."""
from bot_accesibilidad.analisis.listas import de as listas_de
from bot_accesibilidad.analisis.modulos import criterio
from bot_accesibilidad.analisis.modulos.utilidades import JS_RUTA_UNICA, nuevo_hallazgo

_BASE = JS_RUTA_UNICA + r"""
  const TOPE = {{num:max_candidatos_pagina}};
  const vis = e => { const r = e.getBoundingClientRect(), cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none'; };
  const norm = t => (t || '').trim().replace(/\s+/g, ' ');
  const CAMPOS = 'input:not([type=hidden]):not([type=submit]):not([type=button]):not([type=reset]):not([type=image]):not([type=search]),select,textarea';
  const formularios = () => [...document.querySelectorAll('form')].filter(f => vis(f) && [...f.querySelectorAll(CAMPOS)].some(vis) && !f.matches('[role=search]'));
  const etiqueta = e => { let t = [...(e.labels || [])].map(l => l.textContent).join(' '); if (!norm(t)) t = e.getAttribute('aria-label') || e.title || e.placeholder || ''; return norm(t); };
"""

JS_ERRORES = "() => {" + _BASE + r"""
  const out = [];
  const avisosPagina = document.querySelectorAll('[role=alert],[aria-live=assertive],[aria-live=polite],[role=status]').length;
  for (const f of formularios()) {
    if (out.length >= TOPE) break;
    const campos = [...f.querySelectorAll(CAMPOS)].filter(vis);
    const obligatorios = campos.filter(c => c.required || c.getAttribute('aria-required') === 'true').length;
    const formato = campos.filter(c => /^(email|tel|url|number|date)$/.test(c.type) || c.pattern || c.min || c.max).length;
    if (!obligatorios && !formato) continue;
    out.push({sel: ruta(f), html: f.outerHTML.slice(0, 300), campos: campos.length, obligatorios, formato, nativa: !f.noValidate,
              zona: !!f.querySelector('[role=alert],[aria-live],[role=status],[class*=error],[class*=invalid],[id*=error]'), avisosPagina,
              conInvalid: campos.filter(c => c.hasAttribute('aria-invalid')).length, descritos: campos.filter(c => c.getAttribute('aria-describedby')).length});
  }
  return out;
}"""


@criterio("TR-44")
def identificacion_de_errores(page, ctx=None):
    """Formularios con campos obligatorios o con formato exigido. El bot no los envía, de modo que no ve los mensajes: entrega las señales (validación nativa del
    navegador, zona de avisos, aria-invalid) para que una persona envíe el formulario vacío y verifique que el error se describe en texto."""
    cand = page.evaluate(listas_de(page, ctx).aplicar(JS_ERRORES))
    if not cand:
        return "no_aplicable", []
    hs = []
    for c in cand:
        senales = [f"{c['obligatorios']} campo(s) obligatorio(s)", f"{c['formato']} con formato exigido",
                   "validación nativa del navegador activa" if c["nativa"] else "validación nativa desactivada (novalidate)",
                   "tiene una zona de avisos (alert, aria-live o clase de error)" if c["zona"] else "no se encontró una zona de avisos dentro del formulario",
                   f"{c['conInvalid']} campo(s) con aria-invalid", f"{c['descritos']} campo(s) con descripción asociada"]
        hs.append(nuevo_hallazgo("TR-44", "incompleto", "Formulario con validación: verifique cómo se identifican y describen los errores", c["sel"], c["html"],
                                 detalle="Señales: " + "; ".join(senales) + ".",
                                 como_corregir="Cuando un dato sea inválido, indique cuál campo falla y describa el problema en texto (no solo con color), asociado al campo con aria-describedby."))
    return "sin_infraccion", hs, True


JS_SUGERENCIAS = "() => {" + _BASE + r"""
  const IND = {{lista:indicacion_formato}}, out = [];
  for (const f of formularios()) for (const c of f.querySelectorAll(CAMPOS)) {
    if (out.length >= TOPE) break;
    if (!vis(c) || !(/^(email|tel|url|number|date)$/.test(c.type) || c.pattern || c.minLength > 0 || c.min || c.max)) continue;
    const apoyo = (c.placeholder || '') + ' ' + (c.title || '') + ' ' + etiqueta(c) + ' ' + (c.getAttribute('aria-describedby') || '').split(/\s+/).map(i => { const x = document.getElementById(i); return x ? x.textContent : ''; }).join(' ');
    if (c.getAttribute('aria-describedby') || c.title || IND.test(apoyo)) continue;
    out.push({sel: ruta(c), html: c.outerHTML.slice(0, 300), tipo: c.type, patron: !!c.pattern, etiqueta: etiqueta(c).slice(0, 60)});
  }
  return out;
}"""


@criterio("TR-46")
def sugerencias_ante_errores(page, ctx=None):
    """Campos con formato exigido (correo, teléfono, fecha, patrón, mínimos y máximos) sin una indicación del formato esperado (ejemplo, descripción asociada, título).
    Sin indicación previa es probable que tampoco haya una sugerencia al fallar; una persona debe comprobar qué mensaje aparece al ingresar un dato incorrecto."""
    cand = page.evaluate(listas_de(page, ctx).aplicar(JS_SUGERENCIAS))
    if not cand:
        return "no_aplicable", []
    hs = [nuevo_hallazgo("TR-46", "incompleto", f"Campo con formato exigido sin indicación del formato esperado{(': «' + c['etiqueta'] + '»') if c['etiqueta'] else ''}", c["sel"], c["html"],
                         detalle=f"Es un campo de tipo {c['tipo']}{' con patrón' if c['patron'] else ''} y no se encontró un ejemplo, un título ni una descripción asociada que explique el formato.",
                         como_corregir="Indique el formato con un texto visible (por ejemplo «Ej.: 12.345.678-9») asociado con aria-describedby, y proponga la corrección cuando el dato falle.") for c in cand]
    return "sin_infraccion", hs, True


JS_TRANSACCION = "() => {" + _BASE + r"""
  const SENS = {{lista:transaccion_sensible}}, CONF = {{lista:confirmacion_transaccion}}, out = [];
  for (const f of formularios()) {
    if (out.length >= TOPE) break;
    const botones = [...f.querySelectorAll('button,input[type=submit],input[type=button]')].map(b => b.textContent + ' ' + (b.value || '')).join(' ');
    const texto = [f.id, f.className, f.getAttribute('action') || '', f.getAttribute('aria-label') || '', norm(f.innerText).slice(0, 600), botones].join(' ');
    if (!SENS.test(texto)) continue;
    const casilla = [...f.querySelectorAll('input[type=checkbox]')].some(c => CONF.test(etiqueta(c)) || CONF.test(norm(c.parentElement && c.parentElement.textContent)));
    out.push({sel: ruta(f), html: f.outerHTML.slice(0, 300), casilla, textoConf: CONF.test(norm(f.innerText)) || CONF.test(botones)});
  }
  return out;
}"""


@criterio("TR-47")
def prevencion_de_errores(page, ctx=None):
    """Formularios cuya operación parece tener consecuencias legales, financieras o de datos (pagos, contratos, postulaciones, eliminación de cuentas). Anota si hay una
    casilla de confirmación o palabras de revisión; una persona debe recorrer el proceso y comprobar que se puede revisar, corregir o revertir antes de confirmar."""
    cand = page.evaluate(listas_de(page, ctx).aplicar(JS_TRANSACCION))
    if not cand:
        return "no_aplicable", []
    hs = [nuevo_hallazgo("TR-47", "incompleto", "Formulario con una operación sensible: verifique que se pueda revisar, corregir o revertir", c["sel"], c["html"],
                         detalle="Las palabras del formulario indican una operación con consecuencias. " +
                                 ("Tiene una casilla de confirmación o declaración. " if c["casilla"] else "No tiene casilla de confirmación. ") +
                                 ("Contiene palabras de revisión o confirmación." if c["textoConf"] else "No contiene palabras de revisión o confirmación."),
                         como_corregir="Permita revisar y corregir los datos antes de confirmar, pida una confirmación explícita o ofrezca una forma de deshacer la operación.") for c in cand]
    return "sin_infraccion", hs, True


JS_AUTENTICACION = "() => {" + _BASE + r"""
  const CAP = {{lista:captcha}}, out = [], esc = (window.__botEscuchas || []);
  const pegado = new Set(esc.filter(x => x[0] === 'paste' && /preventDefault|return false/.test(x[2])).map(x => x[1]));
  const marca = e => ((typeof e.className === 'string' ? e.className : '') + ' ' + (e.id || '') + ' ' + (e.getAttribute('src') || '') + ' ' + (e.getAttribute('data-sitekey') ? 'recaptcha' : ''));
  for (const c of document.querySelectorAll('input[type=password],input[autocomplete=username],input[autocomplete=current-password],input[autocomplete=one-time-code]')) {
    if (!vis(c) || out.length >= TOPE) continue;
    const bloqueo = /return false|preventDefault/.test(c.getAttribute('onpaste') || '') || pegado.has(c) || (c.form && pegado.has(c.form));
    const apagado = (c.getAttribute('autocomplete') || '').toLowerCase() === 'off';
    if (bloqueo || apagado) out.push({sel: ruta(c), html: c.outerHTML.slice(0, 300), tipo: bloqueo ? 'pegado' : 'autocompletar'});
  }
  const hayClave = [...document.querySelectorAll('input[type=password]')].some(vis);
  const vistos = new Set();
  for (const e of document.querySelectorAll('iframe,div,img,input,span')) {
    if (out.length >= TOPE) break;
    if (!CAP.test(marca(e)) || !vis(e) || (e.parentElement && vistos.has(e.parentElement))) continue;
    vistos.add(e); out.push({sel: ruta(e), html: e.outerHTML.slice(0, 300), tipo: 'captcha', login: hayClave});
  }
  return out;
}"""


@criterio("TR-48")
def autenticacion_accesible(page, ctx=None):
    """Pasos de autenticación con pruebas cognitivas o que impiden usar el gestor de contraseñas. Es infracción el código que bloquea pegar en un campo de acceso (impide
    el gestor de contraseñas); quedan a revisión el autocompletado apagado y los CAPTCHA, que exigen una prueba y deben tener una alternativa."""
    cand = page.evaluate(listas_de(page, ctx).aplicar(JS_AUTENTICACION))
    if not cand:
        return "no_aplicable", []
    hs = []
    for c in cand:
        if c["tipo"] == "pegado":
            hs.append(nuevo_hallazgo("TR-48", "violacion", "Un campo de acceso bloquea pegar texto", c["sel"], c["html"],
                                     detalle="El código impide pegar en este campo, lo que bloquea gestores de contraseñas y a quienes no pueden escribir la clave.",
                                     como_corregir="Permita pegar y el autocompletado en los campos de usuario y contraseña (elimine onpaste y el preventDefault del evento paste)."))
        elif c["tipo"] == "autocompletar":
            hs.append(nuevo_hallazgo("TR-48", "incompleto", "Un campo de acceso desactiva el autocompletado", c["sel"], c["html"],
                                     detalle='El campo tiene autocomplete="off". Los navegadores suelen ignorarlo en contraseñas, pero conviene permitir el gestor de contraseñas.',
                                     como_corregir='Use autocomplete="username" y autocomplete="current-password".'))
        else:
            hs.append(nuevo_hallazgo("TR-48", "incompleto", "Prueba de verificación (CAPTCHA) en la página: verifique que exista una alternativa", c["sel"], c["html"],
                                     detalle="Se detectó un CAPTCHA" + (" junto a un campo de contraseña." if c["login"] else ".") + " Si exige reconocer, transcribir o resolver algo, debe existir un método alternativo.",
                                     como_corregir="Ofrezca una alternativa que no exija una prueba cognitiva (por ejemplo, un código por correo o un enlace de acceso)."))
    return ("infraccion" if any(h.tipo == "violacion" for h in hs) else "sin_infraccion"), hs, True


JS_REDUNDANTE = "() => {" + _BASE + r"""
  const RED = {{lista:entrada_redundante}}, out = [];
  for (const f of formularios()) {
    const campos = [...f.querySelectorAll(CAMPOS)].filter(vis), tokens = {};
    for (const c of campos) {
      if (out.length >= TOPE) break;
      const t = etiqueta(c), a = (c.getAttribute('autocomplete') || '').toLowerCase();
      if (RED.test(t)) out.push({sel: ruta(c), html: c.outerHTML.slice(0, 300), motivo: 'etiqueta', etiqueta: t.slice(0, 60)});
      else if (a && !/^(off|on)$/.test(a) && !/radio|checkbox/.test(c.type)) { if (tokens[a]) out.push({sel: ruta(c), html: c.outerHTML.slice(0, 300), motivo: 'repetido', etiqueta: a}); tokens[a] = 1; }
    }
  }
  return out;
}"""


@criterio("TR-49")
def entrada_redundante(page, ctx=None):
    """Campos que piden repetir un dato dentro del mismo formulario («confirme su correo», «repita la contraseña») o dos campos con el mismo autocompletado. Algunas repeticiones
    están permitidas (confirmar una contraseña nueva), por lo que son candidatos. Los procesos de varios pasos no se pueden recorrer sin enviar el formulario."""
    cand = page.evaluate(listas_de(page, ctx).aplicar(JS_REDUNDANTE))
    if not cand:
        return "no_aplicable", []
    hs = [nuevo_hallazgo("TR-49", "incompleto", ("El formulario pide repetir un dato: " + f"«{c['etiqueta']}»") if c["motivo"] == "etiqueta" else f"Dos campos del mismo formulario piden el mismo dato ({c['etiqueta']})", c["sel"], c["html"],
                         detalle="Pedir de nuevo un dato ya ingresado en el mismo proceso solo se permite por seguridad o si la información dejó de ser válida.",
                         como_corregir="Prellene o autocomplete el dato, o permita seleccionarlo, en lugar de pedir que se escriba otra vez.") for c in cand]
    return "sin_infraccion", hs, True
