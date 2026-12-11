"""Registro de los escuchas de eventos que la página instala con addEventListener.

Se instala como script inicial del contexto del navegador, antes de que corra el código de la página. Permite saber, sin
interactuar, qué elementos reaccionan al clic, qué atajos de teclado hay y qué campos reaccionan a un cambio.
"""
JS_INIT_ESCUCHAS = r"""(() => {
  if (window.__botEscuchas) return;
  const reg = [], TIPOS = new Set(['click', 'dblclick', 'mousedown', 'mouseup', 'pointerdown', 'pointerup', 'touchstart', 'touchend',
    'keydown', 'keypress', 'keyup', 'change', 'input', 'dragstart', 'devicemotion', 'deviceorientation']);
  window.__botEscuchas = reg;  // [tipo, objetivo, fragmento del código (solo change/input)]
  const original = EventTarget.prototype.addEventListener;
  EventTarget.prototype.addEventListener = function (tipo, ...resto) {
    try {
      if (reg.length < 8000 && TIPOS.has(tipo))
        reg.push([tipo, this, (tipo === 'change' || tipo === 'input') ? String(resto[0]).slice(0, 300) : '']);
    } catch (e) {}
    return original.call(this, tipo, ...resto);
  };
})();"""


def instalar(contexto):
    """Registra el script en un contexto de Playwright (debe hacerse antes de abrir páginas)."""
    contexto.add_init_script(JS_INIT_ESCUCHAS)
