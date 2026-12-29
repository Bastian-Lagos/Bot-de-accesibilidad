import pytest

from bot_accesibilidad.rastreo import lanzador


@pytest.mark.parametrize("url,esperado", [
    ("http://localhost:8080/x", True), ("http://127.0.0.1/", True), ("http://[::1]/", True), ("http://192.168.1.1/", True),
    ("http://10.0.0.5/", True), ("http://169.254.169.254/latest", True), ("http://intranet/", True), ("http://impresora.local/", True),
    ("https://www.sii.cl/", False), ("https://200.1.2.3/", False), ("https://gob.cl:8443/a", False)])
def test_detecta_red_local(url, esperado):
    assert lanzador.es_red_local(url) is esperado


def test_argumentos_cortan_servicios_de_fondo():
    a = " ".join(lanzador.ARGUMENTOS)
    for clave in ("--disable-background-networking", "--disable-component-update", "--disable-sync", "disable_non_proxied_udp", "MediaRouter"):
        assert clave in a


@pytest.mark.navegador
def test_contexto_sin_webrtc_ni_service_workers(navegador):
    ctx = navegador.new_context(**lanzador.OPCIONES_CONTEXTO)
    ctx.add_init_script(lanzador.SCRIPT_SIN_WEBRTC)
    pg = ctx.new_page()
    pg.set_content("<p>x</p>")
    assert pg.evaluate("typeof RTCPeerConnection") == "undefined"
    ctx.close()
