# Criterios que el bot evalúa hoy

Son **36 de los 60** criterios de la matriz. Los otros 24 aún no tienen ninguna evaluación y salen en el reporte como
«sin evaluación automática disponible». ★ = revisado y corregido en 0.1.1 · 🆕 = nuevo o ampliado en 0.1.2 (lote 1: teclado y foco).

**Cómo leer la tabla.** «Vía en la matriz» es lo que dice tu matriz; «Cómo se evalúa hoy» es lo que realmente ejecuta el bot.
Cuando difieren (por ejemplo TR-37), conviene actualizar la matriz. «Qué no verifica» sale también en el reporte, en la sección
«Criterios sujetos a revisión»: por eso todo resultado es una cota inferior de incumplimiento. Esa columna se mantiene en
`src/bot_accesibilidad/datos/explicaciones_criterios.csv`.

| Criterio | WCAG | Nivel | Vía en la matriz | Cómo se evalúa hoy | Qué no verifica |
|---|---|---|---|---|---|
| TR-1 | 1.1.1 Contenido no textual | A | Axe-core | axe-core: `aria-meter-name`, `aria-progressbar-name`, `image-alt`, `input-image-alt`, `object-alt`, `role-img-alt`, `svg-img-alt` | Verifica que exista un texto alternativo, no que describa bien la imagen. |
| TR-3 | 1.2.2 Subtítulos (pregrabados) | A | Modulo propio + Verificacion Manual | axe-core: `video-caption` | Solo comprueba que el video tenga una pista de subtítulos; no su sincronía ni los videos de terceros (YouTube, Vimeo). |
| TR-7 | 1.3.1 Información y relaciones | A | axe-core parcial + módulo propio | axe-core: `aria-hidden-body`, `aria-required-children`, `aria-required-parent`, `definition-list`, `dlitem`, `list`, `listitem`, `p-as-heading`, `table-fake-caption`, `td-has-header`, `td-headers-attr`, `th-has-data-cells` | Revisa listas, tablas y atributos de estructura; no detecta títulos o listas «falsos» hechos solo con estilo, salvo casos simples. |
| TR-10 | 1.3.4 Orientación | AA | Módulo propio | axe-core: `css-orientation-lock` | Solo detecta el bloqueo de la orientación hecho con CSS. |
| TR-11 | 1.4.1 Uso del color | A | Modulo propio + Verificacion Manual | axe-core: `link-in-text-block` | Solo evalúa enlaces dentro de párrafos; otros usos del color requieren revisión. |
| TR-12 | 1.4.2 Control del audio | A | Modulo propio + Verificacion Manual | axe-core: `no-autoplay-audio` | Solo audio o video con reproducción automática y sin control. |
| TR-13 ★ | 1.4.3 Contraste (mínimo) | AA | axe-core directo | axe-core: `color-contrast` | No evalúa fondos con imagen o degradado (quedan por revisar) ni los estados al pasar el puntero o enfocar. |
| TR-14 | 1.4.4 Tamaño del texto | AA | Módulo propio | axe-core: `meta-viewport` | Solo detecta el bloqueo del zoom; no prueba la ampliación al 200 %. |
| TR-15 ★ | 1.4.10 Reflujo | AA | Módulo propio | módulo propio | El contenido de dos dimensiones (tablas, imágenes, mapas) queda para revisión manual, porque WCAG lo exceptúa si lo necesita. |
| TR-17 | 1.4.12 Espaciado de texto | AA | Módulo propio | axe-core: `avoid-inline-spacing` | Solo detecta estilos que impiden ajustar el espaciado; no aplica la prueba real. |
| TR-18 🆕 | 1.4.13 Contenido en Hover o Focus | AA | Módulo propio | módulo propio | Prueba una muestra de elementos (máximo 15 por página) y no verifica que el contenido se mantenga visible mientras el puntero sigue encima. |
| TR-19 🆕 | 2.1.1 Teclado accesible | A | Módulo propio | axe-core: `frame-focusable-content`, `scrollable-region-focusable`, `server-side-image-map`; módulo propio | Detecta elementos con clic que no reciben foco; no puede comprobar que todo se pueda operar con el teclado ni los eventos delegados en un contenedor. |
| TR-20 🆕 | 2.1.2 Sin trampa de teclado | A | Módulo propio | módulo propio | Solo prueba la página tal como carga; no abre ventanas modales ni formularios (no se activa nada con Enter). |
| TR-21 🆕 | 2.1.4 Accesos directos de teclas de caracteres | A | Modulo propio | módulo propio | No pulsa teclas: detecta atajos globales y accesskey, pero no comprueba si el atajo es de una sola tecla (queda para el modo de revisión profunda). |
| TR-22 | 2.2.1 Tiempo ajustable | A | Modulo propio + Verificacion Manual | axe-core: `meta-refresh` | Solo detecta recargas automáticas; no temporizadores hechos con JavaScript. |
| TR-23 | 2.2.2 Pausar, parar, ocultar | A | Modulo propio + Verificacion Manual | axe-core: `blink`, `marquee` | Solo etiquetas de movimiento antiguas (blink, marquee). |
| TR-25 | 2.4.1 Accesos directos (evitar bloques) | A | axe-core parcial | axe-core: `bypass` | Verifica que exista un mecanismo de salto, no que funcione bien. |
| TR-26 | 2.4.2 Título de la página | A | axe-core directo | axe-core: `document-title` | Verifica que exista un título, no que sea descriptivo. |
| TR-27 🆕 | 2.4.3 Orden del foco | A | Módulo propio | módulo propio | El orden lógico es un juicio humano: el bot solo señala tabindex positivo y retrocesos grandes del foco. |
| TR-29 | 2.4.6 Encabezados y etiquetas | AA | axe-core parcial + manual | axe-core: `empty-heading` | Solo detecta títulos vacíos; la calidad de títulos y etiquetas es revisión manual. |
| TR-30 🆕 | 2.4.7 Visibilidad del foco | AA | Módulo propio | módulo propio | Compara estilos CSS antes y después de enfocar; un indicador dibujado de otra forma (imagen, script) podría no detectarse. |
| TR-31 🆕 | 2.4.11 Apariencia de enfoque (mínimo) | AA | Módulo propio | módulo propio | Mide contorno, sombra y borde definidos por la página; el indicador del navegador se da por válido y los cambios solo de color quedan por revisar. |
| TR-34 | 2.5.3 Etiqueta en el nombre | A | axe-core parcial | axe-core: `label-content-name-mismatch` | Regla experimental: compara el nombre accesible con el texto visible. |
| TR-37 ★ | 2.5.8 Tamaño objetivo (mínimo) | AA | Módulo propio | axe-core: `target-size` | No evalúa las excepciones «equivalente» ni «esencial». |
| TR-38 | 3.1.1 Idioma de la página | A | axe-core directo | axe-core: `html-has-lang`, `html-lang-valid`, `html-xml-lang-mismatch` | Verifica que el idioma exista y sea válido. |
| TR-39 🆕 | 3.2.1 Al enfocar | A | Módulo propio | módulo propio | Solo detecta lo que ocurre al enfocar con Tab; el bot bloquea y registra cualquier cambio de contexto. |
| TR-40 🆕 | 3.2.2 Al recibir entradas | A | Módulo propio | módulo propio | Sin escribir en campos (no está permitido), solo detecta listas y casillas que reaccionan al cambiar de valor. |
| TR-45 | 3.3.2 Etiquetas o instrucciones | A | axe-core directo | axe-core: `form-field-multiple-labels` | Solo campos con más de una etiqueta; la falta de etiqueta se reporta en TR-51. |
| TR-50 | 4.1.1 Procesamiento | A | axe-core directo | axe-core: `duplicate-id`, `duplicate-id-active` | Solo identificadores (id) repetidos. |
| TR-51 | 4.1.2 Nombre, función, valor | A | axe-core directo | axe-core: `area-alt`, `aria-allowed-attr`, `aria-braille-equivalent`, `aria-command-name`, `aria-conditional-attr`, `aria-deprecated-role`, `aria-hidden-body`, `aria-hidden-focus`, `aria-input-field-name`, `aria-prohibited-attr`, `aria-required-attr`, `aria-roles`, `aria-toggle-field-name`, `aria-tooltip-name`, `aria-valid-attr`, `aria-valid-attr-value`, `button-name`, `duplicate-id-aria`, `frame-title`, `frame-title-unique`, `input-button-name`, `input-image-alt`, `label`, `link-name`, `nested-interactive`, `select-name`, `summary-name` | No evalúa si el nombre es adecuado, solo que exista y sea válido. |
| TR-53 | 1.3.5 Identificar el propósito de la entrada | AA | axe-core directo | axe-core: `autocomplete-valid` | Valida el valor de autocomplete; no que esté donde corresponde. |
| TR-55 | 2.4.4 Propósito de los enlaces (de acuerdo con el contexto) | A | axe-core parcial + manual | axe-core: `area-alt`, `link-name` | Solo enlaces sin nombre; no detecta textos poco descriptivos como «clic aquí». |
| TR-56 | 3.1.2 Idioma de las partes | AA | axe-core parcial + manual | axe-core: `valid-lang` | No detecta fragmentos en otro idioma sin marcar. |
| TR-58 ★ | 1.4.6 Contraste (mejorado) | AAA | axe-core directo | axe-core: `color-contrast (AA ⇒ AAA)`, `color-contrast-enhanced` | Igual que TR-13, con el umbral de 7:1. |
| TR-59 🆕 | 2.1.3 Teclado (sin excepción) | AAA | Módulo propio | axe-core: `scrollable-region-focusable`; módulo propio | Igual que TR-19, sin excepciones. |
| TR-60 ★ | 2.5.5 Tamaño objetivo | AAA | Módulo propio | módulo propio | No evalúa las excepciones «equivalente» ni «esencial». |
