"""Evaluación de varios sitios a la vez (un navegador por hilo de trabajo).

Cada trabajador tiene su propio Playwright y su propio navegador (la API síncrona de Playwright no se comparte entre hilos) y toma el
siguiente sitio pendiente de la cola. Lo compartido es seguro para varios hilos: la base de datos (cerrojo del Repositorio), el
limitador de ritmo (turnos por sitio) y el registro. Cada sitio sigue recorriéndose de forma secuencial y respetando su propia cortesía.
Con un solo trabajador no se crean hilos: se usa el navegador ya iniciado, exactamente como antes.
"""
import logging
import queue
import threading

from bot_accesibilidad.rastreo import lanzador

log = logging.getLogger(__name__)
LIMITE_TRABAJADORES = 4  # más navegadores simultáneos saturan la memoria de un equipo común


def trabajadores_por_defecto(n_sitios):
    """Valor automático: hasta 3 sitios a la vez, sin superar la cantidad de sitios."""
    return max(1, min(3, n_sitios))


def evaluar(sitios, crear_rastreador, trabajadores, detener, navegador_principal=None, al_fallar=None):
    """Evalúa los sitios [(nombre, url)] y devuelve (resultados en el orden de entrada, hubo_errores).

    crear_rastreador(browser) -> Rastreador del trabajador. detener: threading.Event para pedir que se interrumpa el trabajo.
    """
    pendientes, resultados, hubo_error = queue.Queue(), {}, [False]
    for i, s in enumerate(sitios):
        pendientes.put((i, s))

    def trabajar(rastreador):
        while not detener.is_set():
            try:
                i, (nombre, url) = pendientes.get_nowait()
            except queue.Empty:
                return
            try:
                resultados[i] = rastreador.evaluar_sitio(nombre, url)
            except Exception as e:  # un sitio con falla no detiene a los demás
                log.error(f"Error inesperado en {nombre}: {e}")
                hubo_error[0] = True
                if al_fallar:
                    al_fallar(nombre)

    n = max(1, min(trabajadores, LIMITE_TRABAJADORES, len(sitios) or 1))
    if n == 1:
        trabajar(crear_rastreador(navegador_principal))
        return [resultados[i] for i in sorted(resultados)], hubo_error[0]

    def hilo():
        pw = browser = None
        try:
            from playwright.sync_api import sync_playwright
            pw = sync_playwright().start()
            browser = lanzador.lanzar(pw)
            trabajar(crear_rastreador(browser))
        except Exception as e:
            log.error(f"Un trabajador no pudo iniciar el navegador ({e}); los demás continúan")
            hubo_error[0] = True
        finally:
            for cerrar in (getattr(browser, "close", None), getattr(pw, "stop", None)):
                try:
                    if cerrar:
                        cerrar()
                except Exception:
                    pass

    hilos = [threading.Thread(target=hilo, name=f"trabajador-{k + 1}", daemon=True) for k in range(n)]
    for h in hilos:
        h.start()
    try:
        while any(h.is_alive() for h in hilos):
            for h in hilos:
                h.join(0.3)  # con tiempo de espera, para poder atender Ctrl+C
    except KeyboardInterrupt:
        detener.set()
        for h in hilos:
            h.join(30)
        raise
    return [resultados[i] for i in sorted(resultados)], hubo_error[0]
