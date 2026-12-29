"""Inicio del navegador con la menor superficie de red y de riesgo posible.

El bot visita sitios que no controla. Por eso el navegador se lanza siempre desde aquí (rastreo, verificador, PDF y pruebas):
- sin servicios en segundo plano de Chromium (actualizaciones de componentes, sincronización, navegación segura, descubrimiento
  de dispositivos/mDNS, telemetría), que son los que suelen provocar avisos del firewall o conexiones ajenas a la evaluación;
- WebRTC limitado a no abrir sockets UDP ni revelar direcciones locales;
- contextos sin permisos (geolocalización, cámara, notificaciones...), sin service workers y sin descargas;
- las páginas públicas no pueden hacer pedir recursos a localhost ni a la red local (ver `es_red_local`).
"""
import ipaddress
from urllib.parse import urlsplit

ARGUMENTOS = [
    "--disable-background-networking",
    "--disable-component-update",
    "--disable-sync",
    "--disable-default-apps",
    "--disable-extensions",
    "--disable-domain-reliability",
    "--disable-client-side-phishing-detection",
    "--disable-breakpad",
    "--no-pings",
    "--no-first-run",
    "--no-default-browser-check",
    "--metrics-recording-only",
    "--mute-audio",
    "--password-store=basic",
    "--use-mock-keychain",
    "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
    "--webrtc-ip-handling-policy=disable_non_proxied_udp",
    "--disable-features=MediaRouter,DialMediaRouteProvider,WebRtcHideLocalIpsWithMdns,OptimizationHints,Translate,AutofillServerCommunication,CertificateTransparencyComponentUpdater",
]

# Opciones de cada contexto: sin permisos, sin service workers (no corren código fuera de la página) y sin descargas.
OPCIONES_CONTEXTO = dict(accept_downloads=False, service_workers="block", permissions=[], java_script_enabled=True)

# Se ejecuta antes que el código de cada página: la evaluación no necesita conexiones WebRTC.
SCRIPT_SIN_WEBRTC = """
for (const n of ['RTCPeerConnection','webkitRTCPeerConnection','RTCDataChannel']) {
  try { Object.defineProperty(window, n, {value: undefined, configurable: true}); } catch (e) {}
}
"""


def lanzar(pw):
    """Lanza Chromium sin interfaz y con los argumentos restrictivos."""
    return pw.chromium.launch(headless=True, args=ARGUMENTOS)


def es_red_local(url):
    """True si la dirección apunta a este equipo o a la red local (localhost, loopback, privada, link-local, .local, sin punto)."""
    h = (urlsplit(url).hostname or "").lower().rstrip(".")
    if not h:
        return False
    if h == "localhost" or h.endswith(".localhost") or h.endswith(".local") or h.endswith(".internal") or "." not in h and ":" not in h:
        return True
    try:
        ip = ipaddress.ip_address(h)
    except ValueError:
        return False
    return ip.is_loopback or ip.is_private or ip.is_link_local or ip.is_reserved or ip.is_unspecified or ip.is_multicast
