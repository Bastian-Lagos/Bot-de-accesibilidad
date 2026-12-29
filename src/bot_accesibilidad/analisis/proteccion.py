"""Protección durante la interacción con la página (teclado y puntero).

Mientras se interactúa, se bloquean las navegaciones de la página principal y todo envío de datos (POST, PUT...) —las navegaciones se responden con 204 para que la página no cambie—, se cierran las
ventanas emergentes y se descartan los diálogos. Así, aunque una página maliciosa reaccione al foco o al puntero, no puede sacar
al bot de la página ni enviar información. Cada intento queda registrado y sirve como evidencia (p. ej. TR-39).
"""
import logging

log = logging.getLogger(__name__)
METODOS_SEGUROS = ("GET", "HEAD", "OPTIONS")


JS_SIN_VENTANAS = """() => {
  window.__botVentanas = window.__botVentanas || [];
  window.open = function (u) { try { window.__botVentanas.push(String(new URL(u || 'about:blank', location.href))); } catch (e) { window.__botVentanas.push(String(u)); } return null; };
}"""


class Proteccion:
    def __init__(self, page):
        self.page, self.eventos = page, []  # [(tipo, detalle)]

    def _ruta(self, route, request):
        if request.is_navigation_request() and request.frame == self.page.main_frame:
            self.eventos.append(("navegacion", request.url))
            # 204 «sin contenido»: el navegador se queda en la página actual. Abortar la solicitud, en cambio, haría que Chrome
            # reemplazara la página por su página de error y se perdería todo el estado del análisis.
            return route.fulfill(status=204)
        if request.method not in METODOS_SEGUROS:
            self.eventos.append(("envio", f"{request.method} {request.url}"))
            return route.abort()
        route.fallback()  # el resto sigue su curso normal (incluido el filtro de dominios externos)

    def _popup(self, popup):
        self.eventos.append(("ventana", popup.url))
        try:
            popup.close()
        except Exception:
            pass

    def _dialogo(self, dialogo):
        self.eventos.append(("dialogo", dialogo.message[:120]))
        try:
            dialogo.dismiss()
        except Exception:
            pass  # otro manejador ya lo descartó

    def recoger(self):
        """Suma a los eventos los intentos de window.open registrados por la página (no depende de que llegue el aviso de ventana)."""
        try:
            vistos = {d for t, d in self.eventos if t == "ventana"}
            for url in self.page.evaluate("() => { const v = window.__botVentanas || []; window.__botVentanas = []; return v; }"):
                if url not in vistos:
                    self.eventos.append(("ventana", url))
        except Exception:
            pass

    def __enter__(self):
        self.page.route("**/*", self._ruta)
        self.page.on("popup", self._popup)
        self.page.on("dialog", self._dialogo)
        try:  # window.open no abre nada: solo se registra el intento (así no depende de la llegada del aviso de ventana)
            self.page.evaluate(JS_SIN_VENTANAS)
        except Exception:
            pass
        return self

    def __exit__(self, *exc):
        self.recoger()
        for accion in (lambda: self.page.unroute("**/*", self._ruta), lambda: self.page.remove_listener("popup", self._popup),
                       lambda: self.page.remove_listener("dialog", self._dialogo)):
            try:
                accion()
            except Exception:
                pass
        return False
