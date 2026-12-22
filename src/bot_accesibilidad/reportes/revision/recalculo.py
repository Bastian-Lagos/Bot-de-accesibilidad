"""Recálculo del puntaje de un sitio a partir de los veredictos de la revisión manual (réplica exacta de las fórmulas de la hoja de cálculo)."""
from dataclasses import dataclass, field

from bot_accesibilidad.analisis.puntuacion import estrellas as calcular_estrellas
from bot_accesibilidad.reportes.revision.datos import VEREDICTOS


@dataclass
class Modelo:
    """Datos fijos de la hoja de cálculo: criterios (tr, puntaje, esfuerzo, N, A, categoría), elementos, vínculos elemento-página y estados de página."""
    criterios: list
    items: dict  # id -> tr
    vinculos: list  # (id de elemento, clave de página)
    paginas: dict  # clave de página -> (tr, estado original)


@dataclass
class Resultado:
    puntaje: float | None
    esfuerzo: float | None
    estrellas: float | None
    revisados: int = 0
    desacuerdos: int = 0
    pendientes: int = 0
    finales: dict = field(default_factory=dict)
    estados: dict = field(default_factory=dict)  # clave de página -> estado actualizado
    cambios: list = field(default_factory=list)  # (clave, estado original, estado actualizado)


def veredicto_final(v1, v2):
    """Mismo criterio que la columna «Veredicto final»: si los dos revisores difieren no se aplica ninguno."""
    v1, v2 = v1 or "", v2 or ""
    if v1 and v2 and v1 != v2:
        return "Desacuerdo"
    return v1 or v2


def estado_actualizado(original, n, no_cumple, no_aplica):
    if original != "sin_infraccion":
        return original
    if no_cumple > 0:
        return "infraccion"
    if n > 0 and no_aplica == n:
        return "no_aplicable"
    return original


def calcular(modelo, veredictos=None):
    """veredictos: {id: (veredicto revisor 1, veredicto revisor 2)}. Sin veredictos devuelve el puntaje original."""
    veredictos = veredictos or {}
    finales = {i: veredicto_final(*veredictos.get(i, ("", ""))) for i in modelo.items}
    por_clave = {}
    for item, clave in modelo.vinculos:
        por_clave.setdefault(clave, []).append(finales.get(item, ""))
    estados, cambios = {}, []
    for clave, (tr, original) in modelo.paginas.items():
        fs = por_clave.get(clave, [])
        nuevo = estado_actualizado(original, len(fs), fs.count("No cumple"), fs.count("No aplica"))
        estados[clave] = nuevo
        if nuevo != original:
            cambios.append((clave, original, nuevo))
    num_p = den_p = num_e = den_e = 0.0
    for tr, P, E, N, A, cat in modelo.criterios:
        pag = [(o, estados[c]) for c, (t, o) in modelo.paginas.items() if t == tr]
        if cat == "A":  # solo cuentan las páginas con infracción: «No cumple» suma una, lo demás no cambia nada
            n_act, a_act = N + sum(o == "sin_infraccion" and a == "infraccion" for o, a in pag), A
        else:
            n_act = N - sum(o == "sin_infraccion" and a == "no_aplicable" for o, a in pag)
            a_act = A - sum(o == "sin_infraccion" and a in ("infraccion", "no_aplicable") for o, a in pag)
        if n_act > 0:
            f = a_act / n_act
            num_p += P * f; den_p += P; num_e += E * (1 - f); den_e += E
    puntaje = 100 * num_p / den_p if den_p else None
    esfuerzo = 100 * num_e / den_e if den_e else None
    resultado = [f for f in finales.values()]
    desacuerdos = resultado.count("Desacuerdo")
    revisados = sum(1 for f in resultado if f in VEREDICTOS)
    return Resultado(puntaje, esfuerzo, calcular_estrellas(puntaje, esfuerzo), revisados, desacuerdos,
                     len(resultado) - revisados - desacuerdos, finales, estados, cambios)
