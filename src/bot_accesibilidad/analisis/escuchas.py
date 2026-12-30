"""Registro de los escuchas de eventos que la página instala con addEventListener.

Se instala como script inicial del contexto del navegador, antes de que corra el código de la página. Permite saber, sin
interactuar, qué elementos reaccionan al clic, qué atajos de teclado hay y qué campos reaccionan a un cambio. También registra los temporizadores
largos (20 s o más) con un fragmento de su código, que sirven para detectar límites de tiempo (cierres de sesión, recargas).
"""
JS_INIT_ESCUCHAS = r"""(() => {
  if (window.__botEscuchas) return;
  const reg = [], TIPOS = new Set(['click', 'dblclick', 'mousedown', 'mouseup', 'pointerdown', 'pointerup', 'touchstart', 'touchend',
    'keydown', 'keypress', 'keyup', 'change', 'input', 'dragstart', 'devicemotion', 'deviceorientation', 'gesturestart', 'gesturechange',
    'touchmove', 'paste', 'drop']), CON_CODIGO = new Set(['change', 'input', 'mousedown', 'pointerdown', 'touchstart', 'paste']);
  window.__botEscuchas = reg;  // [tipo, objetivo, fragmento del código (solo change, input, mousedown, pointerdown, touchstart y paste)]
  const original = EventTarget.prototype.addEventListener;
  EventTarget.prototype.addEventListener = function (tipo, ...resto) {
    try {
      if (reg.length < 8000 && TIPOS.has(tipo))
        reg.push([tipo, this, CON_CODIGO.has(tipo) ? String(resto[0]).slice(0, 300) : '']);
    } catch (e) {}
    return original.call(this, tipo, ...resto);
  };
  const tmp = [];
  window.__botTemporizadores = tmp;  // [función, milisegundos, fragmento del código] de 20 s o más
  const cortos = window.__botTemporizadoresCortos = [];  // los de 1 a 20 s: solo importan si su código cierra la sesión o redirige
  for (const nombre of ['setTimeout', 'setInterval']) {
    const orig = window[nombre];
    window[nombre] = function (fn, ms, ...resto) {
      try { const n = Number(ms);
        if (tmp.length < 300 && n >= 20000) tmp.push([nombre, n, String(fn).slice(0, 400)]);
        else if (cortos.length < 300 && n >= 1000 && n < 20000) cortos.push([nombre, n, String(fn).slice(0, 400)]); } catch (e) {}
      return orig.call(this, fn, ms, ...resto);
    };
  }
})();"""


def instalar(contexto):
    """Registra el script en un contexto de Playwright (debe hacerse antes de abrir páginas)."""
    contexto.add_init_script(JS_INIT_ESCUCHAS)
