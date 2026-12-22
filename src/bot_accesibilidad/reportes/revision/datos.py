"""Construye, a partir de los resultados de un sitio, los elementos que una persona debe revisar y los datos para recalcular el puntaje."""
from dataclasses import dataclass, field

VEREDICTOS = ("Cumple", "No cumple", "No aplica", "No se pudo verificar")
MAX_FILAS_POR_CRITERIO = 15  # agrupaciones por criterio y sitio; el resto se resume en una fila «Otros»
GENERICA = "El bot no pudo decidir este criterio por sí solo: requiere su juicio sobre la página o el sitio."


@dataclass
class Item:
    id: str
    tr: str
    senal: str
    donde: str
    selector: str = ""
    html: str = ""
    paginas: list = field(default_factory=list)  # índices (1..n) de las páginas del sitio afectadas
    genericas: bool = False


@dataclass
class DatosRevision:
    sitio: object  # Sitio
    items: list = field(default_factory=list)
    urls: list = field(default_factory=list)  # URL de cada página evaluada (índice 0 = página 1)
    estados: dict = field(default_factory=dict)  # (n_pagina, tr) -> estado original, solo criterios con items
    por_tr: dict = field(default_factory=dict)  # tr -> [Item] en orden
    recortados: dict = field(default_factory=dict)  # tr -> cuántas agrupaciones se resumieron en «Otros»


def clave_pagina(n, tr):
    """Clave corta (las fórmulas de las hojas de cálculo no admiten textos de más de 255 caracteres)."""
    return f"P{n}-{tr}"


def construir(S, matriz):
    """Elementos a revisar de un sitio: candidatos señalados por el bot y, si no hay ninguno, una fila genérica por criterio."""
    d = DatosRevision(S, urls=[p.url for p in S.paginas])
    indice = {u: i + 1 for i, u in enumerate(d.urls)}
    n = 0
    for m in matriz:
        tr, info = m["id"], S.info.get(m["id"])
        if not info or not ("f" in info or info["pendiente"]) or not (info["sujeto"] or info["por_revisar"]):
            continue
        grupos = {}
        for h in info["por_revisar"]:
            g = grupos.setdefault((h.descripcion, h.selector or h.ubicacion or ""), {"h": h, "pags": []})
            if indice[h.url] not in g["pags"]:
                g["pags"].append(indice[h.url])
        lista = []
        if grupos:
            ordenados = sorted(grupos.values(), key=lambda g: -len(g["pags"]))
            visibles, resto = ordenados[:MAX_FILAS_POR_CRITERIO - 1], ordenados[MAX_FILAS_POR_CRITERIO - 1:]
            if len(ordenados) <= MAX_FILAS_POR_CRITERIO:
                visibles, resto = ordenados, []
            for g in visibles:
                h = g["h"]
                lista.append(Item("", tr, h.descripcion + (f" {h.detalle}" if h.detalle else ""), h.ubicacion or "No determinada",
                                  h.selector or "", (h.fragmento or "")[:300], sorted(g["pags"])))
            if resto:
                d.recortados[tr] = len(resto)
                pags = sorted({p for g in resto for p in g["pags"]})
                lista.append(
                    Item("", tr, f"Otros {len(resto)} elementos con señales parecidas (se omiten para limitar la extensión).",
                         "Varias ubicaciones; consulte la base de datos de la ejecución.", paginas=pags))
        else:
            pags = [i + 1 for i, p in enumerate(S.paginas) if p.res[tr].resultado == "sin_infraccion"]
            if not pags:
                continue
            lista.append(Item("", tr, GENERICA, "Toda la página (o el sitio)", paginas=pags, genericas=True))
        for it in lista:
            n += 1
            it.id = f"R-{n:03d}"
            d.items.append(it)
        d.por_tr[tr] = lista
        for i, p in enumerate(S.paginas):
            d.estados[(i + 1, tr)] = p.res[tr].resultado
    return d
