import functools
import http.server
import threading

import pytest

GIF = "data:image/gif;base64,R0lGODlhAQABAAAAACw="


@pytest.fixture
def servidor(tmp_path):
    """Sirve el contenido de tmp_path por HTTP en un puerto libre. Uso: url = servidor('<html>...', 'pagina.html')."""
    manejador = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(tmp_path))
    manejador.log_message = lambda *a, **k: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), manejador)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def publicar(html, nombre="index.html"):
        (tmp_path / nombre).write_text(html, encoding="utf-8")
        return f"http://127.0.0.1:{srv.server_address[1]}/{nombre}"

    yield publicar
    srv.shutdown()


@pytest.fixture(scope="session")
def navegador():
    playwright = pytest.importorskip("playwright.sync_api")
    pw = playwright.sync_playwright().start()
    try:
        from bot_accesibilidad.rastreo import lanzador
        b = lanzador.lanzar(pw)
    except Exception:
        pw.stop()
        pytest.skip("Chromium no está instalado (python -m playwright install chromium)")
    yield b
    b.close()
    pw.stop()


@pytest.fixture
def pagina(navegador):
    from bot_accesibilidad.analisis import escuchas
    ctx = navegador.new_context(viewport={"width": 1280, "height": 720})
    escuchas.instalar(ctx)  # igual que en el rastreador
    yield ctx.new_page()
    ctx.close()
