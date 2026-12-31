# Registro de cambios

Formato basado en [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y versionado semántico.

## [0.1.9] - 2026-12-31

Versión de mejoras varias, a partir de 10 sitios de prueba con casos límite (marcos y shadow DOM, aplicaciones de una sola página, trampas de teclado, funciones nativas reemplazadas, páginas gigantes, redirecciones en bucle, ventanas emergentes y descargas, estados HTTP raros, Unicode y trampas de rastreo).

### Agregado
- Cobertura del análisis por sitio (`Sitio.cobertura`): porcentaje del peso de los criterios que pudo evaluarse. Bajo el 70 % el sitio queda «parcial» y el reporte lo advierte; se muestra en el reporte de cada sitio y en el resumen del reporte unificado.
- Presupuesto de tiempo por sitio (`--max-minutos-sitio`, 30 por defecto): al agotarse, el sitio se informa como parcial con lo ya evaluado. Una excepción durante el recorrido también conserva las páginas ya evaluadas.
- Pruebas en `tests/test_robustez.py` y sección «Robustez y alcance del análisis» en `docs/arquitectura.md`.
- Gráfico de barras en la portada con los criterios con más elementos afectados: en cada reporte individual, solo del sitio; en el unificado, de todos los sitios. Cada barra se rotula «TR-XX Nombre» (máximo 30 caracteres de nombre, con «...» si se corta) y junto a ella se anota cuántas páginas tienen la infracción.
- Pruebas en `tests/test_funcionamiento.py` y `tests/test_foco_transiciones.py`.
- Evaluación de varios sitios a la vez (`--paralelo N`, 1 a 4; por defecto automático, hasta 3). Cada trabajador usa su propio navegador; el resultado de cada sitio es el mismo que en secuencia y el tiempo baja de forma casi proporcional (6 sitios de prueba: 149 s → 55 s con 3 trabajadores). Con varios sitios a la vez, cada línea del registro lleva `[sitio]` y la tecla S del vigilante se desactiva.
- Barra de progreso en la terminal (`--sin-barra` para ocultarla): estimación que no pasa del 80 % por sitio mientras siga descubriendo páginas, llega al 100 % al terminar y nunca retrocede; muestra sitios completados, páginas, tiempo y el sitio en curso.
- El bot no abre enlaces que podrían ejecutar una acción con un simple GET (`/logout`, `/cerrar-sesion`, `/eliminar-cuenta`, `/borrar/12`, `?action=delete`…); se informan como omitidos. Lista editable en `config.py`.
- Aviso cuando una página lleva más de 10 minutos sin avanzar.
- Pruebas en `tests/test_paralelo_progreso.py`; 20 sitios de casos límite adicionales (documentos rotos, tipos de contenido raros, formularios y acciones peligrosas, páginas enormes, cuelgues, subdominios, codificaciones, CSS extremo, multimedia, hostilidad de rendimiento, permisos y SSRF, recursos externos, esquemas raros, trampas de rastreo, `file://`, tres variantes de robots.txt, HTTP corrupto, peor y mejor página) sin que el bot enviara ninguna solicitud que no fuera GET.

### Corregido
- Una ventana emergente o un marco sin solicitud disponible hacía caer el cortafuegos de red y todo el sitio quedaba sin evaluar; ahora cualquier error del filtro bloquea la solicitud y el recorrido sigue.
- Una navegación a mitad del análisis (redirecciones por JavaScript, meta-refresh) hacía perder todas las páginas ya evaluadas del sitio; ahora la página se reintenta y, si falla, se omite y se registra una incidencia.
- Una respuesta 429/503 con `Retry-After` alto podía dejar el bot esperando casi 15 minutos; el tope por espera baja a 120 s y se agrega un tope acumulado por sitio (240 s).
- Una página que reemplaza funciones nativas del navegador (`Set`, `closest`, `getComputedStyle`, `JSON.stringify`…) dejaba sin evaluar decenas de criterios y aun así recibía 100 puntos; ahora las funciones se restauran antes de analizar.
- El contenido de los `iframe` no se analizaba con axe-core; ahora axe-core se inyecta en cada marco.
- Las aplicaciones que dibujan su contenido poco después de la carga se evaluaban con el texto «Cargando…» y sin enlaces; ahora se espera a que el DOM se estabilice (hasta 6 s).
- Los enlaces dentro de componentes web (shadow DOM abierto) y de marcos del mismo origen no se recorrían.
- Un `iframe` bloqueado o con error (por ejemplo `file://`) dejaba al bot esperando para siempre al cargar axe-core en el marco; ahora solo se carga en marcos `http(s)` ya cargados y con tiempo máximo.
- Una página que nunca dispara el evento «load» (un video o una conexión que no termina) dejaba al sitio como no evaluable; ahora se espera al DOM y, con tope de 15 s, a «load», y se analiza igual.
- Una página que hace caer el navegador (20 mil o más elementos, poca memoria) se registraba como evaluada con casi todos los criterios no evaluables; ahora se registra como error, sin reintentos inútiles.
- TR-31 y TR-30 marcaban como infracción indicadores de foco que el sitio anima con una transición CSS (por ejemplo, `transition: box-shadow`): el bot medía el estilo apenas se pulsaba Tab y leía valores a medias («sombra de 0 px, contraste 1.0:1»). En una ejecución real de ChileAtiende esto subió TR-31 de 11 a 222 elementos sin que el sitio hubiera empeorado. Ahora el bot espera a que terminen las animaciones del elemento enfocado y repite la lectura hasta que dos seguidas coinciden (máximo ~0,9 s); si el indicador sigue cambiando, queda **a revisión** y no como infracción. Una sombra de 0 px ya no se cuenta como indicador.
- Dos sitios con el mismo nombre (por ejemplo, el mismo dominio con distinto puerto) se distinguen como «nombre (2)».

### Cambiado
- Tope del recorrido del teclado por seguridad: 3000 → 600 pulsaciones (páginas con miles de enlaces tardaban unos 150 s solo en ese criterio).
- Las métricas se rehicieron: ahora miden el **funcionamiento del bot** (duración total, tiempo por página y por fase, páginas por minuto, espera de cortesía, reintentos, fallas de axe-core y de módulos, páginas lentas o de tamaño extremo, tiempo por módulo) y no los resultados de accesibilidad. Se guardan, solo con consentimiento, en `metricas_<fecha>.xlsx` (hojas Resumen, Salud, Sitios, Páginas y Módulos) y en las tablas nuevas `funcionamiento_*`. Al terminar, la terminal muestra siempre el estado general (OK / AVISO / ALERTA) y los avisos.
- Esquema de la base de datos v6: agrega `funcionamiento_ejecucion`, `funcionamiento_pagina` y `funcionamiento_modulo`; migración idempotente. Las tablas `metrica_ejecucion` y `metrica_sitio` quedan en desuso (no se borran).
- Reportes PDF: fechas como DD/MM/AAAA HH:MM, encabezados y tablas con la paleta de la guía de revisión manual, filas alternadas, estado del sitio en color (siempre acompañado de texto) y pie de página con línea.
- Menos código repetido en los módulos: la función de visibilidad (`js_vis`) y el veredicto (`veredicto`) están definidos una sola vez en `analisis/modulos/utilidades.py`.
- `LimitadorRitmo` es seguro para varios hilos; `Repositorio` serializa sus escrituras.

## [0.1.8] - 2026-12-30

### Agregado
- Lote 5 de los módulos propios: criterios que comparan las páginas del sitio. Ya son 60 los criterios con evaluación automática. Nueva fase «sitio» en los módulos: al terminar el recorrido se comparan las huellas que cada página dejó durante su análisis (solo lectura del DOM, guardadas en memoria; la base de datos no cambia de esquema).
  - TR-28: cuenta las vías para llegar a las páginas (menú de navegación, buscador, mapa del sitio, migas de pan, índice) en el conjunto de páginas evaluadas. Con menos de dos es infracción si se evaluaron al menos tres páginas; con menos páginas queda a revisión.
  - TR-41: compara el orden de los enlaces de cada bloque de navegación repetido con el orden más frecuente del sitio; agregar o quitar enlaces no cuenta como cambio. Con solo dos páginas es infracción y el detalle pide revisar ambas.
  - Los menús se reconocen aunque no estén marcados como navegación: bloques casi solo de enlaces en la cabecera, el pie o el tercio superior de la página.
  - Las páginas excepcionales (con contraseña, con formularios de varios campos o cuya dirección o título indica acceso, configuración, pagos, etc.) no cuentan en TR-28 ni se comparan en TR-41.
  - TR-7: además señala los menús que no están marcados como navegación; es infracción si la página no tiene ningún elemento de navegación marcado y candidato a revisión si lo tiene.
  - TR-42: compara cómo se llaman la búsqueda, el enlace a inicio, el acceso, el cambio de idioma y la función de imprimir (candidatos a revisión).
  - TR-43: compara la zona (cabecera, pie, lateral, contenido) y el orden de los mecanismos de ayuda: contacto, soporte, preguntas frecuentes, chat (candidatos a revisión).
- Nuevas listas: `pagina_excepcional`, `funcion_buscar`, `via_mapa_sitio`, `via_migas`, `via_indice`, `mecanismo_ayuda`, `funcion_inicio`, `funcion_acceso`, `funcion_idioma` y `funcion_imprimir`; nuevos umbrales: `densidad_min_enlaces_menu_pct`, `zona_superior_menu_pct`, `min_campos_pagina_excepcional`, `min_enlaces_menu_firme`, `max_enlaces_huella`, `min_enlaces_navegacion`, `similitud_min_navegacion_pct`, `min_comunes_navegacion`, `paginas_min_comparacion`, `vias_minimas` y `paginas_min_vias`.
- Explicaciones y procedimientos de revisión para TR-28, 41, 42 y 43.
- Pruebas de este grupo de criterios en `tests/test_lote5.py`; `docs/criterios_implementados.md` marca con 🌐 los criterios nuevos y ampliados.

### Corregido
- La prueba del PDF accesible de la revisión manual dependía de los programas `pdfinfo` y `pdftotext` (Poppler), que no existen en Windows; ahora lee el PDF con `pypdf` y funciona igual en cualquier sistema. `pypdf` pasa a ser dependencia de desarrollo.

### Cambiado
- `Repositorio.guardar_pagina` devuelve el id de la página y `Repositorio.actualizar_criterio` reemplaza el resultado de un criterio ya guardado (usado por los criterios que se resuelven al terminar el recorrido).

## [0.1.7] - 2026-12-30

### Agregado
- Lote 4 de los módulos propios: puntero y formularios, con listas y umbrales editables. Ya son 56 los criterios evaluados. Ninguno envía formularios, escribe en campos, hace clic ni arrastra: todo se lee del código y de los estilos de la página, y lo que exige actuar queda a revisión con su procedimiento.
  - TR-32: mapas, carruseles y visores que se manejan con gestos, sin botones de acercar, alejar, siguiente o anterior (candidatos).
  - TR-33: acciones que se ejecutan al presionar (mousedown, pointerdown, touchstart) sin escucha al soltar (candidatos).
  - TR-35: funciones que se activan moviendo el dispositivo; si la página no usa esos eventos, el criterio no aplica.
  - TR-36: elementos arrastrables, listas ordenables y deslizadores sin alternativa de un solo toque (candidatos).
  - TR-44: formularios con campos obligatorios o de formato exigido y sus señales de validación (a revisión).
  - TR-46: campos de formato exigido (correo, teléfono, fecha, patrón) sin indicación del formato esperado (a revisión).
  - TR-47: formularios de operaciones sensibles (pagos, contratos, eliminación) sin confirmación visible (a revisión).
  - TR-48: bloqueo del pegado en campos de acceso (infracción); autocompletado desactivado y CAPTCHA quedan a revisión.
  - TR-49: campos que piden repetir un dato dentro del mismo formulario (a revisión).
  - TR-52: avisos de estado fuera de una región `status`, `alert` o `aria-live` (candidatos); primer módulo del principio Robusto.
  - TR-57: controles que solo aparecen con `:hover` o `:focus` de su contenedor, leyendo las reglas de estilo accesibles.
- Nuevas listas: `visor_gestos`, `control_alternativo`, `codigo_accion_puntero`, `movimiento_dispositivo`, `arrastre`, `indicacion_formato`, `transaccion_sensible`, `confirmacion_transaccion`, `captcha`, `entrada_redundante`, `mensaje_estado` y `contenedor_mensaje`; nuevo umbral `largo_max_mensaje_estado`; `max_candidatos_pagina` se aplica también a estos criterios.
- El registro de escuchas de eventos incorpora `gesturestart`, `gesturechange`, `touchmove`, `paste` y `drop`, y guarda un fragmento del código de los manejadores de cambio, entrada y presión.
- Explicaciones y procedimientos de revisión para los 11 criterios nuevos.
- Pruebas de este grupo de criterios en `tests/test_lote4.py`; `docs/criterios_implementados.md` marca con ⚙ los criterios nuevos.

## [0.1.6] - 2026-12-29

### Agregado
- Lote 2b de los módulos propios: refinamientos de encabezados, enlaces e idioma, con listas y umbrales editables.
  - TR-29: además de los encabezados vacíos (axe-core), señala encabezados y etiquetas de campo genéricos, encabezados demasiado largos y textos idénticos repetidos (candidatos a revisión).
  - TR-55: enlaces genéricos («clic aquí», «leer más»), direcciones web usadas como texto y el mismo texto hacia destinos distintos. Es infracción solo si el texto es genérico y además no hay nombre accesible ni texto alrededor que lo explique; en los demás casos queda a revisión.
  - TR-56: pasajes escritos en otro idioma que el declarado (español, inglés, portugués y francés) y sin marcar, reconocidos por sus palabras más comunes (candidatos a revisión).
- Nuevas listas: `titulo_generico`, `etiqueta_generica`, `enlace_generico` y `palabras_vacias_es`, `_en`, `_pt` y `_fr`; nuevos umbrales: `largo_max_encabezado`, `largo_min_contexto_enlace`, `palabras_min_idioma`, `coincidencias_min_idioma` y `proporcion_min_palabras_vacias_pct`.
- Pruebas de este grupo de criterios en `tests/test_lote2b.py`; `docs/criterios_implementados.md` marca con 🔎 los criterios nuevos y ampliados.

### Corregido
- Las listas de tipo `palabra` no reconocían el final de una palabra terminada en una letra con tilde («aquí», «información»), porque el límite de palabra de JavaScript solo conoce letras ASCII. Ahora los límites reconocen letras con tilde, tanto en Python como en JavaScript.

## [0.1.5] - 2026-12-29

### Agregado
- Lote 2 de los módulos propios: presentación y estructura, con listas y umbrales editables. Ya son 45 los criterios evaluados:
  - TR-1: además de axe-core, señala textos alternativos que son un nombre de archivo o una palabra de relleno, combinando factores (nombre de archivo, palabra de relleno dentro de un enlace, sección que suele publicar otra unidad); los casos dudosos quedan a revisión.
  - TR-7: textos cortos que parecen títulos y listas hechas con viñetas escritas a mano (candidatos).
  - TR-8: bloques cuyo orden visual difiere del orden del código (flex/grid con order, reverse, dense o ubicación explícita) (candidatos).
  - TR-9: instrucciones con un verbo de acción y una palabra de color, forma o ubicación (candidatos, tope por página).
  - TR-10: prueba la página en vertical y horizontal; detecta avisos que piden girar el dispositivo y el bloqueo de orientación.
  - TR-11: controles sin texto que solo se distinguen por el color.
  - TR-14: simula el texto al 200 % y señala el texto que queda recortado.
  - TR-16: contraste 3:1 del borde o relleno de los campos, calculando el fondo efectivo subiendo por los contenedores.
  - TR-17: aplica temporalmente los espaciados de WCAG con una hoja de estilo (no sujeta a la política de contenido de la página) y señala el texto recortado.
  - TR-54: imágenes que probablemente contienen texto (alt en forma de frase, nombre de archivo, texto reemplazado por imagen de fondo), sin OCR.
  - TR-22: además, registra los temporizadores de 1 a 20 s cuyo código recarga, redirige o cierra la sesión y los deja a revisión.
- Umbrales ajustables (`datos/umbrales_deteccion.toml`, secciones `[[umbral]]`): largos, máximos por página y tamaños de ventana, con ámbito y archivo propio, igual que las listas. El último valor que coincide gana.
- Nuevas listas: `alt_marcador`, `alt_archivo`, `seccion_otra_unidad`, `vineta_falsa`, `verbo_accion`, `palabra_sensorial`, `giro_dispositivo`, `orientacion_bloqueo`, `logotipo` e `imagen_texto_nombre`.
- Explicaciones y procedimientos de revisión para TR-8, TR-9, TR-16 y TR-54; textos de alcance actualizados en TR-1, 7, 10, 11, 14 y 17.

### Cambiado
- El documento `docs/listas_deteccion.md` incluye los umbrales y se explica cómo ajustarlos; `docs/criterios_implementados.md` refleja los criterios nuevos y ampliados (🧩).
- Pruebas de este grupo de criterios en `tests/test_lote2.py`.

## [0.1.4] - 2026-12-28

### Agregado
- Listas de detección externas (`datos/listas_deteccion.toml`): las palabras y patrones que antes estaban dentro del código (alternativas en
  texto y audiodescripción de TR-2/4/6, transmisiones en vivo y reproductores de terceros de TR-5, controles de audio de TR-12, extensión
  de tiempo, textos y código de temporizadores de TR-22, pausa de animaciones e indicadores de carga de TR-23 y código de navegación
  de TR-39) pasan a un archivo editable que además sirve de documentación (`docs/listas_deteccion.md`). Cada regla agrupa varios valores
  e indica su ámbito, su tipo y los criterios que la usan; admite comentarios.
- Ajuste sin programar: `listas_personalizadas.toml` (o `--listas ARCHIVO`) agrega o excluye valores globalmente o dentro de un ámbito: una
  página, una lista de páginas, una sección con comodín, un dominio, solo sus subdominios, varios dominios, grupos con nombre (`@grupo`),
  expresiones regulares y exclusiones (`!`). Los errores del archivo indican la regla que falla.
- Las coincidencias (`frase`, `palabra` y `regex`) no distinguen mayúsculas ni tildes: los valores se escriben sin tilde.
- Nueva dependencia solo en Python 3.10: `tomli` (desde Python 3.11 la lectura de TOML viene incluida).

### Seguridad
- `window.open` no abre nada durante la interacción: se registra el intento, lo que además elimina una prueba intermitente de TR-39.
- Todo el navegador se lanza desde `rastreo/lanzador.py`: se desactivan los servicios de fondo de Chromium (actualización de componentes, sincronización, descubrimiento de dispositivos, telemetría) que pueden provocar avisos del firewall, WebRTC no abre sockets UDP ni expone direcciones locales, y los contextos no tienen permisos ni service workers.
- Una página pública ya no puede hacer que el bot pida recursos a `localhost` ni a la red local (protección contra SSRF); solo se permite si el propio sitio evaluado es local (pruebas).

### Cambiado
- La búsqueda de TR-39 («código de navegación») ahora no distingue mayúsculas, como el resto de las listas.
- Una prueba automática impide volver a escribir palabras clave dentro del código y comprueba que toda lista esté documentada.

## [0.1.3] - 2026-12-18

Lote 3 de los módulos propios: multimedia, tiempo y movimiento. Ya son 41 los criterios evaluados.

### Añadido
- Multimedia (pauta 1.2): TR-2 (audio o video sin sonido sin alternativa), TR-4 y TR-6 (audiodescripción) y TR-5 (transmisiones en vivo),
  todos como candidatos a revisión, y TR-3 ampliado (idioma declarado de las pistas de subtítulos, sin abrir el archivo; reproductores de
  YouTube, Vimeo, Twitch y otros se señalan, porque no se pueden inspeccionar desde fuera).
- TR-12 (control del audio): audio o video con inicio automático y sonido, sin controles ni botón para pausar o silenciar.
- TR-22 (tiempo ajustable): temporizadores largos que recargan o cierran la sesión (se registran desde que la página carga), textos de
  «su sesión expirará», contadores y botones para extender el tiempo.
- TR-23 (pausar, detener, ocultar): animaciones infinitas, carruseles que cambian solos (se observan unos 5,5 s), videos automáticos, GIF y
  SVG animados, y búsqueda de botones de pausa en español e inglés. Se ignoran los indicadores de carga y los íconos diminutos.
- TR-24 (tres destellos): animaciones CSS que alternan color u opacidad a más de 3 Hz (infracción si el área supera ≈ 341×256 px) y
  candidatos entre los medios animados. El muestreo de fotogramas queda para el modo de revisión profunda.
- Explicaciones en lenguaje simple y «qué no verifica» para los criterios nuevos; pruebas del lote (`tests/test_lote3.py`).
- **Revisión manual** (obligatoria, una por sitio, en `revision_manual/`): hoja de cálculo `.xlsx` con los elementos que requieren juicio
  humano (agrupados y limitados a 15 filas por criterio), lista desplegable de veredictos para dos revisores (solo un apodo, sin datos
  personales), ubicación descrita y técnica, hoja «Cómo revisar» con el procedimiento y las reglas de cada criterio, hojas técnicas
  protegidas y explicadas, y un manual en PDF accesible (etiquetado, marcadores, idioma) sobre cómo usarla. Las infracciones con evidencia
  objetiva siguen en el reporte principal.
- Categorías de criterios (`categorias_criterios.csv`): A (solo con juicio humano), B (cobertura parcial) y C (automático). El título de cada
  criterio en los reportes lo indica. Los criterios A no se dan por cumplidos: sin infracción objetiva quedan «pendientes de revisión» y fuera
  del puntaje, y una revisión posterior solo puede mantener o reducir el puntaje (se verifica con una prueba).
- La hoja tiene fórmulas que recalculan el puntaje, el esfuerzo y las estrellas al anotar los veredictos, y
  comando `bot-accesibilidad revisar ARCHIVO.xlsx` que muestra la comparación (p. ej., 68,0 → 62,0), escribe un CSV comparativo y registra la
  revisión en la base de datos.
- Esquema de base de datos v5: tablas `revision_sitio` y `revision_veredicto` (migración desde v4 sin tocar datos). Nueva dependencia: `openpyxl`.
- Datos: `procedimientos_revision.csv` y `herramientas_revision.csv`.

### Cambiado
- Seguridad: el bot ya no descarga archivos de subtítulos. Ningún módulo hace peticiones propias; solo se cargan las páginas visitadas y lo
  que ellas piden al cargar. Una prueba automática impide reintroducir descargas.
- axe-core ya no espera más de 4 s (antes hasta 10 s por archivo) los metadatos de audio y video que no cargan (`AXE_PRECARGA_MS`).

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
