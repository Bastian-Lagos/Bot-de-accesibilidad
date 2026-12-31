"""Escritura de resultados en la base de datos (única capa que conoce el SQL de la ejecución)."""
import functools
import json
import threading
from datetime import datetime

from bot_accesibilidad import config


def _con_cerrojo(metodo):
    """Serializa el acceso a la conexión: varios sitios pueden evaluarse a la vez y SQLite no admite escrituras simultáneas en una conexión."""
    @functools.wraps(metodo)
    def envuelto(self, *a, **k):
        with self.cerrojo:
            return metodo(self, *a, **k)
    return envuelto


class Repositorio:
    def __init__(self, con, metricas=False):
        self.con, self.metricas, self.eid, self.cerrojo = con, metricas, None, threading.RLock()

    @_con_cerrojo
    def n_ejecuciones(self):
        return self.con.execute("SELECT COUNT(*) FROM ejecucion").fetchone()[0]

    @_con_cerrojo
    def iniciar_ejecucion(self, params, hash_matriz):
        self.inicio = datetime.now()
        cur = self.con.execute(
            "INSERT INTO ejecucion(fecha_inicio,estado,version_bot,version_axe,parametros,hash_matriz) VALUES(?,?,?,?,?,?)",
            (self.inicio.isoformat(), "en_curso", config.VERSION, config.AXE_VERSION, json.dumps(params), hash_matriz))
        self.con.commit()
        self.eid = cur.lastrowid
        return self.eid

    @_con_cerrojo
    def cerrar_ejecucion(self, estado):
        self.fin = datetime.now()
        self.con.execute("UPDATE ejecucion SET estado=?, fecha_termino=? WHERE id=?", (estado, self.fin.isoformat(), self.eid))
        self.con.commit()

    @_con_cerrojo
    def crear_sitio(self, nombre, base):
        cur = self.con.execute("INSERT INTO sitio_ejecucion(ejecucion_id,nombre,dominio_base,estado,modo) VALUES(?,?,?,?,?)",
                               (self.eid, nombre, base, "en_proceso", "normal"))
        self.con.commit()
        return cur.lastrowid

    @_con_cerrojo
    def actualizar_sitio(self, S):
        self.con.execute(
            "UPDATE sitio_ejecucion SET estado=?,modo=?,motivo=?,paginas_completadas=?,puntaje=?,esfuerzo=?,"
            "overlay_detectado=?,proveedor_overlay=? WHERE id=?",
            (S.estado, S.modo, S.motivo, S.n_ok, S.puntaje, S.esfuerzo, int(bool(S.overlay)), S.overlay, S.sid))
        self.con.commit()

    @_con_cerrojo
    def guardar_pagina(self, S, url, final, origen, capa, prof, estado, motivo, codigo, ms, intentos, res=None):
        """Guarda la página y sus resultados; devuelve el id de la página."""
        with self.con:  # transacción atómica
            pid = self.con.execute(
                "INSERT INTO pagina(sitio_ejecucion_id,url_solicitada,url_final,origen,capa,profundidad,estado,motivo,"
                "codigo_http,duracion_ms,intentos) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (S.sid, url, final, origen, capa, prof, estado, motivo, codigo, ms, intentos)).lastrowid
            for tr, r in (res or {}).items():
                rid = self.con.execute(
                    "INSERT INTO resultado_criterio(pagina_id,tr_id,resultado,sujeto_revision,n_elementos,fuente_deteccion) "
                    "VALUES(?,?,?,?,?,?)", (pid, tr, r.resultado, int(r.sujeto), len(r.hallazgos), r.fuente)).lastrowid
                for h in r.hallazgos:
                    self.con.execute(
                        "INSERT INTO hallazgo(resultado_criterio_id,tipo,regla,descripcion,impacto,selector,fragmento_html,"
                        "ayuda_url,como_corregir,captura,ubicacion,detalle) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                        (rid, h.tipo, h.regla, h.descripcion, h.impacto, h.selector, h.fragmento, h.ayuda_url,
                         h.como_corregir, h.captura, h.ubicacion, h.detalle))
        return pid

    @_con_cerrojo
    def actualizar_criterio(self, pid, tr, r):
        """Reemplaza el resultado de un criterio ya guardado (los que se resuelven al terminar el recorrido del sitio)."""
        with self.con:
            fila = self.con.execute("SELECT id FROM resultado_criterio WHERE pagina_id=? AND tr_id=?", (pid, tr)).fetchone()
            if fila is None:
                return
            rid = fila[0]
            self.con.execute("DELETE FROM hallazgo WHERE resultado_criterio_id=?", (rid,))
            self.con.execute("UPDATE resultado_criterio SET resultado=?,sujeto_revision=?,n_elementos=?,fuente_deteccion=? WHERE id=?",
                             (r.resultado, int(r.sujeto), len(r.hallazgos), r.fuente, rid))
            for h in r.hallazgos:
                self.con.execute(
                    "INSERT INTO hallazgo(resultado_criterio_id,tipo,regla,descripcion,impacto,selector,fragmento_html,"
                    "ayuda_url,como_corregir,captura,ubicacion,detalle) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                    (rid, h.tipo, h.regla, h.descripcion, h.impacto, h.selector, h.fragmento, h.ayuda_url,
                     h.como_corregir, h.captura, h.ubicacion, h.detalle))

    @_con_cerrojo
    def incidencia(self, S, url, tipo, detalle):
        """Cuenta el evento en el sitio y, solo si el usuario autorizó las métricas, lo guarda en la base."""
        S.incidencias_tipo[tipo] = S.incidencias_tipo.get(tipo, 0) + 1
        if not self.metricas:
            return
        self.con.execute("INSERT INTO incidencia(ejecucion_id,sitio,url,tipo,detalle,fecha) VALUES(?,?,?,?,?,?)",
                         (self.eid, S.nombre, url, tipo, (detalle or "")[:300], datetime.now().isoformat()))
        self.con.commit()
