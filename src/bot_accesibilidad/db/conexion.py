"""Verificación, creación y actualización de la base de datos, con permiso del usuario."""
import sqlite3
from pathlib import Path

from bot_accesibilidad.db.esquema import ESQUEMA, MIGRACIONES, VERSION_ESQUEMA


class ErrorBD(Exception):
    """La base de datos no se puede usar o el usuario no autorizó prepararla."""


def _columnas(con):
    """{tabla: {columna: (tipo, no_nula)}} de la base abierta."""
    nombres = [t for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
    return {t: {c[1]: (c[2], bool(c[3])) for c in con.execute(f"PRAGMA table_info({t})")} for t in nombres}


def _esperadas():
    mem = sqlite3.connect(":memory:")
    mem.executescript(ESQUEMA)
    esperadas = _columnas(mem)
    mem.close()
    return esperadas


def _columnas_faltantes(reales, esperadas):
    """[(tabla, columna, tipo, no_nula)] de columnas del esquema actual que faltan en tablas que ya existen."""
    return [(t, c, esperadas[t][c][0], esperadas[t][c][1]) for t in esperadas if t in reales
            for c in esperadas[t] if c not in reales[t]]


def _agregar_columna(con, tabla, columna, tipo):
    if columna not in {c[1] for c in con.execute(f"PRAGMA table_info({tabla})")}:  # idempotente
        con.execute(f"ALTER TABLE {tabla} ADD COLUMN {columna} {tipo}")


def verificar(ruta):
    """Revisa la base sin modificarla. Devuelve (estado, detalle) con estado en:
    ok, no_existe, vacia, migrar, incompleta, danada, version_nueva."""
    ruta = Path(ruta)
    if not ruta.exists():
        return "no_existe", "el archivo no existe todavía"
    con = None
    try:
        con = sqlite3.connect(ruta)
        if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            return "danada", "falló la verificación de integridad de SQLite"
        version, reales = con.execute("PRAGMA user_version").fetchone()[0], _columnas(con)
    except sqlite3.DatabaseError as e:
        return "danada", f"no es una base SQLite válida ({e})"
    finally:
        if con:
            con.close()
    if not reales:
        return "vacia", "no contiene tablas"
    if version > VERSION_ESQUEMA:
        return "version_nueva", f"su esquema (versión {version}) es más nuevo que el de este bot ({VERSION_ESQUEMA})"
    if 0 < version < VERSION_ESQUEMA:
        return "migrar", f"esquema de versión {version}; la actual es {VERSION_ESQUEMA}"
    esperadas = _esperadas()
    faltan = sorted(set(esperadas) - set(reales))
    if faltan:
        return "incompleta", "faltan las tablas: " + ", ".join(faltan)
    sin_cols = _columnas_faltantes(reales, esperadas)
    if any(no_nula for *_, no_nula in sin_cols):  # una columna obligatoria no se puede agregar a una tabla con datos
        return "danada", "faltan columnas obligatorias: " + ", ".join(f"{t}.{c}" for t, c, _, nn in sin_cols if nn)
    if sin_cols:
        return "incompleta", "faltan columnas: " + ", ".join(f"{t}.{c}" for t, c, _, _ in sin_cols)
    return ("ok", "") if version else ("incompleta", "no tiene registrada la versión del esquema")


def inicializar(ruta):
    """Abre la base (creándola o actualizándola si hace falta, de forma no destructiva) y devuelve la conexión."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(ruta, check_same_thread=False)  # varios hilos la usan, siempre a través del cerrojo del Repositorio
    con.execute("PRAGMA foreign_keys=ON")
    version = con.execute("PRAGMA user_version").fetchone()[0]
    if version > VERSION_ESQUEMA:
        con.close()
        raise ErrorBD(f"La base {ruta} tiene un esquema de otra versión ({version}); no se modifica.")
    existentes = _columnas(con)
    for v in range(version or VERSION_ESQUEMA, VERSION_ESQUEMA):  # migraciones pendientes (una base nueva no las necesita)
        for tabla, columna, tipo in MIGRACIONES.get(v, []):
            if tabla in existentes:
                _agregar_columna(con, tabla, columna, tipo)
    con.executescript(ESQUEMA)  # CREATE ... IF NOT EXISTS: solo agrega las tablas que falten
    for tabla, columna, tipo, no_nula in _columnas_faltantes(_columnas(con), _esperadas()):  # red de seguridad
        if no_nula:
            con.close()
            raise ErrorBD(f"A la tabla {tabla} le falta la columna obligatoria {columna}; no se puede completar.")
        _agregar_columna(con, tabla, columna, tipo)
    con.execute(f"PRAGMA user_version={VERSION_ESQUEMA}")
    con.commit()
    return con


def preparar(ruta, confirmar):
    """Verifica la base y, si hay que crearla o modificarla, pide permiso con confirmar(mensaje) -> bool.
    Lanza ErrorBD si la base no es utilizable o si el usuario no autoriza la operación."""
    estado, detalle = verificar(ruta)
    if estado == "ok":
        return inicializar(ruta)
    if estado in ("danada", "version_nueva"):
        raise ErrorBD(f"La base de datos {ruta} no se puede usar: {detalle}. No se modificará; "
                      "muévala o indique otra carpeta con --salida.")
    accion = {"no_existe": "crearla", "vacia": "crear su estructura", "migrar": "actualizarla conservando sus datos",
              "incompleta": "completarla"}[estado]
    if not confirmar(f"Base de datos {ruta}: {detalle}. ¿Desea {accion}?"):
        raise ErrorBD("Ejecución cancelada: no se autorizó preparar la base de datos.")
    return inicializar(ruta)
