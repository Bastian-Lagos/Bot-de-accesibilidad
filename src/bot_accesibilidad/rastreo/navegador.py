"""Recorrido de un sitio: navegación con Playwright, reglas de cortesía, alcance y evaluación de cada página."""
import logging
import time
from collections import Counter, deque
from urllib.parse import urlparse

from bot_accesibilidad import config
from bot_accesibilidad.analisis import consolidacion, escuchas, puntuacion
from bot_accesibilidad.analisis import listas as listas_mod, modulos
from bot_accesibilidad.analisis.contexto import Contexto
from bot_accesibilidad.analisis.vigilante import Vigilante
from bot_accesibilidad.capturas.capturador import Capturador
from bot_accesibilidad.modelos import PaginaEvaluada, Sitio
from bot_accesibilidad.rastreo import lanzador
from bot_accesibilidad.rastreo.alcance import clasificar, host, normalizar, patron_url, sin_www, url_valida
from bot_accesibilidad.rastreo.robots import ReglasRobots, leer_robots

log = logging.getLogger(__name__)


class Rastreador:
    def __init__(self, a, matriz, axe_js, axe_es, browser, repo, limitador, confirmar_redireccion, dir_rel, fecha):
        """a: parámetros del usuario (max_paginas, max_subdominios, max_por_patron, imagenes, salida)."""
        self.a, self.matriz, self.axe_js, self.axe_es = a, matriz, axe_js, axe_es
        self.browser, self.repo, self.limitador = browser, repo, limitador
        self.confirmar_redireccion, self.dir_rel, self.fecha = confirmar_redireccion, dir_rel, fecha
        self.robots = {}

    # ------------------------------------------------------------------ robots y filtros de red
    def reglas(self, netloc, esquema="https", clave=""):
        if netloc not in self.robots:
            texto, modo, detalle = leer_robots(self.browser, netloc, esquema, clave or netloc, self.limitador)
            self.robots[netloc] = ReglasRobots(texto, modo, detalle)
            if modo == "restrictivo":
                log.warning(f"  robots.txt de {netloc}: {detalle}; modo restrictivo")
            else:
                log.info(f"  robots.txt de {netloc}: {detalle}")
        return self.robots[netloc]

    def _filtrar(self, route, rq, S):
        """Bloquea navegaciones del documento principal hacia dominios externos."""
        if rq.is_navigation_request() and rq.resource_type == "document" and rq.frame.parent_frame is None:
            h = host(rq.url)
            if clasificar(h, S.principales, S.base) == "externo":
                S.redir_ext = h
                return route.abort()
        # Una página pública no puede hacer que el bot consulte este equipo ni la red local (SSRF); si la base es local (pruebas), se permite.
        if lanzador.es_red_local(rq.url) and not lanzador.es_red_local(f"https://{S.base}"):
            S.bloqueos_red_local = getattr(S, "bloqueos_red_local", 0) + 1
            return route.abort()
        route.continue_()

    # ------------------------------------------------------------------ una página
    def procesar(self, S, url, capa, origen, prof, inicial=False):
        reg = self.reglas(urlparse(url).netloc, urlparse(url).scheme, S.base)
        out = {"estado": "error", "links": [], "fatal": False}

        def registrar(est, mot, cod=None, fin=None, ms=None, it=0, res=None):
            self.repo.guardar_pagina(S, url, fin, origen, capa, prof, est, mot, cod, ms, it, res)
            if est in ("omitida", "error"):
                S.omitidas.append((url, mot))

        if not reg.permite(url):
            registrar("omitida", "robots.txt")
            log.info(f"  omitida (robots.txt): {url}")
            return dict(out, estado="omitida")
        delay, t0, motivo, codigo = max(config.RETARDO_MIN, reg.delay or 0), time.time(), "error desconocido", None
        for intento in range(config.REINTENTOS + 1):
            if intento:
                S.reintentos += 1
            self.limitador.esperar(S.base, delay)
            ctx = self.browser.new_context(user_agent=config.UA, viewport={"width": 1280, "height": 720}, **lanzador.OPCIONES_CONTEXTO)
            ctx.add_init_script(lanzador.SCRIPT_SIN_WEBRTC)
            escuchas.instalar(ctx)  # registra los escuchas de eventos de la página (clic, teclado, cambios)
            hosts, S.redir_ext = set(), None
            try:
                ctx.route("**/*", lambda route, rq: self._filtrar(route, rq, S))
                page = ctx.new_page()
                page.on("request", lambda rq: hosts.add(host(rq.url)))
                page.on("dialog", lambda d: d.dismiss())
                try:
                    resp = page.goto(url, wait_until="load", timeout=config.TIMEOUT_NAV)
                    try:
                        page.wait_for_load_state("networkidle", timeout=8000)
                    except Exception:
                        pass
                except Exception as e:
                    if S.redir_ext:  # redirección a otro dominio
                        if inicial and self.confirmar_redireccion(S.redir_ext):
                            S.base, S.principales = sin_www(S.redir_ext), {S.redir_ext}
                            continue
                        mot = "redirección inicial a otro dominio" if inicial else "redirección externa"
                        registrar("omitida", mot, it=intento + 1)
                        return dict(out, estado="omitida", fatal=inicial)
                    if "Download is starting" in str(e):  # documento descargable: no es una página
                        registrar("omitida", "descarga de archivo (no es una página HTML)", it=intento + 1)
                        return dict(out, estado="omitida")
                    motivo = str(e).splitlines()[0][:150]
                    log.warning(f"  intento {intento + 1}: {motivo}")
                    self.repo.incidencia(S, url, "navegacion", motivo)
                    if "ERR_NAME_NOT_RESOLVED" in motivo:  # el dominio no existe: reintentar no sirve
                        S.dominios_inexistentes += 1
                        break
                    continue
                codigo = resp.status if resp else None
                if codigo in (429, 503):  # espera creciente
                    ra = resp.headers.get("retry-after", "")
                    espera = max(float(ra) if ra.isdigit() else 0, delay * 2 ** intento)
                    motivo = f"HTTP {codigo}"
                    if espera > config.TOPE_ESPERA:
                        out["fatal"], S.parcial = True, True
                        break
                    log.warning(f"  {motivo}; espera {espera:.0f} s")
                    self.repo.incidencia(S, url, "limite_tasa", motivo)
                    time.sleep(espera)
                    continue
                if codigo in (401, 403):  # no se elude ningún bloqueo
                    S.bloqueos += 1
                    self.repo.incidencia(S, url, "bloqueo", f"HTTP {codigo}")
                    registrar("omitida", f"requiere autenticación o bloqueo (HTTP {codigo})", codigo, it=intento + 1)
                    if S.bloqueos >= config.UMBRAL_BLOQUEOS:
                        S.parcial, out["fatal"] = True, True
                    return dict(out, estado="omitida")
                if codigo and codigo >= 500 and intento < config.REINTENTOS:
                    motivo = f"HTTP {codigo}"
                    continue
                if codigo and codigo >= 400:
                    motivo = f"HTTP {codigo}"
                    break
                if "html" not in (resp.headers.get("content-type", "") if resp else ""):
                    registrar("omitida", "contenido no HTML", codigo, it=intento + 1)
                    return dict(out, estado="omitida")
                S.bloqueos = 0
                final = normalizar(page.url)
                cls = clasificar(host(final), S.principales, S.base)
                if cls == "derivado" and inicial:
                    S.principales.add(host(final))
                elif cls == "derivado" and origen == "principal" and host(final) != host(url):
                    self.registrar_derivado(S, final, capa + 1)
                    registrar("omitida", "derivada a subdominio", codigo, final, it=intento + 1)
                    return dict(out, estado="omitida")
                clave_final = host(final) + urlparse(final).path  # la consulta no distingue páginas
                if clave_final in S.finales:
                    registrar("omitida", "duplicada (misma dirección final)", codigo, final, it=intento + 1)
                    return dict(out, estado="omitida")
                S.finales.add(clave_final)
                links = page.evaluate("() => [...document.querySelectorAll('a[href]')].map(a => a.href)")
                for h in hosts:  # detección de overlays
                    for firma, prov in config.FIRMAS_OVERLAY.items():
                        if h.endswith(firma):
                            S.overlay = prov
                vigilante = Vigilante()
                vigilante.iniciar(final)
                contexto = Contexto(page, vigilante, interaccion=not getattr(self.a, "sin_interaccion", False),
                                     listas=getattr(self.a, "listas_cargadas", None))
                try:
                    res, errores = consolidacion.analizar_pagina(page, self.matriz, self.axe_js, self.axe_es, S.capt, contexto)
                finally:
                    vigilante.detener()
                if vigilante.saltar:
                    S.parciales.append((final, vigilante.razon))
                    self.repo.incidencia(S, final, "analisis_parcial", vigilante.razon)
                for msg in errores:
                    S.errores_analisis += 1
                    self.repo.incidencia(S, final, "analisis", msg)
                ms = int((time.time() - t0) * 1000)
                pid = self.repo.guardar_pagina(S, url, final, origen, capa, prof, "completada", None, codigo, ms, intento + 1, res)
                S.paginas.append(PaginaEvaluada(final, res, contexto.huella or {}, pid))
                infr = sum(r.resultado == "infraccion" for r in res.values())
                log.info(f"  ✔ {final} · HTTP {codigo} · {ms / 1000:.1f} s · criterios con infracción: {infr} · enlaces: {len(links)}")
                return dict(out, estado="completada", links=links)
            finally:
                ctx.close()
        registrar("error", motivo, codigo, it=config.REINTENTOS + 1)
        log.warning(f"  ✘ {url}: {motivo}")
        return dict(out, estado="error")

    # ------------------------------------------------------------------ descubrimiento de enlaces
    def registrar_derivado(self, S, url, capa):
        h = host(url)
        if capa > self.a.max_subdominios:
            log.info(f"  subdominio descartado (capa {capa} > máximo): {h}")
        elif h not in S.hosts_der:
            S.hosts_der.add(h)
            S.derivados.append((normalizar(url), capa))

    def descubrir(self, S, links, prof, capa, cola=None):
        for l in links:
            n = normalizar(l)
            if not url_valida(n) or n.lower().split("?")[0].endswith(config.EXT_EXCLUIDAS):
                continue
            c = clasificar(host(n), S.principales, S.base)
            if c == "principal" and cola is not None and n not in S.vistos:
                S.vistos.add(n)
                patron = patron_url(n)
                if S.patrones[patron] >= self.a.max_por_patron:  # mismo tipo de página ya evaluado o en cola
                    S.filtrados += 1
                    continue
                S.patrones[patron] += 1
                cola.append((n, prof + 1))
            elif c == "derivado":
                self.registrar_derivado(S, n, capa + 1)

    # ------------------------------------------------------------------ criterios que comparan páginas
    def comparar_paginas(self, S):
        """Ejecuta los módulos de fase «sitio» (TR-28, 41, 42, 43) y completa los resultados de cada página, también en la base de datos."""
        if not S.paginas:
            return
        try:
            cambios, errores = modulos.ejecutar_sitio(S.paginas, listas_mod.de_sitio(S.url, getattr(self.a, "listas_cargadas", None)))
        except Exception as e:  # el sitio sigue con esos criterios sin evaluar
            msg = str(e).splitlines()[0][:200] if str(e) else type(e).__name__
            log.warning(f"  comparación entre páginas falló: {msg}")
            S.errores_analisis += 1
            self.repo.incidencia(S, S.url, "analisis", f"comparación entre páginas: {msg}")
            return
        for msg in errores:
            S.errores_analisis += 1
            self.repo.incidencia(S, S.url, "analisis", msg)
        for tr, por_url in cambios.items():
            for p in S.paginas:
                salida = por_url.get(p.url)
                if salida is None:
                    continue
                r = p.res[tr]
                r.poner(salida[0], "modulo_propio")
                r.hallazgos = list(salida[1])
                if len(salida) > 2 and salida[2] and r.resultado in ("infraccion", "sin_infraccion"):
                    r.sujeto = True
                if p.pid is not None:
                    self.repo.actualizar_criterio(p.pid, tr, r)

    # ------------------------------------------------------------------ un sitio
    def evaluar_sitio(self, nombre, url):
        url = normalizar(url)
        base = sin_www(host(url))
        capt = None
        if self.a.imagenes:
            prefijo = "".join(c if c.isalnum() else "_" for c in base) + "_" + self.fecha
            capt = Capturador(self.a.salida, f"{self.dir_rel}/capturas", prefijo)
        S = Sitio(nombre=nombre, url=url, base=base, principales={host(url)}, vistos={url}, patrones=Counter([patron_url(url)]),
                  carpeta=str(self.a.salida), capt=capt)
        S.sid = self.repo.crear_sitio(nombre, base)
        log.info(f"▶ {nombre} ({url})")
        regla_inicio = self.reglas(urlparse(url).netloc, urlparse(url).scheme, S.base)
        S.robots_detalle = regla_inicio.detalle
        if regla_inicio.modo == "restrictivo":
            S.modo = "restrictivo"
            log.warning("  modo restrictivo: solo se evalúa la página de inicio")
        limite = 1 if S.modo == "restrictivo" else self.a.max_paginas
        cola, intentos, fatal = deque([(url, 0)]), 0, False
        while cola and len(S.paginas) < limite and intentos < 2 * self.a.max_paginas and not fatal:
            u, prof = cola.popleft()
            intentos += 1
            r = self.procesar(S, u, 1, "principal", prof, inicial=(prof == 0 and u == url))
            fatal = r["fatal"]
            if r["estado"] == "completada":
                self.descubrir(S, r["links"], prof, 1, cola if S.modo == "normal" else None)
        i = 0
        while S.modo == "normal" and not fatal and i < len(S.derivados):  # subdominios derivados, de a uno
            u, capa = S.derivados[i]
            i += 1
            r = self.procesar(S, u, capa, "subdominio_derivado", 0)
            fatal = r["fatal"]
            if r["estado"] == "completada":
                S.derivados_evaluados += 1
                self.descubrir(S, r["links"], 0, capa)
        if S.filtrados:
            log.info(f"  enlaces no visitados por repetir un patrón de dirección: {S.filtrados}")
        self.comparar_paginas(S)  # criterios que se resuelven con todas las páginas del sitio ya recorridas
        puntuacion.cerrar_sitio(S, self.matriz)
        if S.n_ok == 0:
            S.motivo = S.omitidas[0][1] if S.omitidas else "página de inicio inaccesible"
            S.detalle_inicio = f"robots.txt: {S.robots_detalle}. Página de inicio: {S.motivo}."
        self.repo.actualizar_sitio(S)
        if S.puntaje is not None:
            log.info(f"■ {nombre}: puntaje {S.puntaje:.1f} · esfuerzo {S.esfuerzo:.1f} · {S.estrellas:g}★ · {S.n_ok} páginas")
        else:
            log.warning(f"■ {nombre}: {S.estado} ({S.motivo})")
        return S
