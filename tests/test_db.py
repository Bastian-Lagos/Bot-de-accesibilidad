import sqlite3

import pytest

from bot_accesibilidad.db import conexion
from bot_accesibilidad.db.esquema import ESQUEMA, VERSION_ESQUEMA


def test_base_inexistente_pide_permiso_y_se_crea(tmp_path):
    ruta = tmp_path / "bd.sqlite"
    assert conexion.verificar(ruta)[0] == "no_existe"
    with pytest.raises(conexion.ErrorBD, match="no se autorizó"):
        conexion.preparar(ruta, lambda msg: False)
    assert not ruta.exists()  # sin permiso no se crea nada
    conexion.preparar(ruta, lambda msg: True).close()
    assert conexion.verificar(ruta) == ("ok", "")


def test_base_danada_no_se_toca(tmp_path):
    ruta = tmp_path / "bd.sqlite"
    ruta.write_text("esto no es sqlite")
    with pytest.raises(conexion.ErrorBD, match="no se puede usar"):
        conexion.preparar(ruta, lambda msg: True)
    assert ruta.read_text() == "esto no es sqlite"


def _base_antigua(ruta, version, esquema):
    """Crea una base con el esquema dado y una ejecución guardada, como la dejaría una versión anterior del bot."""
    con = sqlite3.connect(ruta)
    con.executescript(esquema)
    con.execute("INSERT INTO ejecucion(fecha_inicio,estado,version_bot,version_axe,parametros,hash_matriz) VALUES('x','completada','v','a','p','h')")
    con.execute(f"PRAGMA user_version={version}")
    con.commit()
    con.close()


def _columnas_hallazgo(con):
    return {c[1] for c in con.execute("PRAGMA table_info(hallazgo)")}


def test_migracion_desde_version_2_conserva_los_datos(tmp_path):
    ruta = tmp_path / "bd.sqlite"
    _base_antigua(ruta, 2, ESQUEMA.split("-- Métricas")[0].replace(", ubicacion TEXT, detalle TEXT", ""))
    assert conexion.verificar(ruta)[0] == "migrar"
    con = conexion.preparar(ruta, lambda msg: True)
    assert con.execute("SELECT COUNT(*) FROM ejecucion").fetchone()[0] == 1
    assert {"ubicacion", "detalle"} <= _columnas_hallazgo(con)
    assert conexion.verificar(ruta)[0] == "ok"


def test_base_v3_sin_la_columna_detalle_se_migra_en_lugar_de_rechazarse(tmp_path):
    """Caso real: la v3 distribuida no tenía `detalle`; la base de un usuario con esa versión debe actualizarse con permiso."""
    ruta = tmp_path / "bd.sqlite"
    _base_antigua(ruta, 3, ESQUEMA.replace(", ubicacion TEXT, detalle TEXT", ", ubicacion TEXT"))
    assert conexion.verificar(ruta)[0] == "migrar"
    with pytest.raises(conexion.ErrorBD, match="no se autorizó"):
        conexion.preparar(ruta, lambda msg: False)
    assert "detalle" not in _columnas_hallazgo(sqlite3.connect(ruta))  # sin permiso no se toca
    con = conexion.preparar(ruta, lambda msg: True)
    assert "detalle" in _columnas_hallazgo(con) and con.execute("SELECT COUNT(*) FROM ejecucion").fetchone()[0] == 1


def test_la_migracion_es_idempotente_si_la_columna_ya_existe(tmp_path):
    ruta = tmp_path / "bd.sqlite"
    _base_antigua(ruta, 3, ESQUEMA)  # v3 que ya tiene `detalle`
    con = conexion.preparar(ruta, lambda msg: True)
    assert conexion.verificar(ruta)[0] == "ok" and con.execute("PRAGMA user_version").fetchone()[0] == VERSION_ESQUEMA


def test_columna_opcional_faltante_se_repara_con_permiso_y_obligatoria_no(tmp_path):
    ruta = tmp_path / "a.sqlite"
    _base_antigua(ruta, VERSION_ESQUEMA, ESQUEMA.replace(", detalle TEXT", ""))
    assert conexion.verificar(ruta)[0] == "incompleta"
    assert "detalle" in _columnas_hallazgo(conexion.preparar(ruta, lambda msg: True))
    ruta2 = tmp_path / "b.sqlite"
    con = sqlite3.connect(ruta2)  # sin la columna obligatoria hash_matriz (y sin filas)
    con.executescript(ESQUEMA.replace("hash_matriz TEXT NOT NULL", "otra TEXT"))
    con.execute(f"PRAGMA user_version={VERSION_ESQUEMA}")
    con.commit()
    con.close()
    estado, detalle = conexion.verificar(ruta2)
    assert estado == "danada" and "ejecucion.hash_matriz" in detalle


def test_migracion_desde_la_version_4_agrega_las_tablas_de_revision(tmp_path):
    """La v4 distribuida no tenía las tablas de la revisión manual: se agregan sin tocar los datos existentes."""
    ruta = tmp_path / "bd.sqlite"
    _base_antigua(ruta, 4, ESQUEMA.split("CREATE TABLE IF NOT EXISTS revision_sitio")[0])
    assert conexion.verificar(ruta)[0] == "migrar"
    con = conexion.preparar(ruta, lambda msg: True)
    tablas = {t for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"revision_sitio", "revision_veredicto"} <= tablas
    assert con.execute("SELECT COUNT(*) FROM ejecucion").fetchone()[0] == 1 and conexion.verificar(ruta)[0] == "ok"
