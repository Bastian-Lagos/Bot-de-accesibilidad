#!/usr/bin/env python3
"""Bot de evaluación de accesibilidad web gubernamental — demo v0.1.

Uso:  python bot.py evaluar https://www.sii.cl/ --max-paginas 5
      python bot.py evaluar --lista lista_sitios.csv
      python bot.py evaluar            (sin sitios: evalúa los 10 sitios por defecto)
"""
import argparse
import csv
import json
import logging
import re
import sys
import time
from collections import Counter, deque
from datetime import datetime
from pathlib import Path
from urllib.parse import urldefrag, urlparse
from urllib.robotparser import RobotFileParser

import evaluador
import init_bd
import setup_entorno

VERSION = "0.1-demo"
# Opcional: URL del repositorio o correo. Solo se agrega al agente de usuario para que los administradores
# de los sitios evaluados puedan identificar y contactar al responsable del tráfico. Puede dejarse vacío.
CONTACTO = ""
UA = f"BotAccesibilidadGov/{VERSION}" + (f" (+{CONTACTO})" if CONTACTO else "")
AQUI = Path(__file__).parent
EXT_EXCLUIDAS = (".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".zip")
RETARDO_MIN, TOPE_ESPERA, TIMEOUT_NAV, REINTENTOS, UMBRAL_BLOQUEOS = 2.0, 300, 30_000, 2, 3
FIRMAS_OVERLAY = {"userway.org": "UserWay", "acsbapp.com": "accessiBe", "accessibe.com": "accessiBe",
                  "audioeye.com": "AudioEye", "equalweb.com": "EqualWeb", "reciteme.com": "Recite Me"}

SITIOS_POR_DEFECTO = [  # se evalúan si el comando no indica sitios ni --lista
    ("ChileAtiende", "https://www.chileatiende.gob.cl/"),
    ("FONASA", "https://www.fonasa.gob.cl/"),
    ("Servicio de Impuestos Internos (SII)", "https://www.sii.cl/"),
    ("Servicio Electoral (SERVEL)", "https://www.servel.cl/"),
    ("SENADIS", "https://www.senadis.gob.cl/"),
    ("JUNAEB", "https://www.junaeb.cl/"),
    ("Registro Civil", "https://www.registrocivil.cl/"),
    ("Dirección del Trabajo", "https://www.dt.gob.cl/"),
    ("CONAF", "https://www.conaf.cl/"),
    ("SERNAC", "https://www.sernac.cl/"),
]


class ErrorParametro(Exception):
    pass


# ------------------------------------------------------------------ utilidades de URL
def host(u):
    return (urlparse(u).hostname or "").lower()


def sin_www(h):
    return h[4:] if h.startswith("www.") else h


def normalizar(u):
    p = urlparse(urldefrag(u)[0])
    return p._replace(scheme=p.scheme.lower(), netloc=p.netloc.lower()).geturl()


def clasificar(h, principales, base):
    """Clasifica un host como principal, derivado (subdominio del dominio base) o externo."""
    if sin_www(h) in {sin_www(p) for p in principales}:
        return "principal"
    return "derivado" if h.endswith("." + base) else "externo"


def patron_url(u):
    """Plantilla de una dirección: reemplaza los segmentos variables (números, identificadores, textos con
    dígitos o slugs largos de artículos) por {v} y conserva solo los nombres de los parámetros de consulta.
    Dos direcciones con la misma plantilla se consideran del mismo tipo de página."""
    p = urlparse(u)
    segs = []
    for seg in (x for x in p.path.split("/") if x):
        palabras = [w for w in re.split(r"[-_]", seg) if w]
        variable = (re.fullmatch(r"[0-9a-fA-F-]{8,}", seg) or re.search(r"\d", seg) or len(palabras) >= 4)
        segs.append("{v}" if variable else seg.lower())
    consulta = "&".join(sorted({q.split("=")[0] for q in p.query.split("&") if q}))
    return "/" + "/".join(segs) + ("?" + consulta if consulta else "")


def url_valida(u):
    p = urlparse(u)
    return p.scheme in ("http", "https") and bool(p.hostname)


# ------------------------------------------------------------------ robots.txt
class ReglasRobots:
    """Interpreta un robots.txt. texto=None significa sin restricciones (o modo restrictivo, que se maneja aparte)."""

    def __init__(self, texto, modo, detalle):
        self.rp, self.delay, self.modo, self.detalle = RobotFileParser(), None, modo, detalle
        if texto is None:
            self.rp.allow_all = True
        else:
            self.rp.parse(texto.splitlines())
            self.rp.modified()
            self.delay = self.rp.crawl_delay(UA)

    def permite(self, url):
        return self.rp.can_fetch(UA, url)


# ------------------------------------------------------------------ entradas
def leer_lista(ruta, log):
    p = Path(ruta)
    if not p.is_file():
        raise ErrorParametro(f"--lista: el archivo no existe: {ruta}")
    if p.suffix.lower() not in (".csv", ".txt"):
        raise ErrorParametro("--lista: formato no admitido (se espera .csv o .txt)")
    entradas = []
    if p.suffix.lower() == ".csv":
        for i, f in enumerate(csv.DictReader(open(p, encoding="utf-8-sig")), start=2):
            entradas.append((i, (f.get("url") or "").strip(), (f.get("nombre") or "").strip()))
    else:
        for i, l in enumerate(p.read_text(encoding="utf-8").splitlines(), start=1):
            if l.strip() and not l.strip().startswith("#"):
                entradas.append((i, l.strip(), ""))
    sitios = []
    for i, u, n in entradas:
        if url_valida(u):
            sitios.append((n, u))
        else:
            log.warning(f"{p.name}, línea {i}: dirección inválida ({u!r}); se omite")
    return sitios


def construir_sitios(a, log):
    sitios = [("", u) for u in a.urls]
    for u in a.urls:
        if not url_valida(u):
            raise ErrorParametro(f"Dirección inválida: {u!r} (debe ser absoluta, con http o https)")
    if a.lista:
        sitios += leer_lista(a.lista, log)
    if not a.urls and not a.lista:
        log.info("No se indicaron sitios: se evalúan los 10 sitios por defecto")
        sitios = list(SITIOS_POR_DEFECTO)
    vistos, out = set(), []
    for n, u in sitios:
        k = normalizar(u)
        if k not in vistos:
            vistos.add(k)
            out.append((n or sin_www(host(u)), u))
    if not out:
        raise ErrorParametro("Debe indicar al menos una dirección válida o --lista")
    for campo in ("max_paginas", "max_subdominios", "max_por_patron"):
        if getattr(a, campo) < 1:
            raise ErrorParametro(f"--{campo.replace('_', '-')} debe ser un entero positivo")
    return out


def elegir_imagenes(a):
    """True si se incluirán capturas de pantalla (--imagenes si|no; si se omite, se pregunta al iniciar)."""
    if a.imagenes:
        return a.imagenes == "si"
    if not sys.stdin.isatty():
        return False
    try:
        r = input("¿Incluir capturas de pantalla de los elementos con infracción (1 por criterio y sitio)?\n"
                  "Aumenta el tamaño de la salida [s/N]: ")
    except (EOFError, KeyboardInterrupt):
        return False
    return r.strip().lower() in ("s", "si", "sí", "y", "yes")


def elegir_reportes(a):
    """Pregunta qué reportes generar (o usa --reportes). Sin terminal interactivo se generan ambos."""
    if a.reportes:
        return a.reportes
    if not sys.stdin.isatty():
        return "ambos"
    print("\n¿Qué reportes desea generar?\n  1) Un solo reporte unificado con los resultados de todos los sitios"
          "\n  2) Un reporte individual por cada sitio\n  3) Ambos")
    opciones = {"1": "unificado", "2": "individual", "3": "ambos"}
    while True:
        try:
            r = input("Opción [3]: ").strip().lower() or "3"
        except (EOFError, KeyboardInterrupt):
            return "ambos"
        r = opciones.get(r, r)
        if r in ("unificado", "individual", "ambos"):
            return r
        print("Opción no válida. Escriba 1, 2 o 3.")


def confirmar_redireccion(destino):
    """Exige escribir CONTINUAR para evaluar otro dominio; sin terminal interactivo se cancela."""
    if not sys.stdin.isatty():
        return False
    return input(f"⚠ La dirección inicial redirige a otro dominio: {destino}\n  Escriba CONTINUAR para evaluarlo: ").strip() == "CONTINUAR"


# ------------------------------------------------------------------ el bot
class Bot:
    def __init__(self, a, matriz, hash_matriz, axe_js, axe_es, log):
        self.a, self.matriz, self.axe_js, self.axe_es, self.log = a, matriz, axe_js, axe_es, log
        self.fecha = ""
        self.salida = Path(a.salida)
        self.db = init_bd.inicializar(self.salida / "resultados.sqlite")
        self.hash_matriz, self.robots, self.ultimo = hash_matriz, {}, {}

    # --- persistencia
    def iniciar_ejecucion(self, sitios):
        self.inicio = datetime.now()
        params = json.dumps({"sitios": [u for _, u in sitios], "max_paginas": self.a.max_paginas,
                             "max_subdominios": self.a.max_subdominios, "max_por_patron": self.a.max_por_patron, "imagenes": bool(self.a.imagenes), "salida": str(self.salida)})
        cur = self.db.execute("INSERT INTO ejecucion(fecha_inicio,estado,version_bot,version_axe,parametros,hash_matriz) "
                              "VALUES(?,?,?,?,?,?)", (self.inicio.isoformat(), "en_curso", VERSION, "4.10.2", params, self.hash_matriz))
        self.db.commit()
        self.eid = cur.lastrowid

    def cerrar_ejecucion(self, estado):
        self.db.execute("UPDATE ejecucion SET estado=?, fecha_termino=? WHERE id=?", (estado, datetime.now().isoformat(), self.eid))
        self.db.commit()

    def guardar_pagina(self, S, url, final, origen, capa, prof, estado, motivo, codigo, ms, intentos, res=None):
        with self.db:  # transacción atómica
            pid = self.db.execute(
                "INSERT INTO pagina(sitio_ejecucion_id,url_solicitada,url_final,origen,capa,profundidad,estado,motivo,codigo_http,duracion_ms,intentos) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?)", (S["sid"], url, final, origen, capa, prof, estado, motivo, codigo, ms, intentos)).lastrowid
            for tr, r in (res or {}).items():
                rid = self.db.execute("INSERT INTO resultado_criterio(pagina_id,tr_id,resultado,sujeto_revision,n_elementos,fuente_deteccion) "
                                      "VALUES(?,?,?,?,?,?)", (pid, tr, r["resultado"], int(r["sujeto"]), len(r["hallazgos"]), r["fuente"])).lastrowid
                for h in r["hallazgos"]:
                    self.db.execute("INSERT INTO hallazgo(resultado_criterio_id,tipo,regla,descripcion,impacto,selector,fragmento_html,ayuda_url,como_corregir,captura) "
                                    "VALUES(?,?,?,?,?,?,?,?,?,?)", (rid, h["tipo"], h["regla"], h["descripcion"], h["impacto"], h["selector"],
                                                                     h["fragmento"], h.get("ayuda_url"), h.get("como_corregir"), h.get("captura")))

    # --- límite de tasa
    def esperar(self, base, delay):
        falta = delay - (time.time() - self.ultimo.get(base, 0))
        if falta > 0:
            time.sleep(falta)
        self.ultimo[base] = time.time()

    def leer_robots(self, netloc, esquema, clave):
        """Obtiene robots.txt con el mismo navegador del recorrido (misma identificación y certificados).
        4xx = sin restricciones; 429, 5xx o falla de red (tras reintentos) = modo restrictivo.
        Devuelve (texto o None, modo, detalle)."""
        detalle = "sin respuesta"
        for intento in range(REINTENTOS + 1):
            self.esperar(clave, RETARDO_MIN)
            ctx = self.browser.new_context(user_agent=UA, accept_downloads=False)
            try:
                resp = ctx.new_page().goto(f"{esquema}://{netloc}/robots.txt", wait_until="domcontentloaded", timeout=TIMEOUT_NAV)
                c = resp.status
                if c == 200:
                    if "html" in resp.headers.get("content-type", ""):
                        return None, "normal", "la respuesta no es un robots.txt válido (HTML): sin restricciones"
                    return resp.text(), "normal", "leído correctamente"
                if c != 429 and c < 500:
                    return None, "normal", f"respuesta HTTP {c}: se considera sin restricciones"
                detalle = f"respuesta HTTP {c}"
            except Exception as e:
                detalle = str(e).splitlines()[0][:120]
                if "ERR_NAME_NOT_RESOLVED" in detalle:
                    break
            finally:
                ctx.close()
            time.sleep(RETARDO_MIN * 2 ** intento)
        return None, "restrictivo", detalle

    def reglas(self, netloc, esquema="https", clave=""):
        if netloc not in self.robots:
            texto, modo, detalle = self.leer_robots(netloc, esquema, clave or netloc)
            self.robots[netloc] = ReglasRobots(texto, modo, detalle)
            if modo == "restrictivo":
                self.log.warning(f"  robots.txt de {netloc}: {detalle}; modo restrictivo")
            else:
                self.log.info(f"  robots.txt de {netloc}: {detalle}")
        return self.robots[netloc]

    def filtrar(self, route, rq, S):
        """Bloquea navegaciones del documento principal hacia dominios externos."""
        if rq.is_navigation_request() and rq.resource_type == "document" and rq.frame.parent_frame is None:
            h = host(rq.url)
            if clasificar(h, S["principales"], S["base"]) == "externo":
                S["_ext"] = h
                return route.abort()
        route.continue_()

    # --- una página
    def procesar(self, S, url, capa, origen, prof, inicial=False):
        reg = self.reglas(urlparse(url).netloc, urlparse(url).scheme, S["base"])
        out = {"estado": "error", "links": [], "fatal": False}
        reg_ = lambda est, mot, cod=None, fin=None, ms=None, it=0, res=None: (  # noqa: E731
            self.guardar_pagina(S, url, fin, origen, capa, prof, est, mot, cod, ms, it, res),
            S["omitidas"].append((url, mot)) if est in ("omitida", "error") else None)
        if not reg.permite(url):
            reg_("omitida", "robots.txt")
            self.log.info(f"  omitida (robots.txt): {url}")
            return dict(out, estado="omitida")
        delay, t0, motivo, codigo = max(RETARDO_MIN, reg.delay or 0), time.time(), "error desconocido", None
        for intento in range(REINTENTOS + 1):
            self.esperar(S["base"], delay)
            ctx = self.browser.new_context(user_agent=UA, viewport={"width": 1280, "height": 720}, accept_downloads=False)
            hosts, S["_ext"] = set(), None
            try:
                ctx.route("**/*", lambda route, rq: self.filtrar(route, rq, S))
                page = ctx.new_page()
                page.on("request", lambda rq: hosts.add(host(rq.url)))
                page.on("dialog", lambda d: d.dismiss())
                try:
                    resp = page.goto(url, wait_until="load", timeout=TIMEOUT_NAV)
                    try:
                        page.wait_for_load_state("networkidle", timeout=8000)
                    except Exception:
                        pass
                except Exception as e:
                    if S["_ext"]:  # redirección a otro dominio
                        if inicial and confirmar_redireccion(S["_ext"]):
                            S["base"], S["principales"] = sin_www(S["_ext"]), {S["_ext"]}
                            continue
                        mot = "redirección inicial a otro dominio" if inicial else "redirección externa"
                        reg_("omitida", mot, it=intento + 1)
                        return dict(out, estado="omitida", fatal=inicial)
                    if "Download is starting" in str(e):  # documento descargable: no es una página
                        reg_("omitida", "descarga de archivo (no es una página HTML)", it=intento + 1)
                        return dict(out, estado="omitida")
                    motivo = str(e).splitlines()[0][:150]
                    self.log.warning(f"  intento {intento + 1}: {motivo}")
                    if "ERR_NAME_NOT_RESOLVED" in motivo:  # el dominio no existe: reintentar no sirve
                        break
                    continue
                codigo = resp.status if resp else None
                if codigo in (429, 503):  # espera creciente
                    ra = resp.headers.get("retry-after", "")
                    espera = max(float(ra) if ra.isdigit() else 0, delay * 2 ** intento)
                    motivo = f"HTTP {codigo}"
                    if espera > TOPE_ESPERA:
                        out["fatal"], S["parcial"] = True, True
                        break
                    self.log.warning(f"  {motivo}; espera {espera:.0f} s")
                    time.sleep(espera)
                    continue
                if codigo in (401, 403):  # no se elude ningún bloqueo
                    S["bloqueos"] += 1
                    reg_("omitida", f"requiere autenticación o bloqueo (HTTP {codigo})", codigo, it=intento + 1)
                    if S["bloqueos"] >= UMBRAL_BLOQUEOS:
                        S["parcial"], out["fatal"] = True, True
                    return dict(out, estado="omitida")
                if codigo and codigo >= 500 and intento < REINTENTOS:
                    motivo = f"HTTP {codigo}"
                    continue
                if codigo and codigo >= 400:
                    motivo = f"HTTP {codigo}"
                    break
                if "html" not in (resp.headers.get("content-type", "") if resp else ""):
                    reg_("omitida", "contenido no HTML", codigo, it=intento + 1)
                    return dict(out, estado="omitida")
                S["bloqueos"] = 0
                final = normalizar(page.url)
                cls = clasificar(host(final), S["principales"], S["base"])
                if cls == "derivado" and inicial:
                    S["principales"].add(host(final))
                elif cls == "derivado" and origen == "principal" and host(final) != host(url):
                    self.registrar_derivado(S, final, capa + 1)
                    reg_("omitida", "derivada a subdominio", codigo, final, it=intento + 1)
                    return dict(out, estado="omitida")
                clave_final = host(final) + urlparse(final).path  # la consulta no distingue páginas
                if clave_final in S["finales"]:
                    reg_("omitida", "duplicada (misma dirección final)", codigo, final, it=intento + 1)
                    return dict(out, estado="omitida")
                S["finales"].add(clave_final)
                links = page.evaluate("() => [...document.querySelectorAll('a[href]')].map(a => a.href)")
                for h in hosts:  # detección de overlays
                    for firma, prov in FIRMAS_OVERLAY.items():
                        if h.endswith(firma):
                            S["overlay"] = prov
                res = evaluador.analizar_pagina(page, self.matriz, self.axe_js, self.axe_es, S["capt"])
                ms = int((time.time() - t0) * 1000)
                self.guardar_pagina(S, url, final, origen, capa, prof, "completada", None, codigo, ms, intento + 1, res)
                S["paginas"].append({"url": final, "res": res})
                infr = sum(r["resultado"] == "infraccion" for r in res.values())
                self.log.info(f"  ✔ {final} · HTTP {codigo} · {ms / 1000:.1f} s · criterios con infracción: {infr} · enlaces: {len(links)}")
                return dict(out, estado="completada", links=links)
            finally:
                ctx.close()
        reg_("error", motivo, codigo, it=REINTENTOS + 1)
        self.log.warning(f"  ✘ {url}: {motivo}")
        return dict(out, estado="error")

    def registrar_derivado(self, S, url, capa):
        h = host(url)
        if capa > self.a.max_subdominios:
            self.log.info(f"  subdominio descartado (capa {capa} > máximo): {h}")
        elif h not in S["hosts_der"]:
            S["hosts_der"].add(h)
            S["derivados"].append((normalizar(url), capa))

    def descubrir(self, S, links, prof, capa, cola=None):
        for l in links:
            n = normalizar(l)
            if not url_valida(n) or n.lower().split("?")[0].endswith(EXT_EXCLUIDAS):
                continue
            c = clasificar(host(n), S["principales"], S["base"])
            if c == "principal" and cola is not None and n not in S["vistos"]:
                S["vistos"].add(n)
                patron = patron_url(n)
                if S["patrones"][patron] >= self.a.max_por_patron:  # mismo tipo de página ya evaluado o en cola
                    S["filtrados"] += 1
                    continue
                S["patrones"][patron] += 1
                cola.append((n, prof + 1))
            elif c == "derivado":
                self.registrar_derivado(S, n, capa + 1)

    # --- un sitio
    def evaluar_sitio(self, nombre, url):
        url = normalizar(url)
        S = {"nombre": nombre, "url": url, "base": sin_www(host(url)), "principales": {host(url)}, "modo": "normal",
             "paginas": [], "omitidas": [], "derivados": [], "hosts_der": set(), "finales": set(), "vistos": {url},
             "bloqueos": 0, "parcial": False, "patrones": Counter([patron_url(url)]), "filtrados": 0, "carpeta": str(self.salida),
             "capt": evaluador.Capturador(self.salida / "capturas", "".join(c if c.isalnum() else "_" for c in sin_www(host(url))) + "_" + self.fecha) if self.a.imagenes else None, "overlay": None, "motivo": None}
        S["sid"] = self.db.execute("INSERT INTO sitio_ejecucion(ejecucion_id,nombre,dominio_base,estado,modo) VALUES(?,?,?,?,?)",
                                   (self.eid, nombre, S["base"], "en_proceso", "normal")).lastrowid
        self.log.info(f"▶ {nombre} ({url})")
        if self.reglas(urlparse(url).netloc, urlparse(url).scheme, S["base"]).modo == "restrictivo":
            S["modo"] = "restrictivo"
            self.log.warning("  modo restrictivo: solo se evalúa la página de inicio")
        limite = 1 if S["modo"] == "restrictivo" else self.a.max_paginas
        cola, intentos, fatal = deque([(url, 0)]), 0, False
        while cola and len(S["paginas"]) < limite and intentos < 2 * self.a.max_paginas and not fatal:
            u, prof = cola.popleft()
            intentos += 1
            r = self.procesar(S, u, 1, "principal", prof, inicial=(prof == 0 and u == url))
            fatal = r["fatal"]
            if r["estado"] == "completada" and S["modo"] == "normal":
                self.descubrir(S, r["links"], prof, 1, cola)
            elif r["estado"] == "completada":
                self.descubrir(S, r["links"], prof, 1)
        i = 0
        while S["modo"] == "normal" and not fatal and i < len(S["derivados"]):  # subdominios derivados, de a uno
            u, capa = S["derivados"][i]
            i += 1
            r = self.procesar(S, u, capa, "subdominio_derivado", 0)
            fatal = r["fatal"]
            if r["estado"] == "completada":
                self.descubrir(S, r["links"], 0, capa)
        if S["filtrados"]:
            self.log.info(f"  enlaces no visitados por repetir un patrón de dirección: {S['filtrados']}")
        # --- puntuación y cierre
        S["n_ok"] = len(S["paginas"])
        S["info"], S["puntaje"], S["esfuerzo"], S["excluidos"] = evaluador.agregar_sitio(S["paginas"], self.matriz)
        S["estrellas"] = evaluador.estrellas(S["puntaje"])
        S["estado"] = "no_evaluable" if S["n_ok"] == 0 else ("parcial" if S["parcial"] else "evaluado")
        if S["n_ok"] == 0:
            S["motivo"] = S["omitidas"][0][1] if S["omitidas"] else "página de inicio inaccesible"
        con_fallos = [(t, i_["fallos"]) for t, i_ in S["info"].items() if i_["fallos"]]
        S["mas_repetido"] = max(con_fallos, key=lambda x: x[1])[0] if con_fallos else "-"
        graves = [m for m in self.matriz if S["info"][m["id"]]["paginas_infr"]]
        S["mas_grave"] = max(graves, key=lambda m: m["puntaje"])["id"] if graves else "-"
        self.db.execute("UPDATE sitio_ejecucion SET estado=?,modo=?,motivo=?,paginas_completadas=?,puntaje=?,esfuerzo=?,"
                        "overlay_detectado=?,proveedor_overlay=? WHERE id=?",
                        (S["estado"], S["modo"], S["motivo"], S["n_ok"], S["puntaje"], S["esfuerzo"], int(bool(S["overlay"])), S["overlay"], S["sid"]))
        self.db.commit()
        if S["puntaje"] is not None:
            self.log.info(f"■ {nombre}: puntaje {S['puntaje']:.1f} · esfuerzo {S['esfuerzo']:.1f} · {S['estrellas']}★ · {S['n_ok']} páginas")
        else:
            self.log.warning(f"■ {nombre}: {S['estado']} ({S['motivo']})")
        return S


# ------------------------------------------------------------------ comando evaluar
def comando_evaluar(a):
    sal = Path(a.salida)
    try:
        sal.mkdir(parents=True, exist_ok=True)
        (sal / ".permiso").write_text("ok")
        (sal / ".permiso").unlink()
    except OSError as e:
        raise ErrorParametro(f"--salida no escribible: {e}")
    fecha = datetime.now().strftime("%Y%m%d_%H%M%S")
    log = logging.getLogger("bot")
    log.setLevel(logging.INFO)
    log.handlers.clear()
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    fh = logging.FileHandler(sal / f"registro_{fecha}.log", encoding="utf-8")
    fh.setFormatter(fmt)
    ch = logging.StreamHandler()
    ch.setFormatter(logging.Formatter("%(message)s"))
    log.addHandler(fh)
    log.addHandler(ch)

    sitios = construir_sitios(a, log)
    a.imagenes = elegir_imagenes(a)
    if not setup_entorno.asegurar_entorno(log.info):  # instala lo que falte
        return 1
    try:
        matriz, hash_m = evaluador.cargar_matriz(AQUI / "matriz_trazabilidad.csv")
        evaluador.verificar_axe(AQUI / "axe.min.js")
    except (ValueError, OSError) as e:
        log.error(str(e))
        return 1
    axe_js = (AQUI / "axe.min.js").read_text(encoding="utf-8")
    axe_es = json.loads((AQUI / "axe_es.json").read_text(encoding="utf-8"))
    try:
        from playwright.sync_api import sync_playwright
        pw = sync_playwright().start()
        browser = pw.chromium.launch(headless=True)
    except Exception as e:
        log.error(f"No se pudo iniciar el navegador ({e}). Ejecute: playwright install chromium")
        return 1

    log.info(f"Bot de accesibilidad {VERSION} · {len(sitios)} sitio(s) · máx. páginas={a.max_paginas} · "
             f"máx. capas de subdominios={a.max_subdominios} · salida={sal}")
    bot = Bot(a, matriz, hash_m, axe_js, axe_es, log)
    bot.fecha = fecha
    bot.browser = browser
    bot.iniciar_ejecucion(sitios)
    resultados, codigo = [], 0
    try:
        for nombre, url in sitios:
            try:
                resultados.append(bot.evaluar_sitio(nombre, url))
            except KeyboardInterrupt:
                raise
            except Exception as e:  # un sitio con falla no detiene la ejecución
                log.error(f"Error inesperado en {nombre}: {e}")
                codigo = 1
        bot.cerrar_ejecucion("completada")
    except KeyboardInterrupt:
        bot.cerrar_ejecucion("interrumpida")
        log.warning("Ejecución interrumpida por el usuario")
        return 130
    finally:
        browser.close()
        pw.stop()

    tipo = elegir_reportes(a)
    import reporte
    rutas = []
    try:
        if tipo in ("individual", "ambos"):
            for S in resultados:
                nombre_pdf = f"reporte_{''.join(c if c.isalnum() else '_' for c in S['base'])}_{fecha}.pdf"
                r = reporte.ruta_unica(sal, nombre_pdf)
                reporte.reporte_sitio(r, S, matriz, VERSION, fecha)
                rutas.append(r)
        if tipo in ("unificado", "ambos"):
            r = reporte.ruta_unica(sal, f"reporte_unificado_{fecha}.pdf")
            reporte.reporte_unificado(r, resultados, matriz, VERSION, fecha)
            rutas.append(r)
    except Exception as e:
        log.error(f"Falla al generar reportes: {e}")
        codigo = 1
    log.info("— Resumen —")
    log.info(f"Sitios: {len(resultados)} · páginas evaluadas: {sum(S['n_ok'] for S in resultados)} · "
             f"duración: {(datetime.now() - bot.inicio).total_seconds():.0f} s")
    for r in rutas:
        log.info(f"Reporte: {r}")
    log.info(f"Base de datos: {sal / 'resultados.sqlite'}")
    return codigo


def main(argv=None):
    ap = argparse.ArgumentParser(prog="bot", description="Bot de evaluación de accesibilidad web gubernamental (demo)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    ev = sub.add_parser("evaluar", help="evalúa uno o más sitios")
    ev.add_argument("urls", nargs="*", help="direcciones iniciales (http/https)")
    ev.add_argument("--lista", help="archivo CSV (url,nombre) o TXT con los sitios")
    ev.add_argument("--max-paginas", type=int, default=10)
    ev.add_argument("--max-subdominios", type=int, default=4)
    ev.add_argument("--max-por-patron", type=int, default=1,
                    help="páginas a evaluar por cada tipo de dirección (p. ej. /articulos/{v}); por defecto 1")
    ev.add_argument("--reportes", choices=["unificado", "individual", "ambos"],
                    help="tipo de reporte a generar; si se omite, se pregunta al finalizar")
    ev.add_argument("--imagenes", choices=["si", "no"],
                    help="incluir capturas de pantalla de las infracciones (1 por criterio y sitio); si se omite, se pregunta al iniciar")
    ev.add_argument("--salida", default="salida")
    a = ap.parse_args(argv)  # argparse devuelve código 2 ante parámetros inválidos
    try:
        return comando_evaluar(a)
    except ErrorParametro as e:
        print(f"Error de parámetros: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
