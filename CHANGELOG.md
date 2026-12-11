# Registro de cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y versionado semántico.

## [0.1.2] - 2026-12-09

Lote 1 de los módulos propios: teclado y foco.

### Añadido
- Recorrido de la página con el teclado, una sola vez por página y compartido por varios criterios: solo Tab, Shift+Tab y Escape, con ritmo
  limitado (10 pulsaciones por segundo, que baja si la página responde lento) y detección de bucles y de foco atrapado.
- Protección durante la interacción: se bloquean las navegaciones de la página (respondiéndolas con 204 para que no cambie), todo envío de
  datos, las ventanas emergentes y los diálogos; cada intento queda registrado como evidencia.
- Criterios nuevos: TR-18 (contenido al pasar el puntero o enfocar), TR-19 y TR-59 (teclado), TR-20 (sin trampas de teclado),
  TR-21 (atajos de teclado), TR-27 (orden del foco), TR-30 (foco visible), TR-31 (apariencia del foco), TR-39 (al recibir el foco)
  y TR-40 (al recibir entradas). Ya son 36 los criterios evaluados.
- Sección «Criterios sujetos a revisión» en los reportes, que cumple lo que pide el SRS: el criterio conserva su resultado preliminar,
  queda marcado e indica qué no verifica el bot y qué elementos conviene mirar. La portada separa tres categorías: cumple, cumple solo
  en lo evaluado (revisión recomendada) y con infracciones.
- Cronómetro por página: a los 60 s se avisa y el usuario puede pulsar S para saltar los criterios pendientes (quedan no evaluables) sin
  detener el trabajo; a los 300 s se omiten solos. Las páginas interrumpidas se listan en el cierre del reporte.
- Opción `--sin-interaccion` para no simular teclado ni puntero.
- Registro de los escuchas de eventos de la página (clic, teclado, cambios) para detectar elementos clicables sin foco y atajos globales.
- Columna «alcance» («qué no verifica la evaluación automática») en `explicaciones_criterios.csv`, y `docs/modo_revision_profunda.md`.

### Corregido
- Un cambio de `outline-offset` al enfocar (que Chrome hace aunque el contorno sea `none`) se contaba como indicador de foco visible.

## [0.1.1] - 2026-12-06

### Añadido
- Estructura de proyecto en capas (`src/bot_accesibilidad`): entorno, db, rastreo, análisis, capturas, reportes y logs.
- Módulos de análisis como plugins, agrupados por pauta SENADIS dentro de una carpeta por principio WCAG.
- Reporte unificado con índice clicable y marcadores PDF; secciones Portada, Criterios fallidos y Cierre.
- Columna «Dónde está» (ubicación en lenguaje natural) en lugar del selector CSS, y referencias a SENADIS y WCAG por criterio.
- Métricas de funcionamiento (tablas en la base de datos y CSV) con consentimiento del usuario y preferencia guardada en `.env`.
- Verificación de la base de datos al iniciar, con permiso del usuario para crearla o actualizarla (esquema v4; las bases de versiones anteriores se actualizan conservando sus datos).
- Pruebas automatizadas (`pytest`) con páginas locales.
- Calificación en estrellas por tramos (+1 por cada 20 puntos de accesibilidad, −0,5 por cada 20 de esfuerzo).

- Descripción en lenguaje simple («En palabras simples» y «Por qué importa») bajo cada criterio fallido, en `datos/explicaciones_criterios.csv`.
- Medición verificable en cada hallazgo (razón de contraste y colores, tamaño de objetivo, ancho que desborda) en la columna «Dónde está».
- Listado de los criterios que el bot evalúa hoy y sus limitaciones: `docs/criterios_implementados.md`.

### Cambiado
- TR-15 (reflujo): ahora identifica los elementos que ensanchan la página a 320 px en lugar de marcar la página completa; exime contenedores
  con desplazamiento propio, elementos fijos y contenido de dos dimensiones (que queda para revisión manual).
- TR-37 (tamaño de objetivo mínimo): se evalúa solo con la regla `target-size` de axe-core, que aplica las excepciones oficiales; el módulo
  propio anterior marcaba controles pequeños pero suficientemente separados.
- TR-60 (tamaño de objetivo, AAA): exime enlaces dentro de una frase y controles dibujados por el navegador; la etiqueta cuenta como parte del objetivo.
- Capturas de pantalla: medición tras estabilizar la página, resaltado con capa propia, desplazamiento del recorte cerca del borde,
  ocultamiento temporal de cabeceras fijas y verificación automática de la imagen. Los elementos demasiado grandes no se capturan.
- Salida ordenada en `Reporte_DD_MM_YYYY/` (reportes, capturas y métricas).
- El filtro de patrones de dirección ya no trata como variable un texto con una sola cifra (p. ej. `w3-channel.html`).

### Corregido
- Una base de datos creada con una versión previa del esquema (p. ej. v3 sin la columna `detalle`) ya no se rechaza: se actualiza con permiso del usuario. Un esquema ya distribuido nunca se modifica; se sube de versión.
- TR-58 (contraste AAA) quedaba con mejor cumplimiento del real: axe-core no repite en su regla AAA lo que ya falla en AA. Ahora toda infracción AA cuenta también como AAA.
- La excepción «en línea» de TR-60 se aplicaba por error a campos de formulario dentro de un `<label>`.
- Se espera a que terminen las animaciones y transiciones finitas antes de medir el contraste.
- axe-core ya no falla en sitios con política de seguridad de contenido (CSP) estricta; sus errores quedan en el registro.
