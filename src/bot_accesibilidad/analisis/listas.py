"""Listas de palabras y patrones que el bot busca en el HTML (y en el código de la página) para detectar señales de cumplimiento o incumplimiento.

Las listas viven en `datos/listas_deteccion.toml` (ver docs/listas_deteccion.md) y se pueden ajustar sin tocar el código:
- globalmente, con un archivo propio (`listas_personalizadas.toml` en la carpeta de trabajo o `--listas ARCHIVO`);
- por ámbito: una página, varias páginas, una sección, un dominio, varios dominios o un grupo con nombre;
- quitando valores con `accion = "excluir"`.

Cada `[[regla]]` tiene: id (nombre de la lista), tr, ambito, tipo, valores (una lista), accion, etiqueta y nota.
Tipos: `frase` (texto contenido), `palabra` (palabra o frase completa) y `regex` (expresión regular avanzada). Ninguno distingue mayúsculas ni
tildes: se escribe sin tilde y coincide con y sin ella. Cada `[[grupo]]` (nombre, ambitos) define un grupo reutilizable como `@nombre`.

Ámbito: un término o una lista de términos (coincide si lo hace alguno, salvo que coincida uno con `!`):
  *                          todo         ejemplo.cl                el dominio y sus subdominios
  *.ejemplo.cl               solo subdominios                      https://ejemplo.cl/a/pagina   una página exacta
  ejemplo.cl/noticias/*      una sección (el `*` comodín abarca cualquier texto)
  regex:expresión            expresión regular sobre la dirección completa
  @grupo                     un grupo definido en el mismo archivo                !término   excluye lo que coincida
"""
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib

TIPOS = ("frase", "palabra", "regex")
ACCIONES = ("agregar", "excluir")
NUNCA = "(?!)"  # expresión que no coincide con nada (lista vacía)
_VOCALES = {"a": "aá", "e": "eé", "i": "ií", "o": "oó", "u": "uúü"}
_SIN_TILDE = str.maketrans("áéíóúüÁÉÍÓÚÜ", "aeiouuAEIOUU")
_TOKEN = re.compile(r"\{\{(lista|pares|num):([a-z_0-9]+)\}\}")


class ErrorListas(Exception):
    """Archivo de listas inválido."""


def _letra(c):
    """Una letra literal pasa a aceptarse con y sin tilde."""
    base = c.lower().translate(_SIN_TILDE)
    if base in _VOCALES:
        return f"[{_VOCALES[base]}]"
    return "[nñ]" if c.lower() == "ñ" else c


def _plegar_regex(fuente):
    """Hace insensible a tildes una expresión regular: las vocales literales pasan a clases [aá]; escapes (\\d, \\b) y clases ([...]) se respetan."""
    salida, i = [], 0
    while i < len(fuente):
        c = fuente[i]
        if c == "\\":
            salida.append(fuente[i:i + 2]); i += 2
        elif c == "[":
            j = i + 1
            if j < len(fuente) and fuente[j] == "^":
                j += 1
            if j < len(fuente) and fuente[j] == "]":
                j += 1
            while j < len(fuente) and fuente[j] != "]":
                j += 2 if fuente[j] == "\\" else 1
            salida.append(fuente[i:j + 1]); i = j + 1
        elif c == "{":  # cuantificador {n,m}
            j = fuente.find("}", i)
            salida.append(fuente[i:j + 1]); i = j + 1
        else:
            salida.append(_letra(c)); i += 1
    return "".join(salida)


def _a_regex(tipo, valor):
    """Convierte una entrada a texto de expresión regular compatible con JavaScript y con Python."""
    if tipo == "regex":
        return _plegar_regex(valor)
    texto = "".join(r"\s+" if c.isspace() else (_letra(c) if c.isalpha() else re.escape(c)) for c in valor)
    # límites de palabra que reconocen letras con tilde (\b de JavaScript solo conoce ASCII y fallaría tras «í» o «ó»)
    return rf"(?<![A-Za-zÀ-ÿ0-9_])(?:{texto})(?![A-Za-zÀ-ÿ0-9_])" if tipo == "palabra" else texto


def _texto(valor, donde):
    if not isinstance(valor, str) or not valor.strip():
        raise ErrorListas(f"{donde}: se esperaba un texto no vacío")
    return valor.strip()


def _lista_de_textos(valor, donde):
    """Acepta un texto o una lista de textos."""
    if isinstance(valor, str):
        valor = [valor]
    if not isinstance(valor, list) or not valor:
        raise ErrorListas(f"{donde}: se esperaba un texto o una lista de textos")
    return [_texto(v, donde) for v in valor]


def _leer(ruta):
    """Lee un archivo TOML de listas y lo expande a una fila por valor (lista, tipo, valor, etiqueta, ambito, accion, tr, nota)."""
    try:
        crudo = Path(ruta).read_bytes().decode("utf-8-sig")
        datos = tomllib.loads(crudo)
    except OSError as e:
        raise ErrorListas(f"No se pudo leer {ruta}: {e}") from e
    except UnicodeDecodeError as e:
        raise ErrorListas(f"{ruta}: el archivo debe guardarse en codificación UTF-8") from e
    except tomllib.TOMLDecodeError as e:
        raise ErrorListas(f"{ruta}: formato inválido ({e})") from e
    desconocidas = set(datos) - {"regla", "grupo", "umbral"}
    if desconocidas:
        raise ErrorListas(f"{ruta}: secciones desconocidas: {', '.join(sorted(desconocidas))} (use [[regla]], [[grupo]] y [[umbral]])")
    filas = []
    for n, g in enumerate(datos.get("grupo", []), 1):
        donde = f"{ruta}, [[grupo]] n.º {n}"
        nombre = _texto(g.get("nombre"), donde + ", «nombre»").lstrip("@")
        filas.append(dict(lista="@" + nombre, tipo="ambito", valor="; ".join(_lista_de_textos(g.get("ambitos"), donde + ", «ambitos»")),
                          etiqueta="", ambito="*", accion="agregar", tr="", nota=""))
    for n, u in enumerate(datos.get("umbral", []), 1):  # número ajustable (p. ej. largo máximo de un texto corto)
        donde = f"{ruta}, [[umbral]] n.º {n}" + (f" ({u['id']})" if isinstance(u.get("id"), str) else "")
        valor = u.get("valor")
        if isinstance(valor, bool) or not isinstance(valor, (int, float)):
            raise ErrorListas(f"{donde}: «valor» debe ser un número")
        filas.append(dict(lista=_texto(u.get("id"), donde + ", «id»"), tipo="numero", valor=repr(valor),
                          etiqueta="", ambito="; ".join(_lista_de_textos(u.get("ambito", "*"), donde + ", «ambito»")), accion="agregar",
                          tr=", ".join(_lista_de_textos(u["tr"], donde + ", «tr»")) if "tr" in u else "", nota=str(u.get("nota", ""))))
    for n, r in enumerate(datos.get("regla", []), 1):
        donde = f"{ruta}, [[regla]] n.º {n}" + (f" ({r['id']})" if isinstance(r.get("id"), str) else "")
        lista, tipo = _texto(r.get("id"), donde + ", «id»"), r.get("tipo", "")
        accion = r.get("accion", "agregar")
        if tipo not in TIPOS:
            raise ErrorListas(f"{donde}: «tipo» debe ser {', '.join(TIPOS)}")
        if accion not in ACCIONES:
            raise ErrorListas(f"{donde}: «accion» debe ser {', '.join(ACCIONES)}")
        ambito = "; ".join(_lista_de_textos(r.get("ambito", "*"), donde + ", «ambito»"))
        tr = ", ".join(_lista_de_textos(r["tr"], donde + ", «tr»")) if "tr" in r else ""
        for valor in _lista_de_textos(r.get("valores"), donde + ", «valores»"):
            if tipo == "regex":
                try:
                    re.compile(valor)
                except re.error as e:
                    raise ErrorListas(f"{donde}: expresión regular inválida «{valor}» ({e})") from e
            filas.append(dict(lista=lista, tipo=tipo, valor=valor, etiqueta=str(r.get("etiqueta", "")), ambito=ambito, accion=accion,
                              tr=tr, nota=str(r.get("nota", ""))))
    return filas


# ------------------------------------------------------------------ ámbitos
def _normalizar(url, con_consulta=False):
    d = urlsplit(url if "://" in url else "https://" + url)
    host = (d.hostname or "").lower().removeprefix("www.")
    ruta = d.path.rstrip("/") or ""
    return host, f"{host}{ruta}" + (f"?{d.query}" if con_consulta and d.query else "")


def _glob(patron):
    return re.compile("^" + ".*".join(re.escape(x) for x in patron.split("*")) + "$", re.I)


def _coincide(termino, url, grupos, vistos=()):
    """¿La dirección cae dentro de este término de ámbito?"""
    host, _ = _normalizar(url)
    if termino == "*":
        return True
    if termino.startswith("@"):
        if termino in vistos:
            return False
        return any(_coincide(t, url, grupos, vistos + (termino,)) for t in grupos.get(termino, []))
    if termino.lower().startswith("regex:"):
        return bool(re.search(termino[6:], url, re.I))
    if "/" in termino or "?" in termino:  # página o sección
        clave = _normalizar(termino, "?" in termino)[1]
        return bool(_glob(clave).match(_normalizar(url, "?" in termino)[1]))
    d = termino.lower().removeprefix("www.")
    if d.startswith("*."):
        return host.endswith(d[1:])
    return host == d or host.endswith("." + d)


def _divide(ambito):
    return [t.strip() for t in ambito.split(";") if t.strip()]


def en_ambito(ambito, url, grupos=None):
    """True si la dirección cae dentro del ámbito (términos separados por «;»; «!» excluye)."""
    grupos = grupos or {}
    terminos = _divide(ambito) or ["*"]
    positivos = [t for t in terminos if not t.startswith("!")]
    if any(_coincide(t[1:], url, grupos) for t in terminos if t.startswith("!")):
        return False
    return not positivos or any(_coincide(t, url, grupos) for t in positivos)


class Listas:
    """Conjunto de listas cargado una vez por ejecución; `para(host)` entrega la vista de un sitio."""

    def __init__(self, filas):
        self.filas = filas

    def para(self, url=""):
        """Vista de las listas para una dirección (también acepta solo el dominio)."""
        grupos = {f["lista"]: _divide(f["valor"]) for f in self.filas if f["lista"].startswith("@")}
        filas = [f for f in self.filas if not f["lista"].startswith("@") and en_ambito(f["ambito"], url, grupos)]
        quitar = {(f["lista"], f["valor"].lower()) for f in filas if f["accion"] == "excluir"}
        return Vista([f for f in filas if f["accion"] == "agregar" and (f["lista"], f["valor"].lower()) not in quitar])

    def nombres(self):
        return sorted({f["lista"] for f in self.filas if not f["lista"].startswith("@") and f["tipo"] != "numero"})

    def umbrales(self):
        return sorted({f["lista"] for f in self.filas if f["tipo"] == "numero"})


class Vista:
    """Listas vigentes para un sitio."""

    def __init__(self, filas):
        self.filas = filas

    def entradas(self, nombre):
        return [f for f in self.filas if f["lista"] == nombre]

    def fuente(self, nombre):
        e = [f for f in self.entradas(nombre) if f["tipo"] != "numero"]
        return "|".join(_a_regex(f["tipo"], f["valor"]) for f in e) if e else NUNCA

    def regex(self, nombre):
        """Expresión regular de Python (sin distinguir mayúsculas)."""
        return re.compile(self.fuente(nombre), re.I)

    def js_regex(self, nombre):
        return f"new RegExp({json.dumps(self.fuente(nombre))}, 'i')"

    def js_pares(self, nombre):
        """Arreglo JavaScript [[regex, etiqueta], ...] (p. ej. proveedores de video)."""
        return "[" + ", ".join(f"[new RegExp({json.dumps(_a_regex(f['tipo'], f['valor']))}, 'i'), {json.dumps(f['etiqueta'] or f['valor'])}]"
                               for f in self.entradas(nombre)) + "]"

    def numero(self, nombre):
        """Umbral numérico vigente (el último definido gana: el archivo propio se lee después del distribuido)."""
        e = [f for f in self.filas if f["lista"] == nombre and f["tipo"] == "numero"]
        if not e:
            raise ErrorListas(f"No hay un umbral «{nombre}» definido")
        return json.loads(e[-1]["valor"])

    def aplicar(self, codigo):
        """Reemplaza {{lista:nombre}}, {{pares:nombre}} y {{num:nombre}} del código JavaScript por los valores vigentes."""
        def cambia(m):
            if m.group(1) == "lista":
                return self.js_regex(m.group(2))
            return self.js_pares(m.group(2)) if m.group(1) == "pares" else json.dumps(self.numero(m.group(2)))
        return _TOKEN.sub(cambia, codigo)


def cargar(ruta_base, ruta_extra=None, ruta_umbrales=None):
    """Lee las listas distribuidas (y sus umbrales) y, si existe, el archivo propio de la persona usuaria."""
    filas = _leer(ruta_base)
    if ruta_umbrales:
        filas += _leer(ruta_umbrales)
    if ruta_extra and Path(ruta_extra).is_file():
        filas += _leer(ruta_extra)
    return Listas(filas)


def de(page, ctx=None):
    """Vista de listas del sitio de la página (con el contexto de la ejecución si existe; si no, solo las distribuidas)."""
    if ctx is not None and getattr(ctx, "listas", None) is not None:
        return ctx.listas.para(page.url)
    return _base().para(page.url)


def de_sitio(url, listas=None):
    """Vista de listas para un sitio completo (con las listas de la ejecución si existen; si no, solo las distribuidas)."""
    return (listas or _base()).para(url)


_cache = {}


def _base():
    from bot_accesibilidad import config
    if "base" not in _cache:
        _cache["base"] = cargar(config.RUTA_LISTAS, None, config.RUTA_UMBRALES)
    return _cache["base"]
