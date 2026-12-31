# Arquitectura

## Capas y regla de dependencias

```
cli / ejecucion ──► rastreo ──► analisis ──► (modulos)
      │                │            │
      │                ├──► capturas│
      ├──► reportes ◄──┘            │
      └──► db ◄─────────────────────┘ (solo la capa de ejecución escribe en la base)
```
- `analisis` no conoce la base de datos, el rastreo ni los reportes: recibe una página de Playwright y devuelve resultados (`modelos.py`).
- `db/repositorio.py` es la única capa que conoce el SQL de una ejecución. El esquema y las migraciones viven en `db/esquema.py`.
- `cli.py` solo habla con el usuario; `ejecucion.py` orquesta el caso de uso «evaluar».

## Mapa de carpetas

| Carpeta | Responsabilidad |
|---|---|
| `entorno/` | Verificar e instalar dependencias (`verificador.py`); preferencias y consentimiento de métricas en `.env` (`preferencias.py`). |
| `db/` | Esquema v5, verificación y migración con permiso (idempotente) (`conexion.py`), escritura (`repositorio.py`), métricas y CSV (`metricas.py`). |
| `rastreo/` | Alcance y patrones de URL (`alcance.py`), `robots.txt` (`robots.py`), ritmo (`ritmo.py`), recorrido de sitios (`navegador.py`). |
| `analisis/` | Matriz (`matriz.py`), axe-core (`axe.py`), ubicación «dónde está» (`ubicacion.py`), consolidación y puntuación. |
| `analisis/modulos/` | Módulos propios por criterio, **un archivo por pauta SENADIS dentro de una carpeta por principio**. |
| `capturas/` | Capturas con resaltado, límites de tamaño y verificación de la imagen. |
| `reportes/` | Componentes compartidos, reporte por sitio y reporte unificado con índice. |
| `reportes/revision/` | Revisión manual: elementos a revisar (`datos.py`), manual en PDF accesible con Chromium (`pdf.py`), hoja de cálculo con fórmulas (`xlsx.py`), recálculo en Python idéntico a las fórmulas (`recalculo.py`) y comando `revisar` (`comando.py`). |
| `logs/` | Configuración central del registro de actividad. |
| `datos/` | Matriz de trazabilidad, axe-core, idioma de axe-core e imágenes de estrellas. |

## Módulos propios: por qué una pauta por archivo

Los 60 criterios de la matriz tienen hoy alguna evaluación automática (módulos propios y axe-core); ver `docs/criterios_implementados.md`. Los que comparan páginas (TR-28, 41, 42 y 43) se resuelven al terminar el recorrido del sitio, con la fase «sitio» de los módulos.
Un archivo por principio concentraría unas 17 funciones (con ayudantes compartidos, como la navegación por teclado) en cada uno;
un archivo por criterio sumaría más de 40 archivos. Agrupar por **pauta** deja entre 1 y 8 criterios por archivo, coincide con la
columna «Fuente» de la matriz (`Pauta x.y`) y mantiene juntos los ayudantes de criterios hermanos.

Los archivos se crean al implementar cada módulo (no se dejan vacíos). Plan:

| Archivo (dentro de `modulos/principio_N_.../`) | Criterios con módulo propio |
|---|---|
| `pauta_1_2_multimedia_dependiente_del_tiempo.py` | **TR-2 ✔**, **TR-3 ✔**, **TR-4 ✔**, **TR-5 ✔**, **TR-6 ✔** |
| `pauta_1_3_adaptable.py` | TR-7, TR-8, TR-9, TR-10 |
| `pauta_1_4_distinguible.py` | TR-11, **TR-12 ✔**, TR-14, **TR-15 ✔**, TR-16, TR-17, **TR-18 ✔**, TR-54 |
| `pauta_2_1_accesible_por_teclado.py` | **TR-19 ✔**, **TR-20 ✔**, **TR-21 ✔**, **TR-59 ✔** |
| `pauta_2_2_tiempo_suficiente.py` | **TR-22 ✔**, **TR-23 ✔** |
| `pauta_2_3_convulsiones.py` | **TR-24 ✔** |
| `pauta_2_4_navegable.py` | **TR-27 ✔**, TR-28 (nivel sitio), **TR-30 ✔**, **TR-31 ✔** |
| `pauta_2_5_modalidades_de_entrada.py` | TR-32, TR-33, TR-35, TR-36, **TR-60 ✔** (TR-37 se evalúa con la regla `target-size` de axe-core) |
| `pauta_3_2_predecible.py` | **TR-39 ✔**, **TR-40 ✔**, TR-41, TR-42, TR-43, TR-57 |
| `pauta_3_3_asistencia_en_la_entrada.py` | TR-44, TR-46, TR-47, TR-49 |
| `pauta_4_1_compatible.py` | TR-52 |

Las pautas 1.1 y 3.1 no necesitan módulo propio (las cubre axe-core). ✔ = ya implementado.

## Cómo agregar un módulo

1. Abra (o cree) el archivo de la pauta del criterio, p. ej. `modulos/principio_2_operable/pauta_2_4_navegable.py`.
2. Escriba una función que reciba la página y devuelva `(resultado, [Hallazgo, ...])`, decorada con el criterio:

```python
from bot_accesibilidad.analisis.modulos import criterio
from bot_accesibilidad.modelos import Hallazgo

@criterio("TR-27")                    # fase="final" si el módulo altera la página; fase="sitio" si compara páginas (recibe (paginas, vista))
def mi_criterio(page):
    ...
    return "sin_infraccion", []       # o "infraccion", [Hallazgo(tipo="violacion", regla=..., descripcion=..., selector=...)]
```
3. No hay que registrar nada más: `modulos/__init__.py` descubre los archivos automáticamente. Agregue una prueba en `tests/`.

`resultado` es uno de `infraccion`, `sin_infraccion`, `no_aplicable`, `no_evaluable`. Si el módulo lanza una excepción, el criterio queda
no evaluable, el error se registra y la ejecución continúa.

## Interacción segura con la página

Los módulos que interactúan (teclado y puntero) comparten tres piezas en `analisis/`: `teclado.py` (un solo recorrido con Tab por página,
memorizado en el `Contexto`), `proteccion.py` (bloquea navegaciones y envíos de datos mientras se interactúa) y `vigilante.py` (cronómetro
por página con aviso a los 60 s y salto opcional). Todas las pruebas de interacción pulsan únicamente Tab, Shift+Tab y Escape y mueven el
puntero: nunca Enter, espacio ni clics. Los módulos reciben el contexto como segundo argumento y deben consultar `ctx.debe_saltar()` en
sus bucles largos.

## Flujo de una ejecución

`cli` → `ejecucion.ejecutar`: valida la carpeta de salida y arma el registro → construye la lista de sitios → verifica el entorno →
verifica/crea la base (con permiso) → carga la matriz y axe-core → decide sobre las métricas (`.env`) → para cada sitio, `Rastreador`
recorre las páginas y, en cada una, `consolidacion.analizar_pagina` ejecuta axe-core, los módulos de la fase «escritorio», las
ubicaciones, las capturas y los módulos de la fase «final», y guarda la huella de la página (`analisis/modulos/huella.py`) → al terminar el recorrido, los módulos de la fase «sitio» comparan las huellas (TR-28, 41, 42 y 43) y completan los resultados de cada página → se guardan los resultados → reportes, guía de revisión manual y métricas.

## Base de datos

Tablas: `ejecucion`, `sitio_ejecucion`, `pagina`, `resultado_criterio`, `hallazgo` (resultados) y `metrica_ejecucion`, `metrica_sitio`,
`incidencia` (métricas, solo con consentimiento) y `revision_sitio`, `revision_veredicto` (revisiones manuales registradas con `bot-accesibilidad revisar`). El esquema lleva su versión en `PRAGMA user_version`; al iniciar, el bot verifica la base y,
si falta o es antigua, pide permiso antes de crearla o migrarla.

## Red y seguridad de los módulos propios

El bot no hace peticiones propias fuera de la navegación: ningún módulo descarga archivos (subtítulos, medios, hojas de estilo ni otros) ni
usa `fetch`, `XMLHttpRequest` ni clientes HTTP. Solo se cargan las páginas visitadas y lo que ellas mismas piden al cargar, y esas
peticiones pasan por el control de alcance, `robots.txt` y ritmo. Una prueba automática (`test_el_modulo_de_multimedia_no_contiene_descargas_de_archivos`)
impide reintroducir descargas en el módulo de multimedia. Lo que requiere abrir un archivo (por ejemplo, el texto de unos subtítulos)
queda como elemento de la revisión manual, que lo comprueba una persona.

## Listas de detección

`analisis/listas.py` carga `datos/listas_deteccion.toml` (más el archivo propio de la persona usuaria) y entrega a cada módulo la vista de listas
de la dirección que analiza (`listas.de(page, ctx)`). El JavaScript de los módulos usa marcas `{{lista:nombre}}` `{{pares:nombre}}` y `{{num:nombre}}` (umbrales de `datos/umbrales_deteccion.toml`), que se reemplazan por
expresiones regulares o números antes de evaluar; las listas de Python usan `vista.regex(nombre)`. Ver `docs/listas_deteccion.md`.

## Categorías de criterios

`datos/categorias_criterios.csv` clasifica los 60 criterios: **A** (solo con juicio humano), **B** (cobertura automática parcial) y **C**
(automático). En A, `puntuacion.agregar_sitio` cuenta únicamente las páginas con infracción (N = páginas con infracción, A = 0); sin infracciones
el criterio es «pendiente_revision» y queda fuera del puntaje. La hoja de revisión y `recalculo.py` usan la misma regla, por lo que «Cumple» y
«No aplica» no modifican un criterio A, y ningún conjunto de veredictos puede aumentar el puntaje.

## Regla de certeza: qué va al reporte principal y qué a la revisión manual

Un hallazgo `violacion` exige evidencia objetiva (por ejemplo, un `<video>` propio sin ninguna pista de subtítulos) y va al reporte principal.
Un hallazgo `incompleto` es un candidato que una persona debe confirmar y va a la revisión manual; lo mismo vale para los criterios
«sujetos a revisión» sin candidato concreto, que reciben una fila general. La revisión manual es obligatoria; unir sus veredictos al reporte automático
es opcional y se hace con `bot-accesibilidad revisar`.
