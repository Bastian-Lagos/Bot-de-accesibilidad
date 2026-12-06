"""Constantes y valores por defecto del bot (no contiene lógica)."""
from pathlib import Path

from bot_accesibilidad import __version__

VERSION = __version__
# Opcional: URL del repositorio o correo. Solo se agrega al agente de usuario para que los administradores
# de los sitios evaluados puedan identificar y contactar al responsable del tráfico. Puede dejarse vacío.
CONTACTO = ""
UA = f"BotAccesibilidadGov/{VERSION}" + (f" (+{CONTACTO})" if CONTACTO else "")

# --- archivos de datos incluidos en el paquete
DATOS = Path(__file__).parent / "datos"
RUTA_MATRIZ = DATOS / "matriz_trazabilidad.csv"
RUTA_AXE = DATOS / "axe.min.js"
RUTA_AXE_ES = DATOS / "axe_es.json"
RUTA_EXPLICACIONES = DATOS / "explicaciones_criterios.csv"  # descripciones para no expertos
RECURSOS = DATOS / "recursos"
AXE_VERSION = "4.10.2"

# --- cortesía y límites del recorrido
EXT_EXCLUIDAS = (".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".zip")
RETARDO_MIN, TOPE_ESPERA, TIMEOUT_NAV, REINTENTOS, UMBRAL_BLOQUEOS = 2.0, 300, 30_000, 2, 3
FIRMAS_OVERLAY = {"userway.org": "UserWay", "acsbapp.com": "accessiBe", "accessibe.com": "accessiBe",
                  "audioeye.com": "AudioEye", "equalweb.com": "EqualWeb", "reciteme.com": "Recite Me"}

# --- evidencia por hallazgo
MAX_FRAGMENTO, MAX_HALLAZGOS = 500, 100
UBICACIONES_POR_CRITERIO = 10  # hallazgos por criterio y página a los que se calcula "dónde está"

# --- capturas de pantalla (el recorte nunca supera CAPTURA_MAX_ANCHO x CAPTURA_MAX_ALTO)
CAPTURA_MAX_ANCHO, CAPTURA_MAX_ALTO, CAPTURA_MARGEN, CAPTURA_MARGEN_MIN = 700, 400, 60, 8
CAPTURA_INTENTOS_POR_CRITERIO = 5

# --- preferencias (.env)
RECORDATORIO_METRICAS_CADA = 10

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
