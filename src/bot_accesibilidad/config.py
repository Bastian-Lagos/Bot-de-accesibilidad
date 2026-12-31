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
RUTA_CATEGORIAS = DATOS / "categorias_criterios.csv"  # A: solo juicio humano, B: parcial, C: automático
RUTA_LISTAS = DATOS / "listas_deteccion.toml"  # palabras y patrones que el bot busca en el HTML
RUTA_UMBRALES = DATOS / "umbrales_deteccion.toml"  # números ajustables de la detección (largos, máximos por página)
LISTAS_PERSONALIZADAS = "listas_personalizadas.toml"  # archivo propio opcional, en la carpeta de trabajo
RUTA_PROCEDIMIENTOS = DATOS / "procedimientos_revision.csv"  # cómo revisar a mano cada criterio
RUTA_HERRAMIENTAS = DATOS / "herramientas_revision.csv"  # herramientas opcionales para la revisión manual
RECURSOS = DATOS / "recursos"
AXE_VERSION = "4.10.2"

# --- cortesía y límites del recorrido
EXT_EXCLUIDAS = (".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".zip")
# Enlaces que, al abrirse con GET, pueden ejecutar una acción en el sitio (cerrar la sesión, eliminar, dar de baja): el bot no los visita.
# Se compara con cada segmento completo de la ruta (en minúsculas) o con su inicio seguido de guion o guion bajo; es deliberadamente corto.
SEGMENTOS_ACCION = ("logout", "log-out", "signout", "sign-out", "cerrar-sesion", "cerrar_sesion", "cerrarsesion", "desconectar", "unsubscribe",
                    "desuscribir", "delete", "eliminar", "borrar")
CONSULTAS_ACCION = ("action=logout", "action=delete", "action=signout", "accion=cerrar", "accion=eliminar", "accion=borrar", "logout=1", "delete=1")
RETARDO_MIN, TOPE_ESPERA, TIMEOUT_NAV, REINTENTOS, UMBRAL_BLOQUEOS = 2.0, 120, 30_000, 2, 3
ESPERA_TOTAL_SITIO = 240  # segundos máximos que se espera por límites de tasa (429/503) en un mismo sitio
MINUTOS_MAX_SITIO = 30  # tiempo máximo de evaluación de un sitio; al agotarse se entregan las páginas ya evaluadas
FIRMAS_OVERLAY = {"userway.org": "UserWay", "acsbapp.com": "accessiBe", "accessibe.com": "accessiBe",
                  "audioeye.com": "AudioEye", "equalweb.com": "EqualWeb", "reciteme.com": "Recite Me"}

# --- evidencia por hallazgo
MAX_FRAGMENTO, MAX_HALLAZGOS = 500, 100
UBICACIONES_POR_CRITERIO = 10  # hallazgos por criterio y página a los que se calcula "dónde está"

# --- capturas de pantalla (el recorte nunca supera CAPTURA_MAX_ANCHO x CAPTURA_MAX_ALTO)
CAPTURA_MAX_ANCHO, CAPTURA_MAX_ALTO, CAPTURA_MARGEN, CAPTURA_MARGEN_MIN = 700, 400, 60, 8
CAPTURA_INTENTOS_POR_CRITERIO = 5

# --- interacción con la página: teclado y puntero (solo Tab, Shift+Tab, Escape y movimiento del puntero; nunca Enter, espacio ni clics)
TECLADO_PULSACIONES_POR_SEGUNDO = 10  # ritmo máximo; baja solo si la página tarda en responder
TECLADO_MAX_SEGURIDAD = 600  # pulsaciones máximas del recorrido de una página (60 s al ritmo normal); un recorrido más largo se da por parcial
TECLADO_MAX_PULSACIONES_MARCO = 80  # pulsaciones seguidas dentro de un mismo marco (iframe) antes de darlo por atrapado
HOVER_MAX_ELEMENTOS = 15  # elementos con contenido al pasar el puntero que se prueban por página
FOCO_SALTO_ATRAS_PX = 720  # TR-27 (valor provisional): retroceso vertical del foco que se señala para revisión
FOCO_GROSOR_MIN_PX, FOCO_CONTRASTE_MIN = 2, 3.0  # TR-31: grosor y contraste mínimos del indicador de foco

TIEMPO_SIN_RESPUESTA = 600  # s: si una página lleva tanto sin avanzar, se avisa (puede ser un cuelgue del navegador; Ctrl+C interrumpe la ejecución)
ESPERA_LOAD = 15_000  # ms que se espera al evento «load» tras el DOM (si no llega, se analiza igual)
COBERTURA_MIN = 70  # % de cobertura por debajo del cual el sitio se marca como «parcial» y su puntaje como referencial
ESTABILIDAD_DOM_MS, ESTABILIDAD_MAX_MS = 1000, 6000  # espera a que la página deje de cambiar (aplicaciones que dibujan tras la carga)

# --- tiempo por página
TIEMPO_AVISO_PAGINA = 60  # segundos de análisis tras los cuales se ofrece saltar la página
TIEMPO_MAX_PAGINA = 300  # segundos tras los cuales se omiten solos los criterios pendientes

AXE_PRECARGA_MS = 4000  # tope de espera de axe-core por los metadatos de audio y video (por defecto 10 000)
ESPERA_MOVIMIENTO_MS = 5500  # TR-23: tiempo que se observa un carrusel para saber si cambia solo (WCAG habla de más de 5 s)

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
