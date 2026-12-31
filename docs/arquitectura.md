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
| `db/` | Esquema v6, verificación y migración con permiso (idempotente) (`conexion.py`), escritura (`repositorio.py`), métricas de funcionamiento y Excel (`metricas.py`). |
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

## Robustez y alcance del análisis

- **Una página nunca pierde el sitio:** una falla durante el análisis de una página (navegación a mitad de la evaluación, excepción inesperada) se registra como incidencia, la página se reintenta y, si sigue fallando, se omite; el resto del recorrido continúa. El recorrido tiene además un presupuesto de tiempo por sitio (`--max-minutos-sitio`, `config.MINUTOS_MAX_SITIO`) y un tope de espera acumulada por límites de velocidad (`config.ESPERA_TOTAL_SITIO`).
- **Cortafuegos de red a prueba de fallos:** `Rastreador._filtrar` bloquea ante cualquier error inesperado (incluida una solicitud cuyo marco ya no existe).
- **Funciones nativas protegidas:** `analisis/escuchas.py` guarda una copia de las funciones nativas que usa el análisis (`Set`, `Array.prototype`, `Element.prototype.closest`, `JSON`, etc.) y `window.__botRestaurar()` las devuelve a su valor original si la página las reemplazó. Se llama antes de recolectar enlaces y antes de axe-core.
- **Aplicaciones que dibujan tarde:** tras la carga el bot espera a que el DOM deje de cambiar (`ESTABILIDAD_DOM_MS`, tope `ESTABILIDAD_MAX_MS`). Los enlaces se recolectan también dentro de componentes web abiertos (shadow DOM) y de marcos del mismo origen; axe-core se inyecta en cada marco.
- **Puntaje honesto:** `puntuacion.cobertura` calcula qué porcentaje del peso de los criterios pudo evaluarse. Bajo `config.COBERTURA_MIN` (70 %) el sitio queda «parcial» y el reporte lo advierte: un puntaje alto con muchos criterios sin evaluar es solo referencial.
- **Límites conocidos:** el contenido que se dibuja después de `ESTABILIDAD_MAX_MS`, los shadow DOM cerrados y los marcos de otro origen no se recorren. Una página con decenas de miles de elementos puede agotar el tope por página y quedar con criterios no evaluables (se refleja en la cobertura).

## Varios sitios a la vez

`rastreo/paralelo.py` reparte los sitios entre trabajadores (hilos). Cada trabajador crea su propio Playwright y su propio navegador (la API síncrona no se comparte entre hilos) y toma el siguiente sitio de una cola; cada sitio se recorre igual que antes. Lo compartido es seguro para varios hilos: `Repositorio` (cerrojo reentrante y conexión SQLite con `check_same_thread=False`), `LimitadorRitmo` (cada hilo reserva su turno por sitio) y el registro (`FiltroSitio` antepone `[sitio]`). Con un solo trabajador no se crean hilos: se usa el navegador ya iniciado. Ctrl+C activa un `Event` que cada recorrido revisa entre páginas. Con varios sitios a la vez no se escucha la tecla S del vigilante.

## Barra de progreso

`progreso.py`: `Progreso` calcula el avance (cada sitio en curso aporta como máximo el 80 % hasta terminar; total = promedio; nunca retrocede) y lo dibuja en una línea; `ManejadorConsola` borra y vuelve a dibujar la barra alrededor de cada mensaje del registro. Solo se activa con terminal interactiva.

## Métricas de funcionamiento

Responden «¿trabajó bien el bot en esta ejecución?», no «¿qué resultados dio?». Cada página registra su telemetría (`Sitio.telemetria`): tiempo total y por fase (navegación, estabilidad, axe-core, módulos, ubicaciones y capturas), espera de cortesía, tamaño del DOM, si axe-core y los módulos funcionaron y si el análisis se cortó. `db/metricas.py` resume (`calcular`), compara con umbrales de salud (`evaluar_salud`: OK / AVISO / ALERTA) y, solo con consentimiento, guarda en las tablas `funcionamiento_*` y en `metricas_<fecha>.xlsx`. El estado general y los avisos se muestran siempre al final de la ejecución.

## Código compartido de los módulos

`analisis/modulos/utilidades.py` concentra lo que usan varios módulos: `JS_RUTA_UNICA`, `JS_ESTILO`, `js_vis(...)` (visibilidad, con sus variantes de tamaño y opacidad), `veredicto(hallazgos)` y `nuevo_hallazgo`. Lo que usa un solo archivo se queda en ese archivo.

## Base de datos

Tablas: `ejecucion`, `sitio_ejecucion`, `pagina`, `resultado_criterio`, `hallazgo` (resultados) y `funcionamiento_ejecucion`, `funcionamiento_pagina`, `funcionamiento_modulo`,
`incidencia` (métricas de funcionamiento, solo con consentimiento; `metrica_ejecucion` y `metrica_sitio` quedaron en desuso desde la versión 0.1.9) y `revision_sitio`, `revision_veredicto` (revisiones manuales registradas con `bot-accesibilidad revisar`). El esquema lleva su versión en `PRAGMA user_version`; al iniciar, el bot verifica la base y,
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
