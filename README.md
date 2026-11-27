# Bot de evaluación de accesibilidad web gubernamental — demo v0.1

Herramienta de línea de comandos (SRS rev. 0.1). Recorre sitios, evalúa los 60 criterios de `matriz_trazabilidad.csv`
(axe-core 4.10.2 local + módulos propios), calcula puntaje y esfuerzo (Apéndice C), guarda todo en SQLite y genera PDF.

## Instalación
    python setup_entorno.py

Verifica Python, instala lo que falte (playwright, reportlab, Chromium) y comprueba los archivos de datos.
`bot.py` ejecuta esta verificación automáticamente al iniciar. La base de datos SQLite la crea `init_bd.py`
(también automático; puede ejecutarse solo: `python init_bd.py ruta.sqlite`).

## Uso
    python bot.py evaluar https://www.sii.cl/ --max-paginas 5
    python bot.py evaluar --lista lista_sitios.csv --salida salida/
    python bot.py evaluar                      # sin sitios: evalúa los 10 sitios por defecto

Opciones útiles:
- `--max-paginas N` (por defecto 10) y `--max-subdominios N` (por defecto 4).
- `--max-por-patron N` (por defecto 1): páginas a evaluar por cada *tipo* de dirección. Direcciones como `/12344`, `/72346` o
  `/noticias/titulo-largo-del-articulo` comparten plantilla (`/{v}`, `/noticias/{v}`) y solo se evalúan N de ellas.
- `--imagenes si|no`: incluye una captura de pantalla por criterio y sitio (el primer elemento con infracción, resaltado en rojo y sin valores de formularios). Si se omite, el bot pregunta al iniciar. Se guardan en `salida/capturas/`.
- `--reportes unificado|individual|ambos`: si se omite, el bot pregunta al terminar (sin terminal interactivo genera ambos).

Prueba local (sin tocar sitios reales): `cd demo && python -m http.server 8765` y luego
`python bot.py evaluar http://localhost:8765/index.html`.

Códigos de salida: 0 correcto · 1 error de ejecución · 2 parámetros inválidos · 130 interrupción (Ctrl+C).

## Límites de la demo
Resultados = evaluación automática inicial, no certificación; la ausencia de infracciones no equivale a cumplimiento.
Contacto y procedimiento de exclusión de sitios: completar al publicar el repositorio.

## robots.txt
Se lee con el mismo navegador del recorrido. 404 y otros 4xx (incluido 403) = sin restricciones; 429, 5xx o falla de red
tras reintentos = modo restrictivo (solo página de inicio). El motivo queda en el registro de actividad.
Si un sitio bloquea al bot con 403 en su página de inicio, queda "no evaluable" (el bot no elude bloqueos).

## Archivos de datos
`matriz_trazabilidad.csv`, `axe.min.js` y `axe_es.json` (idioma español de axe-core). `setup_entorno.py` verifica su integridad.
