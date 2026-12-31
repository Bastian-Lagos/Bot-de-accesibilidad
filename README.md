<h1 align="center">bot-accesibilidad-gov</h1>

<p align="center">
  <a href="https://www.python.org/"><img alt="Python" src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white"></a>
  <a href="https://playwright.dev/python/"><img alt="Playwright" src="https://img.shields.io/badge/Playwright-2EAD33?style=for-the-badge&logo=playwright&logoColor=white"></a>
  <a href="https://github.com/dequelabs/axe-core"><img alt="axe-core" src="https://img.shields.io/badge/axe--core-7B4FE0?style=for-the-badge"></a>
  <a href="https://www.sqlite.org/"><img alt="SQLite" src="https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white"></a>
  <a href="https://docs.reportlab.com/"><img alt="ReportLab" src="https://img.shields.io/badge/ReportLab-A0522D?style=for-the-badge"></a>
  <a href="https://www.w3.org/TR/WCAG22/"><img alt="WCAG 2.2" src="https://img.shields.io/badge/WCAG-2.2-005A9C?style=for-the-badge&logo=w3c&logoColor=white"></a>
  <a href="https://pytest.org/"><img alt="pytest" src="https://img.shields.io/badge/pytest-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white"></a>
</p>

Bot de código abierto que recorre sitios web gubernamentales chilenos, evalúa su accesibilidad según **WCAG 2.2** adaptada por la
**guía técnica de SENADIS (2022)**, calcula un puntaje por sitio y genera reportes en PDF.

> **Importante:** los resultados provienen de una evaluación automática y son una evaluación inicial. No constituyen una certificación
> de conformidad ni una fiscalización, y la ausencia de infracciones detectadas no equivale a cumplimiento pleno.

## ¿Qué hace?

- Recorre cada sitio respetando `robots.txt`, con un ritmo pausado, identificándose y sin eludir bloqueos.
- Evalúa 60 criterios (axe-core más módulos propios) y calcula puntaje, esfuerzo de corrección y calificación en estrellas.
- Guarda todo en una base de datos SQLite y genera un PDF por sitio y/o un PDF unificado con índice.
- Opcionalmente toma una captura de pantalla de la primera infracción de cada criterio.

## Instalación paso a paso (sin conocimientos técnicos)

Los comandos se escriben en una **terminal**: en Windows, *PowerShell* (búsquela en el menú Inicio); en macOS, *Terminal*.

### 1. Instalar Python
Descargue Python 3.12 o 3.13 desde la [página oficial](https://www.python.org/downloads/). En Windows, **marque la casilla
«Add python.exe to PATH»** durante la instalación (guía oficial: [Python en Windows](https://docs.python.org/3/using/windows.html)).
Compruebe la instalación con `python --version`.

### 2. Descargar el proyecto
En GitHub, botón verde **Code → Download ZIP**, descomprima la carpeta y abra la terminal dentro de ella
(en Windows: clic derecho dentro de la carpeta → *Abrir en Terminal*).

### 3. Crear y activar un entorno virtual
Un entorno virtual es una carpeta aislada donde se instalan las herramientas del proyecto, para no mezclarlas con las demás
aplicaciones de Python de su equipo ni provocar conflictos entre versiones
([tutorial oficial](https://docs.python.org/3/tutorial/venv.html)).

| Sistema | Crear (una sola vez) | Activar (cada vez que abra una terminal nueva) |
|---|---|---|
| Windows (PowerShell) | `python -m venv .venv` | `.venv\Scripts\Activate.ps1` |
| Windows (CMD) | `python -m venv .venv` | `.venv\Scripts\activate.bat` |
| macOS / Linux | `python3 -m venv .venv` | `source .venv/bin/activate` |

Sabrá que está activo porque la línea de la terminal empieza con `(.venv)`.

### 4. Instalar el bot
```
pip install -e .
```

### 5. Primera ejecución de prueba (sin tocar sitios reales)
Abra **una segunda terminal**, active el entorno (paso 3) y ejecute:
```
cd demo
python -m http.server 8765
```
Vuelva a la **primera terminal** y ejecute:
```
bot-accesibilidad evaluar http://localhost:8765/index.html --imagenes si
```
La primera vez el bot descargará el navegador Chromium (unos 150 MB) y le hará algunas preguntas. Al terminar, abra la carpeta
`salida/Reporte_DD_MM_YYYY/`.

## Uso

```
bot-accesibilidad evaluar https://www.sii.cl/ --max-paginas 5
bot-accesibilidad evaluar --lista ejemplos/lista_sitios.csv
bot-accesibilidad evaluar            # sin sitios: evalúa los 10 sitios por defecto del trabajo de titulación
```

| Opción | Qué hace |
|---|---|
| `--max-paginas N` | Máximo de páginas por sitio (por defecto 10). |
| `--max-subdominios N` | Capas de subdominios a evaluar (por defecto 4). |
| `--max-minutos-sitio N` | Tiempo máximo por sitio en minutos (por defecto 30): al cumplirse, el sitio se informa como parcial con lo ya evaluado. |
| `--max-por-patron N` | Páginas a evaluar por cada *tipo* de dirección (por defecto 1): `/12344` y `/72346` cuentan como el mismo tipo. |
| `--paralelo N` | Sitios que se evalúan a la vez (1 a 4; cada uno usa su propio navegador). Por defecto es automático: hasta 3 según la cantidad de sitios. Cada sitio se sigue recorriendo página a página y con su pausa de cortesía, de modo que no se le exige más a un mismo servidor. |
| `--sin-barra` | No muestra la barra de progreso (solo las líneas de registro). La barra tampoco aparece si la salida no es una terminal. |
| `--imagenes si\|no` | Incluye capturas de pantalla de las infracciones. Si se omite, pregunta al iniciar. |
| `--reportes unificado\|individual\|ambos` | Tipo de reporte. Si se omite, pregunta al terminar. |
| `--metricas si\|no` | Guarda o no métricas de funcionamiento en esta ejecución (ver más abajo). |
| `--sin-interaccion` | No simula teclado ni puntero en las páginas (más rápido); esos criterios quedan no evaluables. |
| `--crear-bd` | Autoriza crear o actualizar la base de datos sin preguntar (necesario sin terminal interactiva). |
| `--salida CARPETA` | Carpeta de salida (por defecto `salida`). |

Códigos de salida: `0` correcto · `1` error de ejecución · `2` parámetros inválidos · `130` interrumpido con Ctrl + C.

### Varios sitios a la vez y barra de progreso
Con dos o más sitios el bot evalúa hasta tres a la vez (`--paralelo`). Los resultados son los mismos que en secuencia; solo cambia el tiempo y que cada línea del
registro lleva el nombre del sitio entre corchetes. Cuando hay varios sitios a la vez, la tecla **S** para saltar una página se desactiva (no se sabría a cuál se refiere).

La barra es una estimación: mientras un sitio sigue descubriendo páginas o subdominios su avance no pasa del 80 %, y llega al 100 % cuando termina; el total es el
promedio de los sitios y nunca retrocede.

### Enlaces que el bot no abre
Aunque solo navega (nunca envía formularios ni hace clic), abrir una dirección con GET puede ejecutar una acción en algunos sitios. Por eso no visita enlaces como
`/logout`, `/cerrar-sesion`, `/eliminar-cuenta`, `/borrar/12` ni `?action=delete`; quedan en «No evaluadas u omitidas» del reporte. La lista está en `config.py`
(`SEGMENTOS_ACCION`, `CONSULTAS_ACCION`).

### Si una página tarda mucho
A los 60 segundos de análisis en una página, el bot avisa y puede pulsar **S** para saltarla (en macOS y Linux, S y Enter); no se detiene el trabajo
mientras decide. Los criterios pendientes de esa página quedan como no evaluables. A los 300 segundos se omiten solos.

### Qué se genera
```
salida/
├─ resultados.sqlite              base de datos acumulativa (el bot la verifica al iniciar y pide permiso si debe crearla o actualizarla)
├─ registro_<fecha>.log           registro de actividad (incluye errores de análisis)
└─ Reporte_DD_MM_YYYY/
   ├─ reporte_<sitio>_<fecha>.pdf  reportes individuales
   ├─ reporte_unificado_<fecha>.pdf  resumen comparativo, índice y detalle de cada sitio
   ├─ metricas_<fecha>.xlsx       solo si autorizó las métricas (funcionamiento del bot)
   ├─ revision_manual/            revisión manual (siempre): hoja .xlsx de revisión + manual en PDF por sitio
   └─ capturas/                   solo con --imagenes si
```

### Revisión manual y actualización del puntaje
Algunos criterios dependen del juicio de una persona (por ejemplo, si unos subtítulos reflejan lo que se dice). Para cada sitio, el bot
entrega **siempre** en `revision_manual/`:

- una **hoja de cálculo `.xlsx`**, que es la herramienta de revisión: lista los elementos a revisar con su ubicación (descrita y técnica),
  incluye por criterio el procedimiento paso a paso y las reglas para decidir, y ofrece una lista desplegable de veredictos (Cumple,
  No cumple, No aplica, No se pudo verificar) para dos revisores. La hoja «Resumen» muestra de inmediato el puntaje original y el
  actualizado (por ejemplo, 68,0 → 62,0). Solo pide un apodo por revisor, sin datos personales. Usa listas desplegables estándar,
  compatibles con Excel 2007 o posterior, LibreOffice y Google Sheets;
- un **manual en PDF accesible** (etiquetado, con marcadores, idioma y títulos) que explica cómo usar la hoja, qué significa cada
  hoja y columna, cómo se recalcula el puntaje y cómo usar el comando `revisar`. Incluye la referencia de los criterios y las
  herramientas opcionales. No es un formulario para imprimir.

Para guardar el resultado y obtener un archivo comparativo:

```
bot-accesibilidad revisar salida/Reporte_DD_MM_YYYY/revision_manual/revision_<sitio>_<fecha>.xlsx
```

El comando muestra el puntaje, el esfuerzo y las estrellas antes y después, escribe `comparacion_<archivo>.csv` y registra la revisión en
`resultados.sqlite` (use `--crear-bd` si la base necesita actualizarse). «No cumple» convierte la página en infracción de ese criterio;
«No aplica» en todos los elementos de una página la retira del criterio; «Cumple», «No se pudo verificar», los desacuerdos entre revisores y
los elementos sin veredicto no cambian el puntaje. Las infracciones con evidencia objetiva siguen en el reporte principal; la hoja de revisión contiene
solo lo que requiere juicio humano (y una fila general por criterio cuando el bot no puede decidir por sí solo).

### Listas de detección
Las palabras y patrones que el bot busca en el HTML (por ejemplo, textos de botones para pausar o extender el tiempo) están en
`src/bot_accesibilidad/datos/listas_deteccion.toml` y sus umbrales numéricos en `umbrales_deteccion.toml`; se pueden ajustar globalmente o por página, sección o dominio con un archivo `listas_personalizadas.toml`
(o `--listas ARCHIVO`). Ver [docs/listas_deteccion.md](docs/listas_deteccion.md).

### Categorías de los criterios
Cada criterio del reporte indica al final de su título cuánto cubre la evaluación automática (se define en `datos/categorias_criterios.csv`):

- **Automático** (C): el bot decide con evidencia objetiva.
- **Parcial (Se recomienda revisión)** (B): el bot da un resultado y puntaje, pero comprueba la forma y no el sentido.
- **Requiere revisión (ver Manual de revisión)** (A): solo una persona puede decidir que cumple. El bot informa las infracciones objetivas; si no
  hay, el criterio queda *pendiente* y fuera del puntaje. Los veredictos posteriores solo pueden mantener o reducir el puntaje.

### Calificación en estrellas
+1 estrella por cada 20 puntos de accesibilidad (máximo 5) y −0,5 por cada 20 puntos de esfuerzo de corrección (mínimo 0).
Si desea mostrar imágenes en lugar de texto, ver `src/bot_accesibilidad/datos/recursos/LEEME.txt`.

## Métricas y privacidad (archivo `.env`)

El bot puede guardar métricas de su propio **funcionamiento** (tiempo total y por página, tiempo por fase, páginas por minuto, reintentos, fallas de axe-core o de módulos, páginas lentas, alertas de salud; **no** los resultados de accesibilidad) **solo en su equipo**: no envía
nada por Internet y no guarda datos personales (únicamente números de la ejecución, el sistema operativo y la versión de Python).

- La **primera vez** el bot le pregunta si lo autoriza y guarda su respuesta en el archivo `.env` (en la carpeta desde la que ejecuta el comando).
- **Cada 10 ejecuciones** le recuerda su decisión y dónde cambiarla. Puede ajustar el intervalo con `BOT_RECORDATORIO_CADA`.
- Para cambiarla, edite `.env` y ponga `BOT_METRICAS=si` o `BOT_METRICAS=no`. Hay un ejemplo en `.env.example`.
- `--metricas si|no` anula la decisión guardada solo en esa ejecución.

## Problemas frecuentes

| Síntoma | Solución |
|---|---|
| `Failed building wheel for greenlet` | Actualice pip (`python -m pip install --upgrade pip`) y repita. Si persiste, use Python 3.12 o 3.13 de 64 bits en un entorno virtual nuevo. |
| `DLL load failed while importing _greenlet` (Windows) | Instale el *Microsoft Visual C++ Redistributable 2015-2022* desde el sitio de Microsoft. |
| PowerShell: «la ejecución de scripts está deshabilitada» al activar el entorno | Ejecute una vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` y vuelva a activarlo, o use CMD. |
| `bot-accesibilidad` no se reconoce | El entorno virtual no está activo (paso 3) o falta el paso 4. Alternativa: `python -m bot_accesibilidad evaluar ...`. |
| Un sitio sale «no evaluable» con HTTP 403 | El sitio bloquea al bot. Se respeta el bloqueo; el reporte indica qué hacer. |

## Desarrollo

```
pip install -e ".[dev]"
pytest
```
Criterios evaluados hoy y sus limitaciones: [`docs/criterios_implementados.md`](docs/criterios_implementados.md). Arquitectura y cómo agregar un módulo de evaluación: [`docs/arquitectura.md`](docs/arquitectura.md). Trazabilidad entre el SRS y el código:
[`docs/TRAZABILIDAD_CODIGO.md`](docs/TRAZABILIDAD_CODIGO.md). Historial de cambios: [`CHANGELOG.md`](CHANGELOG.md).

Contacto y procedimiento para solicitar la exclusión de un sitio: *(completar al publicar el repositorio)*.

## Herramientas utilizadas

| Herramienta | Para qué se usa | Versión | Licencia | Enlace |
|---|---|---|---|---|
| Python | Lenguaje de implementación | ≥ 3.10 | PSF License | [python.org](https://www.python.org/) |
| Playwright | Navegar y renderizar los sitios (Chromium) | ≥ 1.56 | Apache-2.0 | [playwright.dev](https://playwright.dev/python/) |
| axe-core | Motor de reglas de accesibilidad (copia local verificada) | 4.10.2 | MPL-2.0 | [github.com/dequelabs/axe-core](https://github.com/dequelabs/axe-core) |
| SQLite | Almacenamiento de resultados | incluida en Python | Dominio público | [sqlite.org](https://www.sqlite.org/) |
| ReportLab | Generación de reportes PDF | ≥ 4.2 | BSD | [reportlab.com](https://www.reportlab.com/opensource/) |
| Pillow | Verificación de las capturas | ≥ 10 | MIT-CMU (HPND) | [python-pillow.org](https://python-pillow.org/) |
| tomli | Lectura de las listas en Python 3.10 (desde 3.11 viene incluido) | ≥ 2 | MIT | [github.com/hukkin/tomli](https://github.com/hukkin/tomli) |
| openpyxl | Hoja de cálculo de la revisión manual | ≥ 3.1 | MIT | [openpyxl.readthedocs.io](https://openpyxl.readthedocs.io/) |
| pytest | Pruebas automatizadas | ≥ 8 | MIT | [pytest.org](https://pytest.org/) |
| WCAG 2.2 | Pautas de accesibilidad de referencia | 2.2 | W3C | [w3.org/TR/WCAG22](https://www.w3.org/TR/WCAG22/) |
| Guía técnica SENADIS | Adaptación nacional de los criterios | 2022 | — | [senadis.gob.cl](https://www.senadis.gob.cl/descarga/i/7571/documento) |
| Shields.io | Insignias de este README | — | CC0 | [shields.io](https://shields.io/) |

*Verifique las licencias vigentes de cada herramienta antes de publicar el proyecto.*
