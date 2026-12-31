"""Objetos de dominio compartidos por el rastreo, el análisis, la base de datos y los reportes."""
from collections import Counter
from dataclasses import dataclass, field

RANGO = {"no_evaluable": 0, "no_aplicable": 1, "sin_infraccion": 2, "infraccion": 3}


@dataclass
class Hallazgo:
    """Elemento concreto de una página que incumple un criterio o requiere revisión humana."""
    tipo: str  # violacion | incompleto
    regla: str
    descripcion: str
    selector: str = "no disponible"
    fragmento: str = ""
    impacto: str | None = None
    ayuda_url: str | None = None
    como_corregir: str | None = None
    captura: str | None = None  # ruta relativa a la carpeta de salida
    ubicacion: str | None = None  # texto "dónde está" para investigadores no técnicos
    detalle: str | None = None  # medición o dato concreto (contraste, tamaño, desborde...) que permite verificar el hallazgo
    url: str | None = None  # página en la que se encontró (se completa al agregar por sitio)


@dataclass
class ResultadoCriterio:
    resultado: str = "no_evaluable"  # infraccion | sin_infraccion | no_aplicable | no_evaluable
    sujeto: bool = False  # requiere revisión manual
    fuente: str | None = None  # axe_core | modulo_propio | ambas
    hallazgos: list = field(default_factory=list)

    def poner(self, resultado, fuente):
        """Aplica la regla de precedencia: infracción > sin infracción > no aplicable > no evaluable."""
        if RANGO[resultado] > RANGO[self.resultado]:
            self.resultado = resultado
        self.fuente = fuente if self.fuente in (None, fuente) else "ambas"


@dataclass
class PaginaEvaluada:
    url: str
    res: dict  # {tr_id: ResultadoCriterio}
    huella: dict = field(default_factory=dict)  # datos para comparar páginas entre sí (solo en memoria; ver analisis/modulos/huella.py)
    pid: int | None = None  # id de la fila de la base de datos (para completar los criterios que comparan páginas)


@dataclass
class Sitio:
    """Estado de la evaluación de un sitio, desde el recorrido hasta sus resultados finales."""
    nombre: str
    url: str
    base: str
    principales: set = field(default_factory=set)
    modo: str = "normal"
    paginas: list = field(default_factory=list)  # PaginaEvaluada
    omitidas: list = field(default_factory=list)  # (url, motivo)
    derivados: list = field(default_factory=list)  # (url, capa)
    hosts_der: set = field(default_factory=set)
    finales: set = field(default_factory=set)
    vistos: set = field(default_factory=set)
    patrones: Counter = field(default_factory=Counter)
    filtrados: int = 0
    bloqueos: int = 0
    parcial: bool = False
    overlay: str | None = None
    motivo: str | None = None
    detalle_inicio: str | None = None
    carpeta: str = ""
    capt: object = None  # Capturador o None
    sid: int | None = None
    redir_ext: str | None = None
    # --- contadores para las métricas
    parciales: list = field(default_factory=list)  # (url, motivo) de páginas cuyo análisis se interrumpió
    reintentos: int = 0
    errores_analisis: int = 0
    espera_total: float = 0.0  # segundos esperados por límites de tasa (HTTP 429/503)
    dominios_inexistentes: int = 0
    derivados_evaluados: int = 0
    robots_detalle: str = ""
    espera_limitador: float = 0.0  # segundos esperados por cortesía entre navegaciones al mismo sitio
    telemetria: list = field(default_factory=list)  # una fila (dict) por página procesada: tiempos por fase y señales de salud
    incidencias_tipo: dict = field(default_factory=dict)  # tipo -> cantidad (se cuenta siempre; solo se guarda con consentimiento)
    modulos_t: dict = field(default_factory=dict)  # tr_id -> [ejecuciones, ms_total, ms_max, fallos]
    t_inicio: float = 0.0
    t_fin: float = 0.0
    # --- resultados
    n_ok: int = 0
    info: dict = field(default_factory=dict)
    puntaje: float | None = None
    esfuerzo: float | None = None
    estrellas: float | None = None
    cobertura: float | None = None  # % del peso de los criterios que pudo evaluarse (el resto falló o no tiene evaluación)
    excluidos: list = field(default_factory=list)  # (tr_id, motivo)
    estado: str = "pendiente"
    mas_repetido: str = "-"
    mas_grave: str = "-"
