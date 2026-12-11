# Trazabilidad SRS → código

Documento aparte: el código no cita requisitos. Rutas relativas a `src/bot_accesibilidad/`.

| Requisito | Dónde se cumple | Estado |
|---|---|---|
| RF-01 Carga y validación de la configuración | `cli.py`, `entradas.py`, `ejecucion.py`, `analisis/matriz.py` (`cargar_matriz`), `entorno/verificador.py` | Completo; sin sitios ni `--lista` usa `config.SITIOS_POR_DEFECTO` |
| RF-02 robots.txt | `rastreo/robots.py` (`leer_robots`, `ReglasRobots`), `rastreo/navegador.py` (`reglas`) | Completo (4xx = sin restricciones; 5xx/red = modo restrictivo) |
| RF-03 Límite de tasa | `rastreo/ritmo.py`, espera creciente en `rastreo/navegador.py` (`procesar`), constantes en `config.py` | Completo |
| RF-04 Recorrido de enlaces internos | `rastreo/navegador.py` (`evaluar_sitio`, `descubrir`), `rastreo/alcance.py` (`patron_url`) | Completo |
| RF-05 Alcance del recorrido | `rastreo/alcance.py` (`clasificar`), `rastreo/navegador.py` (`descubrir`, `registrar_derivado`) | Completo |
| RF-06 Redirecciones | `rastreo/navegador.py` (`procesar`, `_filtrar`), `cli.py` (`confirmar_redireccion`) | Parcial: no cuenta saltos máximos |
| RF-07 Cola persistente y reanudación | — | **No implementado** |
| RF-08 Renderizado dinámico | `rastreo/navegador.py` (`procesar`) | Completo |
| RF-09 Errores y bloqueos | `rastreo/navegador.py` (`procesar`), `ejecucion.py` | Completo |
| RF-10 Evaluación de criterios | `analisis/consolidacion.py`, `analisis/axe.py`, `analisis/modulos/` | Parcial: 36 criterios evaluados (módulos propios y axe-core); ver `docs/criterios_implementados.md` |
| RF-11 Criterios sujetos a revisión | `analisis/consolidacion.py`, `reportes/pdf_sitio.py` (sección «Criterios sujetos a revisión») | Completo |
| RF-12 Evidencia por hallazgo | `analisis/axe.py`, `analisis/ubicacion.py`, `capturas/capturador.py`, `analisis/privacidad.py` | Completo (capturas con `--imagenes si`) |
| RF-13 Overlays | `config.FIRMAS_OVERLAY`, `rastreo/navegador.py` | Parcial: lista fija en `config.py` |
| RF-14 Puntuación | `analisis/puntuacion.py` | Completo |
| RF-15 Agregación por principio y nivel | `reportes/pdf_unificado.py` (promedio y mediana), `db/metricas.py` | **Parcial: falta la distribución por principio, criterio y nivel** |
| RF-16 Persistencia SQLite | `db/esquema.py`, `db/conexion.py`, `db/repositorio.py` | Completo, sin reintentos por base bloqueada |
| RF-17 Reportes PDF | `reportes/` (`pdf_sitio.py`, `pdf_unificado.py`, `componentes.py`) | Parcial: se generan desde memoria, no desde la base |
| RF-18 Registro de actividad | `logs/configuracion.py` | Completo |
| RNF-04 Aislamiento del navegador | `rastreo/navegador.py` (contexto nuevo por página) | Completo |
| RNF-05 Datos de formularios | `analisis/privacidad.py`, `capturas/capturador.py` | Completo |
| RNF-06 Integridad | `db/esquema.py`, hash de matriz y versiones en `ejecucion` | Completo |
| RNF-07 Control de dependencias | `analisis/matriz.py` (`verificar_axe*`), `entorno/verificador.py`, `pyproject.toml` | Completo |
| RNF-08 Tolerancia a fallos | `ejecucion.py`, `analisis/modulos/__init__.py` | Completo |
| RNF-11 Modularidad | `analisis/modulos/` (registro automático por decorador) | Completo |
| RNF-12 Pruebas automatizadas | `tests/` | Parcial: sin medición de cobertura |
| RNF-13 Matriz como dato externo | `analisis/matriz.py`, `datos/matriz_trazabilidad.csv` | Completo |
| RNF-14 / RNF-16 Documentación e instalación | `README.md`, `pyproject.toml`, `entorno/verificador.py` | Parcial |
| RC-01 a RC-06, RC-08 | `rastreo/robots.py`, `config.UA`, `rastreo/ritmo.py`, `rastreo/navegador.py`, `cli.py` | Completo |
| RC-07 Contacto y exclusión | `README.md` | Pendiente de completar |
| RO-03 Trazabilidad en reportes | `analisis/matriz.py` (`referencias`), `reportes/componentes.py` | Completo |
| RO-04 Alcance de los resultados | `reportes/componentes.py` (`ALCANCE`) | Completo |

## Métricas de funcionamiento (propuesta del autor, fuera del SRS)
`db/metricas.py`, `entorno/preferencias.py` (consentimiento y recordatorio), tablas `metrica_*` e `incidencia`.
