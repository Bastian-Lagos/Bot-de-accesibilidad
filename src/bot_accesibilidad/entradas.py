"""Entradas del usuario: direcciones de los sitios (en la línea de comandos o en un archivo CSV/TXT) y validación."""
import csv
import logging
from pathlib import Path

from bot_accesibilidad import config
from bot_accesibilidad.rastreo.alcance import host, normalizar, sin_www, url_valida

log = logging.getLogger(__name__)


class ErrorParametro(Exception):
    pass


def leer_lista(ruta):
    p = Path(ruta)
    if not p.is_file():
        raise ErrorParametro(f"--lista: el archivo no existe: {ruta}")
    if p.suffix.lower() not in (".csv", ".txt"):
        raise ErrorParametro("--lista: formato no admitido (se espera .csv o .txt)")
    entradas = []
    if p.suffix.lower() == ".csv":
        with open(p, encoding="utf-8-sig") as fh:
            for i, f in enumerate(csv.DictReader(fh), start=2):
                entradas.append((i, (f.get("url") or "").strip(), (f.get("nombre") or "").strip()))
    else:
        for i, l in enumerate(p.read_text(encoding="utf-8").splitlines(), start=1):
            if l.strip() and not l.strip().startswith("#"):
                entradas.append((i, l.strip(), ""))
    sitios = []
    for i, u, n in entradas:
        if url_valida(u):
            sitios.append((n, u))
        else:
            log.warning(f"{p.name}, línea {i}: dirección inválida ({u!r}); se omite")
    return sitios


def construir_sitios(a):
    """Devuelve la lista [(nombre, url)] sin duplicados; sin direcciones ni lista, usa los sitios por defecto."""
    for u in a.urls:
        if not url_valida(u):
            raise ErrorParametro(f"Dirección inválida: {u!r} (debe ser absoluta, con http o https)")
    sitios = [("", u) for u in a.urls]
    if a.lista:
        sitios += leer_lista(a.lista)
    if not a.urls and not a.lista:
        log.info("No se indicaron sitios: se evalúan los 10 sitios por defecto")
        sitios = list(config.SITIOS_POR_DEFECTO)
    vistos, out = set(), []
    for n, u in sitios:
        k = normalizar(u)
        if k not in vistos:
            vistos.add(k)
            out.append((n or sin_www(host(u)), u))
    if not out:
        raise ErrorParametro("Debe indicar al menos una dirección válida o --lista")
    for campo in ("max_paginas", "max_subdominios", "max_por_patron"):
        if getattr(a, campo) < 1:
            raise ErrorParametro(f"--{campo.replace('_', '-')} debe ser un entero positivo")
    return out
