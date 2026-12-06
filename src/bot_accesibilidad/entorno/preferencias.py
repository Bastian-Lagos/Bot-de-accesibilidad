"""Preferencias del usuario en el archivo .env (sin dependencias externas) y consentimiento para las métricas."""
from pathlib import Path

from bot_accesibilidad import config

CLAVE_METRICAS, CLAVE_RECORDATORIO = "BOT_METRICAS", "BOT_RECORDATORIO_CADA"
TEXTO_PRIVACIDAD = """\
¿Desea que el bot guarde métricas de su funcionamiento (duración, cantidad de páginas, errores)?
  - Se guardan SOLO en su equipo (base de datos y un CSV). El bot no envía nada por Internet.
  - No incluyen datos personales: solo números de la ejecución, el sistema operativo y la versión de Python.
  - Sirven para evaluar qué tan bien funciona el bot; pueden depender de las características de su equipo.
  - Puede cambiar esta decisión cuando quiera editando el archivo .env (BOT_METRICAS=si o no)."""


def leer_env(ruta):
    """Lee pares CLAVE=VALOR de un archivo .env (ignora comentarios y líneas vacías)."""
    ruta, datos = Path(ruta), {}
    if ruta.is_file():
        for linea in ruta.read_text(encoding="utf-8").splitlines():
            linea = linea.strip()
            if linea and not linea.startswith("#") and "=" in linea:
                k, v = linea.split("=", 1)
                datos[k.strip()] = v.strip().strip("\"'")
    return datos


def escribir_env(ruta, clave, valor):
    """Actualiza o agrega CLAVE=VALOR conservando el resto del archivo."""
    ruta = Path(ruta)
    lineas = ruta.read_text(encoding="utf-8").splitlines() if ruta.is_file() else ["# Preferencias del bot de accesibilidad"]
    for i, l in enumerate(lineas):
        if l.split("=", 1)[0].strip() == clave and not l.lstrip().startswith("#"):
            lineas[i] = f"{clave}={valor}"
            break
    else:
        lineas.append(f"{clave}={valor}")
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")


def _entero(valor, defecto):
    try:
        return max(0, int(valor))
    except (TypeError, ValueError):
        return defecto


def decidir_metricas(cli, n_ejecucion, ruta_env, ui):
    """Devuelve True si se guardarán métricas.

    Prioridad: opción --metricas > archivo .env > pregunta (solo la primera vez, y la respuesta se guarda en .env).
    Si ya hay una decisión, cada N ejecuciones (BOT_RECORDATORIO_CADA) se le recuerda y se indica dónde cambiarla.
    ui debe ofrecer: interactivo (bool), preguntar(texto) -> bool y avisar(texto).
    """
    if cli in ("si", "no"):
        return cli == "si"
    env = leer_env(ruta_env)
    valor = env.get(CLAVE_METRICAS, "").lower()
    cada = _entero(env.get(CLAVE_RECORDATORIO), config.RECORDATORIO_METRICAS_CADA)
    if valor in ("si", "no"):
        if cada and n_ejecucion % cada == 0:
            estado = "ACTIVADO" if valor == "si" else "DESACTIVADO"
            ui.avisar(f"Recordatorio: el guardado de métricas está {estado}. Para cambiarlo, edite {Path(ruta_env).resolve()} "
                      f"y ponga {CLAVE_METRICAS}=si o {CLAVE_METRICAS}=no (o use --metricas si|no en esta ejecución).")
        return valor == "si"
    if not ui.interactivo:
        ui.avisar(f"Métricas desactivadas (sin decisión previa y sin terminal interactivo). Use --metricas si o defina "
                  f"{CLAVE_METRICAS}=si en {ruta_env}.")
        return False
    acepta = ui.preguntar(TEXTO_PRIVACIDAD)
    escribir_env(ruta_env, CLAVE_METRICAS, "si" if acepta else "no")
    if CLAVE_RECORDATORIO not in env:
        escribir_env(ruta_env, CLAVE_RECORDATORIO, str(cada))
    ui.avisar(f"Decisión guardada en {Path(ruta_env).resolve()}: puede cambiarla editando {CLAVE_METRICAS} en ese archivo.")
    return acepta
