import pytest

from bot_accesibilidad import config
from bot_accesibilidad.analisis import ubicacion
from bot_accesibilidad.analisis.consolidacion import analizar_pagina
from bot_accesibilidad.analisis.matriz import cargar_matriz

PIE = """<!doctype html><html lang="es"><head><title>t</title></head><body><main><h1>Inicio</h1><p>Texto</p></main>
<footer><h2>Redes sociales</h2><div class="123"><a class="TextoEjemplo" href="https://x.test/1"><svg width="24" height="24"><circle cx="12" cy="12" r="10"/></svg></a></div></footer></body></html>"""


def test_formatear_describe_sin_depender_de_nombres_del_codigo():
    d = {"tipo": "enlace", "texto": "", "seccion": "el pie de página", "encabezado": "Redes sociales", "pct": 98, "visible": True}
    assert ubicacion.formatear(d).splitlines() == ["Enlace sin texto", "En el pie de página · después del encabezado «Redes sociales»",
                                                    "Parte inferior de la página (≈98 %)"]
    assert "No determinada" in ubicacion.formatear(None)
    assert ubicacion.formatear({"tipo": "encabezado", "texto": "", "seccion": "", "encabezado": "", "pct": 0, "visible": False}).startswith("Encabezado vacío")


@pytest.mark.navegador
def test_ubicacion_de_iconos_sin_texto_en_el_pie(pagina, servidor):
    pagina.goto(servidor(PIE))
    datos = pagina.evaluate(ubicacion.JS_UBICACION, ["a.TextoEjemplo", ".no-existe"])
    assert datos[1] is None
    texto = ubicacion.formatear(datos[0])
    assert "Enlace sin texto" in texto and "pie de página" in texto and "«Redes sociales»" in texto
    assert "123" not in texto and "TextoEjemplo" not in texto  # nunca se usan nombres internos del código


@pytest.mark.navegador
def test_analisis_completo_detecta_infracciones_y_registra_su_ubicacion(pagina, servidor):
    pagina.goto(servidor(PIE))
    matriz, _ = cargar_matriz(config.RUTA_MATRIZ)
    res, errores = analizar_pagina(pagina, matriz, config.RUTA_AXE.read_text(encoding="utf-8"))
    assert errores == [] and res["TR-51"].resultado == "infraccion"
    assert "pie de página" in res["TR-51"].hallazgos[0].ubicacion


@pytest.mark.navegador
def test_axe_funciona_aunque_el_sitio_tenga_una_csp_estricta(navegador, tmp_path):
    import http.server, threading
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self):
            b = b'<!doctype html><html lang="es"><head><title>t</title></head><body><img src="data:image/gif;base64,R0lGODlhAQABAAAAACw="></body></html>'
            self.send_response(200); self.send_header("Content-Type", "text/html")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'")
            self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        pg = navegador.new_context().new_page()
        pg.goto(f"http://127.0.0.1:{srv.server_address[1]}/")
        matriz, _ = cargar_matriz(config.RUTA_MATRIZ)
        res, errores = analizar_pagina(pg, matriz, config.RUTA_AXE.read_text(encoding="utf-8"))
        assert errores == [] and res["TR-1"].resultado == "infraccion"
    finally:
        srv.shutdown()
