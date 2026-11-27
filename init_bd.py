#!/usr/bin/env python3
"""Creación automática de la base de datos SQLite de resultados.

Si el archivo o el esquema no existen, los crea; si es de una versión anterior, lo actualiza conservando los datos.
Uso independiente:  python init_bd.py [ruta_al_archivo.sqlite]
"""
import sqlite3
import sys
from pathlib import Path

VERSION_ESQUEMA = 2
MIGRACIONES = {1: ["ALTER TABLE hallazgo ADD COLUMN ayuda_url TEXT", "ALTER TABLE hallazgo ADD COLUMN como_corregir TEXT"]}

ESQUEMA = """
CREATE TABLE IF NOT EXISTS ejecucion(id INTEGER PRIMARY KEY, fecha_inicio TEXT NOT NULL, fecha_termino TEXT,
  estado TEXT NOT NULL CHECK(estado IN('en_curso','interrumpida','completada')), version_bot TEXT NOT NULL,
  version_axe TEXT NOT NULL, parametros TEXT NOT NULL, hash_matriz TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sitio_ejecucion(id INTEGER PRIMARY KEY, ejecucion_id INTEGER NOT NULL REFERENCES ejecucion(id),
  nombre TEXT NOT NULL, dominio_base TEXT NOT NULL,
  estado TEXT NOT NULL CHECK(estado IN('pendiente','en_proceso','evaluado','parcial','no_evaluable')),
  modo TEXT NOT NULL CHECK(modo IN('normal','restrictivo')), motivo TEXT, paginas_completadas INTEGER NOT NULL DEFAULT 0,
  puntaje REAL, esfuerzo REAL, overlay_detectado INTEGER NOT NULL DEFAULT 0, proveedor_overlay TEXT);
CREATE TABLE IF NOT EXISTS pagina(id INTEGER PRIMARY KEY, sitio_ejecucion_id INTEGER NOT NULL REFERENCES sitio_ejecucion(id),
  url_solicitada TEXT NOT NULL, url_final TEXT, origen TEXT NOT NULL CHECK(origen IN('principal','subdominio_derivado')),
  capa INTEGER NOT NULL, profundidad INTEGER NOT NULL,
  estado TEXT NOT NULL CHECK(estado IN('pendiente','en_proceso','completada','error','omitida')),
  motivo TEXT, codigo_http INTEGER, duracion_ms INTEGER, intentos INTEGER);
CREATE TABLE IF NOT EXISTS resultado_criterio(id INTEGER PRIMARY KEY, pagina_id INTEGER NOT NULL REFERENCES pagina(id),
  tr_id TEXT NOT NULL, resultado TEXT NOT NULL CHECK(resultado IN('infraccion','sin_infraccion','no_aplicable','no_evaluable')),
  sujeto_revision INTEGER NOT NULL, n_elementos INTEGER NOT NULL,
  fuente_deteccion TEXT CHECK(fuente_deteccion IN('axe_core','modulo_propio','ambas')));
CREATE TABLE IF NOT EXISTS hallazgo(id INTEGER PRIMARY KEY, resultado_criterio_id INTEGER NOT NULL REFERENCES resultado_criterio(id),
  tipo TEXT NOT NULL CHECK(tipo IN('violacion','incompleto')), regla TEXT NOT NULL, descripcion TEXT NOT NULL,
  impacto TEXT, selector TEXT NOT NULL, fragmento_html TEXT, captura TEXT, ayuda_url TEXT, como_corregir TEXT);
"""


def inicializar(ruta):
    """Abre la base (creándola con su esquema si hace falta) y devuelve la conexión."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(ruta)
    con.execute("PRAGMA foreign_keys=ON")
    version = con.execute("PRAGMA user_version").fetchone()[0]
    if version == 0:
        con.executescript(ESQUEMA)
        con.execute(f"PRAGMA user_version={VERSION_ESQUEMA}")
        con.commit()
    elif version < VERSION_ESQUEMA:  # base creada con una versión anterior: se actualiza conservando los datos
        for v in range(version, VERSION_ESQUEMA):
            for sql in MIGRACIONES[v]:
                con.execute(sql)
        con.execute(f"PRAGMA user_version={VERSION_ESQUEMA}")
        con.commit()
    elif version > VERSION_ESQUEMA:
        con.close()
        raise RuntimeError(f"La base {ruta} tiene un esquema de otra versión ({version}); no se modifica.")
    return con


if __name__ == "__main__":
    destino = sys.argv[1] if len(sys.argv) > 1 else "salida/resultados.sqlite"
    inicializar(destino).close()
    print(f"Base de datos lista: {destino}")
