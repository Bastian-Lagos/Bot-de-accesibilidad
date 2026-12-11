# Modo de revisión profunda (pendiente)

Hoy el bot solo interactúa de forma muy limitada: pulsa Tab, Shift+Tab y Escape, y mueve el puntero (nunca Enter, espacio ni clics),
con la protección descrita en `analisis/proteccion.py`. Algunos criterios mejorarían con pruebas más invasivas o más lentas, que solo
tendrían sentido en un modo opcional que el usuario active de forma explícita. Este documento reúne lo que quedó pendiente para ese modo.

| Criterio | Qué haría el modo profundo | Por qué no está hoy |
|---|---|---|
| TR-21 Atajos de una tecla | Pulsar letras y números sueltos y observar si algo cambia en la página. | Podría activar acciones de la página. Hoy solo se detectan escuchas globales y `accesskey`. |
| TR-24 Tres destellos | Muestrear fotogramas de animaciones, GIF y videos y medir los cambios de luminosidad por segundo. | Es lento. Hoy solo se detectarán candidatos (lote 3). |
| TR-30 Foco visible | Comparar capturas del elemento con y sin foco, píxel por píxel, en los casos dudosos. | Se decidió evaluarlo solo con CSS. Un indicador dibujado con imágenes o scripts podría no detectarse. |
| TR-19 y TR-59 Teclado | Activar los controles con Enter o espacio en un entorno de pruebas y comprobar que todo se puede operar. | Activar controles puede tener efectos en el sitio. |
| TR-44, TR-46, TR-47 Errores en formularios | Enviar datos inválidos y evaluar los mensajes de error. | Prohibido por el SRS en sitios reales. Solo con un especialista, en un entorno de pruebas. |

Cuando se implemente, el modo debería activarse con una opción explícita (por ejemplo `--revision-profunda`), advertir de sus riesgos y
quedar registrado en los parámetros de la ejecución.
