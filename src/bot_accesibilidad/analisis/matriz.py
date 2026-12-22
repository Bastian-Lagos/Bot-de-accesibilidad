"""Matriz de trazabilidad (SENADIS -> WCAG 2.2), verificación de archivos de datos y referencias por criterio."""
import csv
import hashlib
import re
from pathlib import Path

AXE_SHA256 = "b511cd9dec01c76f4b2ad1723b66b6db37d4c2eb4ed199076e1829d9ee7b75e3"  # axe-core 4.10.2
AXE_ES_SHA256 = "c25e489d1883af7c83df95a0acebd599c3b841e36eb0224c61bebc6635f11e2b"  # locales/es.json de axe-core 4.10.2


ETIQUETAS_CATEGORIA = {"A": "Requiere revisión (ver Manual de revisión)", "B": "Parcial (Se recomienda revisión)", "C": "Automático"}


def cargar_categorias(ruta):
    """{tr_id: A|B|C}. A: solo con juicio humano (el bot no declara que cumple; fuera del puntaje salvo infracciones);
    B: cobertura automática parcial (puntaje del bot, revisión recomendada); C: automático."""
    ruta = Path(ruta)
    if not ruta.is_file():
        return {}
    with open(ruta, encoding="utf-8") as fh:
        return {f["id"]: f["categoria"] for f in csv.DictReader(fh)}


def cargar_matriz(ruta, ruta_categorias=None):
    """Devuelve (criterios, sha256). Rechaza matrices incompletas o cuyos puntajes no sumen 100."""
    ruta = Path(ruta)
    if not ruta.exists():
        raise ValueError(f"No existe la matriz de trazabilidad: {ruta}")
    with open(ruta, encoding="utf-8") as fh:
        filas = list(csv.DictReader(fh))
    if len(filas) != 60:
        raise ValueError(f"La matriz debe tener 60 criterios (tiene {len(filas)})")
    categorias = cargar_categorias(ruta_categorias or ruta.parent / "categorias_criterios.csv")
    for f in filas:
        if not all(f.get(k) for k in ("id", "fuente", "exigencia", "referencia_wcag", "nivel", "via_verificacion")):
            raise ValueError(f"Campos incompletos en {f.get('id')}")
        f["puntaje"], f["esfuerzo"] = float(f["puntaje"]), float(f["esfuerzo"])
        f["wcag"] = f["referencia_wcag"].split()[0]  # "1.4.3 Contraste" -> "1.4.3"
        f["categoria"] = categorias.get(f["id"], "C")
    for campo in ("puntaje", "esfuerzo"):
        if abs(sum(f[campo] for f in filas) - 100) > 0.05:
            raise ValueError(f"Los valores de '{campo}' no suman 100")
    return filas, hashlib.sha256(ruta.read_bytes()).hexdigest()


def cargar_explicaciones(ruta):
    """{tr_id: (que_es, por_que_importa, alcance, que_verificar)}: descripciones en lenguaje simple, qué no verifica la evaluación
    automática y, dicho en positivo, qué debe comprobar una persona."""
    ruta = Path(ruta)
    if not ruta.is_file():
        return {}
    with open(ruta, encoding="utf-8") as fh:
        return {f["id"]: (f["que_es"], f["por_que_importa"], f.get("alcance", ""), f.get("que_verificar", "")) for f in csv.DictReader(fh)}


def cargar_procedimientos(ruta):
    """{tr_id: {pasos: [..], cumple, no_cumple, no_aplica}} de la guía de revisión manual (los pasos van separados por « | »)."""
    with open(ruta, encoding="utf-8") as fh:
        return {f["id"]: {"pasos": [p.strip() for p in f["pasos"].split(" | ")], "cumple": f["cumple"], "no_cumple": f["no_cumple"],
                          "no_aplica": f["no_aplica"]} for f in csv.DictReader(fh)}


def cargar_herramientas(ruta):
    """[(herramienta, para_que, criterios)] recomendadas al final de la guía de revisión manual."""
    with open(ruta, encoding="utf-8") as fh:
        return [(f["herramienta"], f["para_que"], f["criterios"]) for f in csv.DictReader(fh)]


def verificar_axe(ruta):
    if hashlib.sha256(Path(ruta).read_bytes()).hexdigest() != AXE_SHA256:
        raise ValueError("La copia local de axe-core no coincide con el resumen esperado")


def verificar_axe_es(ruta):
    if hashlib.sha256(Path(ruta).read_bytes()).hexdigest() != AXE_ES_SHA256:
        raise ValueError("El archivo de idioma de axe-core (axe_es.json) no coincide con el resumen esperado")


def tiene_manual(via):
    v = via.lower()
    return "manual" in v or "verificacion" in v or "verificación" in v


# ----------------------------------------------------------------- referencias de cada criterio
SENADIS_URL = "https://www.senadis.gob.cl/descarga/i/7571/documento"
WCAG_URL = "https://www.w3.org/WAI/WCAG22/Understanding/"
WCAG_SLUGS = {
    "1.1.1": "non-text-content", "1.2.1": "audio-only-and-video-only-prerecorded", "1.2.2": "captions-prerecorded",
    "1.2.3": "audio-description-or-media-alternative-prerecorded", "1.2.4": "captions-live", "1.2.5": "audio-description-prerecorded",
    "1.3.1": "info-and-relationships", "1.3.2": "meaningful-sequence", "1.3.3": "sensory-characteristics", "1.3.4": "orientation",
    "1.3.5": "identify-input-purpose", "1.4.1": "use-of-color", "1.4.2": "audio-control", "1.4.3": "contrast-minimum",
    "1.4.4": "resize-text", "1.4.5": "images-of-text", "1.4.6": "contrast-enhanced", "1.4.10": "reflow", "1.4.11": "non-text-contrast",
    "1.4.12": "text-spacing", "1.4.13": "content-on-hover-or-focus", "2.1.1": "keyboard", "2.1.2": "no-keyboard-trap",
    "2.1.3": "keyboard-no-exception", "2.1.4": "character-key-shortcuts", "2.2.1": "timing-adjustable", "2.2.2": "pause-stop-hide",
    "2.3.1": "three-flashes-or-below-threshold", "2.4.1": "bypass-blocks", "2.4.2": "page-titled", "2.4.3": "focus-order",
    "2.4.4": "link-purpose-in-context", "2.4.5": "multiple-ways", "2.4.6": "headings-and-labels", "2.4.7": "focus-visible",
    "2.4.11": "focus-not-obscured-minimum", "2.5.1": "pointer-gestures", "2.5.2": "pointer-cancellation", "2.5.3": "label-in-name",
    "2.5.4": "motion-actuation", "2.5.5": "target-size-enhanced", "2.5.7": "dragging-movements", "2.5.8": "target-size-minimum",
    "3.1.1": "language-of-page", "3.1.2": "language-of-parts", "3.2.1": "on-focus", "3.2.2": "on-input", "3.2.3": "consistent-navigation",
    "3.2.4": "consistent-identification", "3.2.6": "consistent-help", "3.3.1": "error-identification", "3.3.2": "labels-or-instructions",
    "3.3.3": "error-suggestion", "3.3.4": "error-prevention-legal-financial-data", "3.3.9": "accessible-authentication-enhanced",
    "4.1.1": "parsing", "4.1.2": "name-role-value", "4.1.3": "status-messages"}
# Criterios cuya numeración o nombre en la guía SENADIS no coincide con WCAG 2.2: (texto, página) o None si no hay equivalente
WCAG_ESPECIAL = {"TR-31": ("2.4.13 Focus Appearance", "focus-appearance"),
                 "TR-48": ("3.3.8 Accessible Authentication (Minimum)", "accessible-authentication-minimum"),
                 "TR-49": ("3.3.7 Redundant Entry", "redundant-entry"), "TR-57": None}


def referencias(m):
    """Lista de (texto, url) del criterio: sección de la guía SENADIS (con su página) y página del criterio en WCAG 2.2."""
    pag = re.search(r"[Pp]agina\s+(\d+)", m["fuente"])
    refs = [(m["fuente"].replace("Pagina", "Página"), SENADIS_URL + (f"#page={pag.group(1)}" if pag else ""))]
    if m["id"] in WCAG_ESPECIAL:
        esp = WCAG_ESPECIAL[m["id"]]
        refs.append((f"WCAG 2.2 · {esp[0]}", WCAG_URL + esp[1]) if esp else ("Sin equivalente en WCAG 2.2", None))
    elif m["wcag"] in WCAG_SLUGS:
        refs.append((f"WCAG 2.2 · {m['referencia_wcag']}", WCAG_URL + WCAG_SLUGS[m["wcag"]]))
    return refs
