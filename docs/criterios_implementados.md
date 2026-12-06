# Criterios que el bot evalúa hoy

Son **28 de los 60** criterios de la matriz. Los otros 32 aún no tienen ninguna evaluación y salen en el reporte como
«sin evaluación automática disponible». ★ = revisado y corregido en esta versión (reflujo, tamaño de objetivo y contraste).

**Cómo leer la tabla.** «Vía en la matriz» es lo que dice tu matriz; «Cómo se evalúa hoy» es lo que realmente ejecuta el bot.
Cuando difieren (por ejemplo TR-37), conviene actualizar la matriz. «Limitaciones» son los casos que la evaluación automática
no cubre: por eso todo resultado es una cota inferior de incumplimiento.

| Criterio | WCAG | Nivel | Vía en la matriz | Cómo se evalúa hoy | Limitaciones conocidas |
|---|---|---|---|---|---|
| TR-1 | 1.1.1 Contenido no textual | A | Axe-core | axe-core: `aria-meter-name`, `aria-progressbar-name`, `image-alt`, `input-image-alt`, `object-alt`, `role-img-alt`, `svg-img-alt` | Verifica que exista texto alternativo, no que sea adecuado (un alt «imagen» pasa). |
| TR-3 | 1.2.2 Subtítulos (pregrabados) | A | Modulo propio + Verificacion Manual | axe-core: `video-caption` | Solo comprueba que el elemento <video> tenga pista de subtítulos; no su sincronía ni videos incrustados (YouTube). |
| TR-7 | 1.3.1 Información y relaciones | A | axe-core parcial + módulo propio | axe-core: `aria-hidden-body`, `aria-required-children`, `aria-required-parent`, `definition-list`, `dlitem`, `list`, `listitem`, `p-as-heading`, `table-fake-caption`, `td-has-header`, `td-headers-attr`, `th-has-data-cells` | Reglas de estructura de listas, tablas y ARIA; no detecta encabezados «falsos» hechos solo con estilo, salvo casos simples. |
| TR-10 | 1.3.4 Orientación | AA | Módulo propio | axe-core: `css-orientation-lock` | Solo detecta bloqueo de orientación mediante CSS. |
| TR-11 | 1.4.1 Uso del color | A | Modulo propio + Verificacion Manual | axe-core: `link-in-text-block` | Solo enlaces dentro de bloques de texto sin otro rasgo distintivo; no otros usos del color. |
| TR-12 | 1.4.2 Control del audio | A | Modulo propio + Verificacion Manual | axe-core: `no-autoplay-audio` | Solo audio o video con reproducción automática de más de 3 s y sin control. |
| TR-13 ★ | 1.4.3 Contraste (mínimo) | AA | axe-core directo | axe-core: `color-contrast` | Fórmula WCAG de luminosidad. Si el fondo es una imagen o degradado, axe-core lo deja «por revisar» y no lo cuenta como infracción. No evalúa :hover ni :focus. |
| TR-14 | 1.4.4 Tamaño del texto | AA | Módulo propio | axe-core: `meta-viewport` | Solo detecta bloqueo de zoom en <meta viewport>; no prueba el zoom al 200 %. |
| TR-15 ★ | 1.4.10 Reflujo | AA | Módulo propio | módulo propio | **Módulo propio (rediseñado).** Identifica los elementos que ensanchan la página a 320 px; exime contenedores con su propio desplazamiento, elementos fijos y contenido de 2D (tablas, imágenes...), que quedan para revisión manual. |
| TR-17 | 1.4.12 Espaciado de texto | AA | Módulo propio | axe-core: `avoid-inline-spacing` | Solo detecta estilos en línea con !important que impiden ajustar el espaciado; no aplica la prueba real. |
| TR-19 | 2.1.1 Teclado accesible | A | Módulo propio | axe-core: `frame-focusable-content`, `scrollable-region-focusable`, `server-side-image-map` | Parcial: regiones desplazables sin foco, marcos y mapas de imagen. No recorre el sitio con Tab. |
| TR-22 | 2.2.1 Tiempo ajustable | A | Modulo propio + Verificacion Manual | axe-core: `meta-refresh` | Solo <meta refresh>; no temporizadores hechos con JavaScript. |
| TR-23 | 2.2.2 Pausar, parar, ocultar | A | Modulo propio + Verificacion Manual | axe-core: `blink`, `marquee` | Solo <blink> y <marquee>; no animaciones CSS/JS ni carruseles. |
| TR-25 | 2.4.1 Accesos directos (evitar bloques) | A | axe-core parcial | axe-core: `bypass` | Regla «bypass» de axe-core (enlace de salto, puntos de referencia o encabezados). |
| TR-26 | 2.4.2 Título de la página | A | axe-core directo | axe-core: `document-title` | Comprueba que exista título no vacío; no su calidad. |
| TR-29 | 2.4.6 Encabezados y etiquetas | AA | axe-core parcial + manual | axe-core: `empty-heading` | Solo encabezados vacíos; la calidad de títulos y etiquetas es revisión manual. |
| TR-34 | 2.5.3 Etiqueta en el nombre | A | axe-core parcial | axe-core: `label-content-name-mismatch` | Regla experimental de axe-core: el nombre accesible debe contener el texto visible. |
| TR-37 ★ | 2.5.8 Tamaño objetivo (mínimo) | AA | Módulo propio | axe-core: `target-size` | **Regla `target-size` de axe-core (se retiró el módulo propio).** Aplica las excepciones de espaciado y de enlaces en línea; no evalúa «equivalente» ni «esencial». |
| TR-38 | 3.1.1 Idioma de la página | A | axe-core directo | axe-core: `html-has-lang`, `html-lang-valid`, `html-xml-lang-mismatch` | Presencia y validez del atributo lang. |
| TR-45 | 3.3.2 Etiquetas o instrucciones | A | axe-core directo | axe-core: `form-field-multiple-labels` | Solo campos con más de una etiqueta; la falta de etiqueta se reporta en TR-51 (regla `label`). |
| TR-50 | 4.1.1 Procesamiento | A | axe-core directo | axe-core: `duplicate-id`, `duplicate-id-active` | Identificadores (id) duplicados. WCAG 2.2 declaró obsoleto este criterio. |
| TR-51 | 4.1.2 Nombre, función, valor | A | axe-core directo | axe-core: `area-alt`, `aria-allowed-attr`, `aria-braille-equivalent`, `aria-command-name`, `aria-conditional-attr`, `aria-deprecated-role`, `aria-hidden-body`, `aria-hidden-focus`, `aria-input-field-name`, `aria-prohibited-attr`, `aria-required-attr`, `aria-roles`, `aria-toggle-field-name`, `aria-tooltip-name`, `aria-valid-attr`, `aria-valid-attr-value`, `button-name`, `duplicate-id-aria`, `frame-title`, `frame-title-unique`, `input-button-name`, `input-image-alt`, `label`, `link-name`, `nested-interactive`, `select-name`, `summary-name` | El criterio con más reglas (27): nombres, roles y atributos ARIA, botones, enlaces y campos sin nombre. |
| TR-53 | 1.3.5 Identificar el propósito de la entrada | AA | axe-core directo | axe-core: `autocomplete-valid` | Valida el valor de autocomplete; no comprueba que exista donde corresponde. |
| TR-55 | 2.4.4 Propósito de los enlaces (de acuerdo con el contexto) | A | axe-core parcial + manual | axe-core: `area-alt`, `link-name` | Solo enlaces sin nombre; no detecta textos poco descriptivos como «clic aquí». |
| TR-56 | 3.1.2 Idioma de las partes | AA | axe-core parcial + manual | axe-core: `valid-lang` | Solo valida los valores de lang; no detecta fragmentos en otro idioma sin marcar. |
| TR-58 ★ | 1.4.6 Contraste (mejorado) | AAA | axe-core directo | axe-core: `color-contrast (AA ⇒ AAA)`, `color-contrast-enhanced` | Igual que TR-13 pero con 7:1. Toda infracción AA se cuenta también aquí (axe-core no la repite en la regla AAA). |
| TR-59 | 2.1.3 Teclado (sin excepción) | AAA | Módulo propio | axe-core: `scrollable-region-focusable` | Solo regiones desplazables sin acceso por teclado. |
| TR-60 ★ | 2.5.5 Tamaño objetivo | AAA | Módulo propio | módulo propio | **Módulo propio (corregido).** 44×44 px; exime enlaces en una frase y controles dibujados por el navegador; sin excepción de espaciado; «equivalente» y «esencial» quedan para revisión manual. |
