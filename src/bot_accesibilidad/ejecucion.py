"""Caso de uso "evaluar": orquesta el entorno, la base de datos, el recorrido, los reportes y las métricas."""
import json
import logging
import threading
import time
from datetime import datetime
from pathlib import Path

from bot_accesibilidad.analisis import listas as listas_mod
from bot_accesibilidad import config, entradas
from bot_accesibilidad.analisis import modulos as modulos_mod
from bot_accesibilidad.progreso import Progreso, ProgresoNulo
from bot_accesibilidad.rastreo import lanzador, paralelo as paralelo_mod
from bot_accesibilidad.reportes.formato import fecha_legible
from bot_accesibilidad.analisis import matriz as matriz_mod
from bot_accesibilidad.db import conexion, metricas
from bot_accesibilidad.db.repositorio import Repositorio
from bot_accesibilidad.entorno import preferencias, verificador
from bot_accesibilidad.logs import configuracion as logs
from bot_accesibilidad.rastreo.navegador import Rastreador
from bot_accesibilidad.rastreo.ritmo import LimitadorRitmo

log = logging.getLogger(__name__)


def _validar_salida(salida):
    try:
        salida.mkdir(parents=True, exist_ok=True)
        (salida / ".permiso").write_text("ok")
        (salida / ".permiso").unlink()
    except OSError as e:
        raise entradas.ErrorParametro(f"--salida no escribible: {e}")


def _generar_reportes(tipo, sitios, matriz, dir_rep, fecha):
    from bot_accesibilidad.reportes.componentes import ruta_unica
    from bot_accesibilidad.reportes.pdf_sitio import reporte_sitio
    from bot_accesibilidad.reportes.pdf_unificado import reporte_unificado
    dir_rep.mkdir(parents=True, exist_ok=True)
    rutas = []
    if tipo in ("individual", "ambos"):
        for S in sitios:
            r = ruta_unica(dir_rep, f"reporte_{''.join(c if c.isalnum() else '_' for c in S.base)}_{fecha}.pdf")
            reporte_sitio(r, S, matriz, config.VERSION, fecha)
            rutas.append(r)
    if tipo in ("unificado", "ambos"):
        r = ruta_unica(dir_rep, f"reporte_unificado_{fecha}.pdf")
        reporte_unificado(r, sitios, matriz, config.VERSION, fecha)
        rutas.append(r)
    return rutas


def _vigilar_cuelgues(rastreadores, detener):
    """Avisa si una página lleva mucho tiempo sin avanzar (p. ej. el navegador no responde): el bot no puede forzar el cierre, pero la persona sí."""
    avisadas = set()
    while not detener.wait(15):
        for r in list(rastreadores):
            actual = r.pagina_actual
            if actual and time.time() - actual[1] > config.TIEMPO_SIN_RESPUESTA and actual not in avisadas:
                avisadas.add(actual)
                log.warning(f"La página {actual[0]} lleva más de {config.TIEMPO_SIN_RESPUESTA // 60} minutos sin avanzar; si el navegador no responde, "
                            "interrumpa con Ctrl+C: lo ya evaluado queda en la base de datos.")


def ejecutar(a, ui):
    """Devuelve el código de salida: 0 correcto, 1 error de ejecución, 130 interrupción."""
    salida = Path(a.salida)
    _validar_salida(salida)
    a.salida = salida
    inicio = datetime.now()
    fecha = inicio.strftime("%Y%m%d_%H%M%S")
    barra = Progreso() if Progreso.disponible() and not getattr(a, "sin_barra", False) else ProgresoNulo()
    ui.progreso = barra
    logs.configurar(salida, fecha, barra)
    sitios = entradas.construir_sitios(a)
    paralelo = a.paralelo or paralelo_mod.trabajadores_por_defecto(len(sitios))
    paralelo = max(1, min(paralelo, paralelo_mod.LIMITE_TRABAJADORES, len(sitios)))
    a.paralelo = paralelo
    a.imagenes = ui.elegir_imagenes()
    if not verificador.asegurar_entorno(log.info):  # instala lo que falte
        return 1
    try:
        con = conexion.preparar(salida / "resultados.sqlite", ui.confirmar_bd)
    except conexion.ErrorBD as e:
        log.error(str(e))
        return 1
    try:
        matriz, hash_m = matriz_mod.cargar_matriz(config.RUTA_MATRIZ)
        axe_js = config.RUTA_AXE.read_text(encoding="utf-8")
        axe_es = json.loads(config.RUTA_AXE_ES.read_text(encoding="utf-8"))
        propias = Path(getattr(a, "listas", None) or config.LISTAS_PERSONALIZADAS)
        a.listas_cargadas = listas_mod.cargar(config.RUTA_LISTAS, propias, config.RUTA_UMBRALES)
        if propias.is_file():
            log.info(f"Listas de detección propias en uso: {propias}")
        elif getattr(a, "listas", None):
            raise ValueError(f"No existe el archivo de listas indicado: {propias}")
    except (ValueError, OSError, listas_mod.ErrorListas) as e:
        log.error(str(e))
        return 1
    repo = Repositorio(con)
    con_metricas = preferencias.decidir_metricas(a.metricas, repo.n_ejecuciones() + 1, Path(".env"), ui)
    repo.metricas = con_metricas
    try:
        from playwright.sync_api import sync_playwright
        pw = sync_playwright().start()
        browser = lanzador.lanzar(pw)
    except Exception as e:
        log.error(f"No se pudo iniciar el navegador ({e}). Ejecute: python -m playwright install chromium")
        return 1

    log.info(f"Bot de accesibilidad {config.VERSION} · {len(sitios)} sitio(s) · en paralelo={paralelo} · máx. páginas={a.max_paginas} · "
             f"máx. capas de subdominios={a.max_subdominios} · imágenes={'sí' if a.imagenes else 'no'} · "
             f"métricas={'sí' if con_metricas else 'no'} · interacción={'no' if a.sin_interaccion else 'sí'} · salida={salida}")
    dir_rel = f"Reporte_{inicio:%d_%m_%Y}"  # imágenes y reportes de la ejecución
    repo.iniciar_ejecucion({"sitios": [u for _, u in sitios], "max_paginas": a.max_paginas, "max_subdominios": a.max_subdominios,
                            "max_por_patron": a.max_por_patron, "imagenes": a.imagenes, "metricas": con_metricas,
                            "salida": str(salida)}, hash_m)
    limitador = LimitadorRitmo()
    detener = threading.Event()
    rastreadores = []

    def crear(b):
        r = Rastreador(a, matriz, axe_js, axe_es, b, repo, limitador, ui.confirmar_redireccion, dir_rel, fecha,
                       progreso=barra, detener=detener, paralelo=paralelo)
        rastreadores.append(r)
        return r
    threading.Thread(target=_vigilar_cuelgues, args=(rastreadores, detener), daemon=True).start()
    resultados, codigo, t0 = [], 0, time.time()
    modulos_mod.cargar()  # los módulos se importan una vez, antes de que varios hilos los usen
    if paralelo > 1:  # cada trabajador crea su propio navegador; el principal solo verificó que se puede iniciar
        browser.close()
        pw.stop()
        browser = pw = None
    barra.iniciar([n for n, _ in sitios])
    try:
        resultados, hubo_error = paralelo_mod.evaluar(sitios, crear, paralelo, detener, navegador_principal=browser)
        codigo = 1 if hubo_error else 0
        repo.cerrar_ejecucion("completada")
    except KeyboardInterrupt:
        detener.set()
        barra.terminar()
        repo.cerrar_ejecucion("interrumpida")
        log.warning("Ejecución interrumpida por el usuario")
        return 130
    finally:
        detener.set()  # detiene también al vigilante de cuelgues
        barra.terminar()
        if browser is not None:
            browser.close()
            pw.stop()
    duracion = time.time() - t0

    tipo = ui.elegir_reportes()
    dir_rep, rutas = salida / dir_rel, []
    try:
        rutas = _generar_reportes(tipo, resultados, matriz, dir_rep, fecha)
        from bot_accesibilidad.reportes.revision.generar import generar as generar_revision  # guía de revisión manual (obligatoria)
        rutas += generar_revision(resultados, matriz, dir_rep, fecha)
    except Exception as e:
        log.error(f"Falla al generar reportes: {e}")
        codigo = 1
    try:
        m = metricas.calcular(resultados, duracion, getattr(a, "paralelo", 1) or 1)
        salud = metricas.evaluar_salud(m)
        if con_metricas:
            metricas.registrar(con, repo.eid, m, salud, config.VERSION)
            dir_rep.mkdir(parents=True, exist_ok=True)
            rutas.append(metricas.exportar_xlsx(dir_rep / f"metricas_{fecha}.xlsx", m, salud, fecha_legible(fecha), config.VERSION))
    except Exception as e:
        log.error(f"Falla al calcular las métricas de funcionamiento: {e}")
        salud, codigo = [], 1
    log.info("— Resumen —")
    log.info(f"Sitios: {len(resultados)} · páginas evaluadas: {sum(S.n_ok for S in resultados)} · duración: {duracion:.0f} s")
    if salud:
        estado = metricas.estado_general(salud)
        log.info(f"Funcionamiento del bot: {estado}" + ("" if estado == metricas.OK else " (detalle a continuación)"))
        for nivel, nombre, detalle in salud:
            if nivel in (metricas.AVISO, metricas.ALERTA):
                (log.warning if nivel == metricas.ALERTA else log.info)(f"  [{nivel}] {nombre}: {detalle}")
    for r in rutas:
        log.info(f"Archivo generado: {r}")
    log.info(f"Base de datos: {salida / 'resultados.sqlite'}")
    return codigo
