"""Comando `bot-accesibilidad revisar`: lee una hoja de revisión llena, recalcula el puntaje y registra la comparación."""
import csv
import sqlite3
from datetime import datetime
from pathlib import Path

from bot_accesibilidad.db import conexion
from bot_accesibilidad.reportes.revision import recalculo, xlsx


def _buscar_bd(archivo, indicada):
    if indicada:
        return Path(indicada)
    for carpeta in list(Path(archivo).resolve().parents)[:4]:
        if (carpeta / "resultados.sqlite").is_file():
            return carpeta / "resultados.sqlite"
    return None


def _guardar_bd(ruta, meta, res, base, veredictos, obs, apodos, archivo):
    """Registra la revisión en la base; devuelve el id de la revisión."""
    con = conexion.inicializar(ruta)
    try:
        sid = meta.get("sitio_ejecucion_id")
        if not con.execute("SELECT 1 FROM sitio_ejecucion WHERE id=?", (sid,)).fetchone():
            raise conexion.ErrorBD(f"La base {ruta} no contiene el sitio de esta revisión (id {sid}); no se guardó.")
        with con:
            rid = con.execute(
                "INSERT INTO revision_sitio(sitio_ejecucion_id,fecha,archivo,revisor1,revisor2,items,revisados,desacuerdos,puntaje_original,"
                "puntaje_revisado,esfuerzo_original,esfuerzo_revisado,estrellas_originales,estrellas_revisadas) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (sid, datetime.now().isoformat(timespec="seconds"), Path(archivo).name, apodos[0], apodos[1], len(res.finales), res.revisados,
                 res.desacuerdos, base.puntaje, res.puntaje, base.esfuerzo, res.esfuerzo, base.estrellas, res.estrellas)).lastrowid
            for item, final in res.finales.items():
                v1, v2 = veredictos.get(item, ("", ""))
                con.execute("INSERT INTO revision_veredicto(revision_sitio_id,item,tr_id,veredicto1,observaciones1,veredicto2,observaciones2,"
                            "veredicto_final) VALUES(?,?,?,?,?,?,?,?)",
                            (rid, item, res_tr(item, meta), v1, obs[item][0], v2, obs[item][1], final))
        return rid
    finally:
        con.close()


def res_tr(item, meta):
    return meta["_items"][item]


def _fmt(x):
    return "-" if x is None else f"{x:.1f}"


def ejecutar(a):
    """Devuelve 0 si todo salió bien, 1 si la hoja no es válida o falló el registro."""
    try:
        meta, modelo, veredictos, obs, apodos = xlsx.leer(a.archivo)
    except xlsx.ErrorHoja as e:
        print(f"Error: {e}")
        return 1
    meta["_items"] = modelo.items
    base, res = recalculo.calcular(modelo), recalculo.calcular(modelo, veredictos)
    if base.puntaje is None or abs(base.puntaje - float(meta["puntaje_original"])) > 0.01:
        print("Error: los datos de la hoja no coinciden con el puntaje original de la evaluación; use la hoja original sin modificar.")
        return 1
    print(f"Sitio: {meta['sitio']} ({meta['url']})")
    print(f"Elementos: {len(res.finales)} · con veredicto: {res.revisados} · en desacuerdo: {res.desacuerdos} · pendientes: {res.pendientes}")
    print(f"Puntaje de accesibilidad: {_fmt(base.puntaje)} → {_fmt(res.puntaje)}")
    print(f"Esfuerzo de corrección:   {_fmt(base.esfuerzo)} → {_fmt(res.esfuerzo)}")
    print(f"Calificación (estrellas): {base.estrellas:g} → {res.estrellas:g}")
    if res.desacuerdos:
        print("Desacuerdos (no modifican el puntaje): " + ", ".join(i for i, f in res.finales.items() if f == "Desacuerdo"))
    carpeta = Path(a.salida) if a.salida else Path(a.archivo).resolve().parent
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"comparacion_{Path(a.archivo).stem}.csv"
    with open(ruta, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["indicador", "original", "con_revision"])
        w.writerow(["puntaje", _fmt(base.puntaje), _fmt(res.puntaje)])
        w.writerow(["esfuerzo", _fmt(base.esfuerzo), _fmt(res.esfuerzo)])
        w.writerow(["estrellas", f"{base.estrellas:g}", f"{res.estrellas:g}"])
        w.writerow([])
        w.writerow(["elemento", "criterio", "veredicto_revisor_1", "veredicto_revisor_2", "veredicto_final", "observaciones_1", "observaciones_2"])
        for i, final in res.finales.items():
            w.writerow([i, modelo.items[i], *veredictos.get(i, ("", "")), final, *obs[i]])
        w.writerow([])
        w.writerow(["pagina_criterio", "estado_original", "estado_actualizado"])
        for clave, ant, nuevo in res.cambios:
            w.writerow([clave, ant, nuevo])
    print(f"Comparación guardada en: {ruta}")
    bd = _buscar_bd(a.archivo, a.bd)
    if not bd or not bd.is_file():
        print("No se encontró la base de datos de la ejecución (resultados.sqlite); indíquela con --bd para registrar la revisión.")
        return 0
    estado, detalle = conexion.verificar(bd)
    if estado != "ok" and not a.crear_bd:
        print(f"La base {bd} necesita actualizarse ({detalle}); repita el comando con --crear-bd para autorizarlo. La revisión no se registró.")
        return 0
    try:
        rid = _guardar_bd(bd, meta, res, base, veredictos, obs, apodos, a.archivo)
    except (conexion.ErrorBD, sqlite3.DatabaseError) as e:
        print(f"Error: {e}")
        return 1
    print(f"Revisión registrada en la base de datos ({bd}), id {rid}.")
    return 0
