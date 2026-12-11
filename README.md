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
| `--max-por-patron N` | Páginas a evaluar por cada *tipo* de dirección (por defecto 1): `/12344` y `/72346` cuentan como el mismo tipo. |
| `--imagenes si\|no` | Incluye capturas de pantalla de las infracciones. Si se omite, pregunta al iniciar. |
| `--reportes unificado\|individual\|ambos` | Tipo de reporte. Si se omite, pregunta al terminar. |
| `--metricas si\|no` | Guarda o no métricas de funcionamiento en esta ejecución (ver más abajo). |
| `--sin-interaccion` | No simula teclado ni puntero en las páginas (más rápido); esos criterios quedan no evaluables. |
| `--crear-bd` | Autoriza crear o actualizar la base de datos sin preguntar (necesario sin terminal interactiva). |
| `--salida CARPETA` | Carpeta de salida (por defecto `salida`). |

Códigos de salida: `0` correcto · `1` error de ejecución · `2` parámetros inválidos · `130` interrumpido con Ctrl + C.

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
   ├─ metricas_<fecha>.csv        solo si autorizó las métricas
   └─ capturas/                   solo con --imagenes si
```

### Calificación en estrellas
+1 estrella por cada 20 puntos de accesibilidad (máximo 5) y −0,5 por cada 20 puntos de esfuerzo de corrección (mínimo 0).
Si desea mostrar imágenes en lugar de texto, ver `src/bot_accesibilidad/datos/recursos/LEEME.txt`.

## Métricas y privacidad (archivo `.env`)

El bot puede guardar métricas de su propio funcionamiento (duración, páginas, errores, cobertura) **solo en su equipo**: no envía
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
| pytest | Pruebas automatizadas | ≥ 8 | MIT | [pytest.org](https://pytest.org/) |
| WCAG 2.2 | Pautas de accesibilidad de referencia | 2.2 | W3C | [w3.org/TR/WCAG22](https://www.w3.org/TR/WCAG22/) |
| Guía técnica SENADIS | Adaptación nacional de los criterios | 2022 | — | [senadis.gob.cl](https://www.senadis.gob.cl/descarga/i/7571/documento) |
| Shields.io | Insignias de este README | — | CC0 | [shields.io](https://shields.io/) |

*Verifique las licencias vigentes de cada herramienta antes de publicar el proyecto.*
