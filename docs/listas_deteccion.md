# Listas de detección

Varios criterios buscan palabras o patrones en el HTML (textos de botones y enlaces, nombres de clases, direcciones, código de la página)
para decidir si hay una señal de cumplimiento o de incumplimiento. Esas listas **no están dentro del código**: viven en
`src/bot_accesibilidad/datos/listas_deteccion.toml`. Sirven como documentación de lo que el bot busca y se pueden ajustar sin programar.

## Cómo se lee una regla

Cada regla dice: *«la lista `id` se aplica en `ambito` y detecta estos `valores`»*.

```toml
[[regla]]
id = "alternativa_texto"            # nombre de la lista
tr = ["TR-2", "TR-4", "TR-6"]       # criterios que la usan (solo informativo)
ambito = "*"                        # dónde vale: todo
tipo = "frase"                      # cómo se busca
nota = "Indica que existe una alternativa en texto."
valores = ["transcrip", "texto alternativo", "version en texto"]
```

| Campo | Qué contiene |
|---|---|
| `id` | Nombre de la lista (ver «Listas actuales»). Varias reglas con el mismo `id` se suman. |
| `tr` | Criterios que usan la lista. Es solo informativo. |
| `ambito` | Dónde vale la regla: `"*"` (todo) o un ámbito (ver abajo). Acepta un texto o una lista de textos. |
| `tipo` | `"frase"`: texto contenido en el texto revisado. `"palabra"`: igual, pero como palabra o frase completa. `"regex"`: expresión regular avanzada. |
| `valores` | Lo que se busca: una lista con uno o más valores. **Se escriben sin tildes** (`transmision`): coinciden con y sin ellas, y sin distinguir mayúsculas, en los tres tipos. |
| `accion` | `"agregar"` (por defecto) o `"excluir"`: quita esos valores de la lista en ese ámbito. |
| `etiqueta` | Solo en `proveedores_video`: nombre que se muestra en el reporte. |
| `nota` | Para qué sirve la regla. Es solo informativa. |

Las líneas que empiezan con `#` son comentarios. Escriba los textos entre comillas simples (`'...'`) para no tener que duplicar las barras
invertidas de las expresiones regulares.

## Umbrales: los números que se pueden ajustar

Además de palabras, el bot usa números para decidir qué señalar (qué largo tiene un «texto corto», cuántos candidatos muestra por página, a qué
tamaño de ventana simula una ampliación). Están en `src/bot_accesibilidad/datos/umbrales_deteccion.toml`, con la misma forma y los mismos ámbitos:

```toml
[[umbral]]
id = "largo_max_texto_corto"     # nombre del umbral
tr = ["TR-7"]                    # criterios que lo usan (solo informativo)
ambito = "*"                     # dónde vale
valor = 80                       # el número
nota = "Largo máximo (caracteres) de un texto para considerarlo un posible título."
```

Para cambiarlo en un sitio, agregue en `listas_personalizadas.toml` un `[[umbral]]` con el mismo `id` y su ámbito: **gana el último que coincida**
(el archivo propio se lee después del distribuido). Por ejemplo, `ambito = "ejemplo.cl/portal/*"` con `valor = 120`. El valor debe ser un número.

## Ámbitos: hasta dónde llega un ajuste

El campo `ambito` acepta un término o una lista de términos. La regla vale en una dirección si coincide **alguno** de los términos
(y ninguno de los que empiezan con `!`).

| Término | Qué abarca |
|---|---|
| `"*"` | Todo. |
| `"ejemplo.cl"` | El dominio y todos sus subdominios (`www.` se ignora). |
| `"*.ejemplo.cl"` | Solo los subdominios, no el dominio principal. |
| `"https://ejemplo.cl/servicios/tramite"` | Una página exacta (la barra final y los fragmentos `#...` no cuentan; la consulta `?...` solo cuenta si usted la escribe). |
| `"ejemplo.cl/noticias/*"` | Una sección: el comodín `*` abarca cualquier texto. |
| `["https://uno.cl/a", "https://dos.cl/b"]` | Una lista de páginas. |
| `["uno.cl", "dos.cl", "tres.gob.cl"]` | Un grupo de dominios. |
| `"@portales"` | Un grupo definido en el mismo archivo (abajo). Puede contener páginas, secciones y dominios. |
| `"regex:/tramites/\\d+$"` | Una expresión regular sobre la dirección completa. |
| `["*", "!ejemplo.cl/privado/*"]` | Todo salvo esa sección (`!` excluye lo que coincida). |

## Cómo ajustarlas

No edite los archivos distribuidos: se sobrescribe al actualizar el bot. Cree un archivo **`listas_personalizadas.toml`** en la carpeta desde la
que ejecuta el bot (o indique otro con `--listas ARCHIVO`), con la misma estructura. Se suma a las listas distribuidas. Ejemplo:

```toml
# Un grupo reutilizable de dominios
[[grupo]]
nombre = "portales"
ambitos = ["uno.cl", "dos.cl", "tres.gob.cl"]

# Estos portales usan «alargar plazo» en el botón que extiende la sesión
[[regla]]
id = "extender_tiempo"
ambito = "@portales"
tipo = "frase"
valores = ["alargar plazo", "dar mas tiempo"]

# En el blog, «stop» aparece en nombres que no son botones de pausa
[[regla]]
id = "pausar_animacion"
ambito = "ejemplo.cl/blog/*"
tipo = "frase"
accion = "excluir"
valores = ["stop"]
```

Si el archivo tiene un error (formato, tipo o acción inválidos, expresión regular mal escrita), el bot indica qué regla falla y no inicia la
evaluación. El archivo debe guardarse en codificación UTF-8 (cualquier editor de texto, como el Bloc de notas o Visual Studio Code, lo hace por defecto).

## Consideraciones

- Las listas son **señales**, no veredictos. Una lista demasiado amplia genera falsos positivos y una demasiado estrecha deja pasar casos.
  Por eso los resultados que dependen de ellas se tratan según la categoría del criterio (ver `datos/categorias_criterios.csv`).
- Una `frase` coincide con cualquier texto que la contenga (`stop` coincide con «desktop»). Para evitarlo use `palabra`.
- Los números de la detección (largos, máximos por página, tamaños de ventana) están en `umbrales_deteccion.toml`. Las duraciones, esperas y límites de la evaluación en sí siguen en `config.py`.

## Listas actuales

### `alternativa_texto`

Texto (en el entorno del audio o video) que indica que existe una alternativa en texto.

Criterios: TR-2, TR-4, TR-6

transcrip; texto alternativo; version texto; version en texto; descripcion texto; descripcion en texto; resumen en texto; lengua de senas; subtitulo descargable; subtitulos descargable; subtitulos descargables (frase)

### `audiodescripcion`

Texto que indica que existe una versión con audiodescripción.

Criterios: TR-4, TR-6

audiodescrip; audio descrip; descripcion de audio; audio description; audio-described (frase)

### `en_vivo`

Texto que indica una transmisión en vivo.

Criterios: TR-5

en vivo; en directo; transmision en vivo; live stream; livestream; streaming en vivo; live (palabra)

### `repeticion_en_vivo`

Si aparece junto a «en vivo», se interpreta como una grabación o repetición y no se marca como transmisión en vivo.

Criterios: TR-5

grabaci; reemisi; repetici; rebroadcast (frase)

### `enlace_vivo_texto`

Texto de un enlace que lleva a una transmisión en vivo.

Criterios: TR-5

en vivo; en directo; transmision en vivo; live (palabra)

### `enlace_vivo_direccion`

Dirección a la que debe llevar el enlace para considerarlo una transmisión en vivo.

Criterios: TR-5

youtube.com; youtu.be; twitch.tv; facebook.com; vimeo.com; zoom.us; /vivo; /live; /directo (frase)

### `direccion_vivo_reproductor`

Partes de la dirección de un reproductor de terceros que indican transmisión en vivo.

Criterios: TR-5

/live; live_stream; livestream; ?live=1; &live=1 (frase)

### `proveedores_video`

Reproductores de terceros (iframe): el bot no puede ver su interior. La etiqueta es el nombre que se muestra en el reporte.

Criterios: TR-3, TR-5, TR-12

youtube.com/embed; youtube-nocookie.com/embed; youtube.com/live; youtu.be/ (frase → YouTube) · player.vimeo.com (frase → Vimeo) · player.twitch.tv; twitch.tv/embed (frase → Twitch) · facebook.com/plugins/video (frase → Facebook) · dailymotion.com/embed (frase → Dailymotion) · wistia.com; wistia.net; fast.wistia (frase → Wistia)

### `control_audio`

Texto o nombre de un botón que controla el audio (pausar, silenciar, volumen).

Criterios: TR-12

paus; deten; silenci; mute; volumen; volume; stop; apagar sonido; sin sonido (frase)

### `extender_tiempo`

Texto de un botón que permite extender el tiempo o la sesión.

Criterios: TR-22

extender; prolongar; ampliar tiempo; ampliar el tiempo; continuar sesi; continuar la sesi; mantener sesi; mantener la sesi; seguir conectad; renovar sesi; mas tiempo; desactivar temporizador; desactivar el temporizador; extend; more time; continue session; stay signed; stay logged; keep me signed; keep me logged; turn off timer; turn off the timer; turn off time limit; turn off the time limit (frase)

### `texto_limite_tiempo`

Textos que anuncian un límite de tiempo (sesión que expira, cuenta regresiva). Se escriben sin tildes; coinciden con y sin ellas.

Criterios: TR-22

(su sesion|la sesion|su tiempo)[^.]{0,50}(expira|expirara|caduca|finalizara|se cerrara); tiempo (restante|limite|para completar); le quedan? \d+ ?(min|seg|hora); cuenta regresiva; temporizador; session (will )?(expire|time ?out); time (remaining|limit|left); countdown (regex)

### `codigo_sesion`

Palabras del código de un temporizador que indican que recarga la página, redirige o cierra la sesión.

Criterios: TR-22

location; reload; logout; signout; sign.?out; cerrar.?sesi; expir; session; timeout; redirect; href (regex)

### `pausar_animacion`

Texto o nombre de un botón que pausa, detiene u oculta un movimiento.

Criterios: TR-23

paus; deten; parar; ocultar; reanudar; reproducir; continuar animaci; detener animaci; stop; pause; resume; play; hide; freeze; animaci (frase)

### `indicador_carga`

Nombres de clases o identificadores de indicadores de carga, que no se consideran movimiento a pausar.

Criterios: TR-23

spin; loader; loading; skeleton; progress; ripple; shimmer; throbber; busy; indicator (frase)

### `codigo_navegacion`

Palabras del código de un campo que indican que, al cambiar su valor, la página navega, abre una ventana o envía el formulario.

Criterios: TR-39

location; \.href; submit\(; window\.open; navigate; assign\(; replace\( (regex)

### `alt_marcador`

Palabras de relleno que no describen una imagen. Un texto alternativo formado solo por ellas (y números) se considera sin valor.

Criterios: TR-1

imagen; imagenes; image; images; foto; fotos; fotografia; photo; picture; pic; img; grafico; banner; icono; icon; sin titulo; untitled; spacer; placeholder; miniatura; thumbnail (palabra)

### `alt_archivo`

Formas típicas de un nombre de archivo usado como texto alternativo.

Criterios: TR-1

\.(jpe?g|png|gif|webp|svg|bmp|tiff?)\s*$; ^(img|dsc|dscn|dscf|image|imagen|foto|photo|screenshot|captura|whatsapp image)[ _-]*\d+; ^\d{6,}$; [a-f0-9]{16,} (regex)

### `seccion_otra_unidad`

Nombres de secciones que suele publicar otra unidad con archivos de nombre genérico: un alt dudoso en ellas se deja a revisión en vez de marcarse como infracción.

Criterios: TR-1

noticias; noticia; prensa; galeria; galerias; comunicados; novedades; actualidad; agenda; eventos; destacados; news; gallery (palabra)

### `vineta_falsa`

Inicio de línea que imita una viñeta o numeración escrita a mano.

Criterios: TR-7

^\s*([•·▪◦‣⁃●○■□►▸\-–—*]|\d{1,2}[.)]|[a-z][.)])\s+\S (regex)

### `verbo_accion`

Verbos con los que se da una instrucción.

Criterios: TR-9

haga clic; hacer clic; haz clic; presione; pulse; oprima; seleccione; elija; ingrese; toque; marque; busque; utilice; pinche; click; click en; pulsar; presionar; seleccionar (palabra)

### `palabra_sensorial`

Palabras de color, forma, tamaño o ubicación visual que no sirven por sí solas para encontrar un elemento.

Criterios: TR-9

rojo; roja; verde; azul; amarillo; amarilla; naranja; morado; celeste; gris; derecha; izquierda; arriba; abajo; circulo; cuadrado; triangulo; redondo; redonda; grande; pequeno; pequena; superior; inferior; a la derecha; a la izquierda; al lado (palabra)

### `giro_dispositivo`

Avisos que piden girar el dispositivo o usar una orientación determinada.

Criterios: TR-10

gire su; gira tu; rote su; gire el dispositivo; gire la pantalla; modo horizontal; modo vertical; orientacion horizontal; orientacion vertical; rotate your; please rotate; rotate device (frase)

### `orientacion_bloqueo`

Código que intenta bloquear la orientación de la pantalla.

Criterios: TR-10

orientation\s*\.\s*lock\s*\(; lockOrientation (regex)

### `logotipo`

Marcas de logotipo, sello o escudo: las imágenes con estas palabras en su nombre, texto alternativo o clase no se señalan como imagen de texto.

Criterios: TR-54

logo; isotipo; escudo; sello; marca; brand; favicon (frase)

### `imagen_texto_nombre`

Palabras en el nombre del archivo que sugieren una imagen que contiene texto.

Criterios: TR-54

banner; titulo; texto; slogan; cartel; afiche; infografia; boton; btn; leyenda; encabezado; header; portada (frase)

### `titulo_generico`

Palabras que, solas, no describen el contenido que introduce un encabezado. Un encabezado formado solo por ellas se señala.

Criterios: TR-29

inicio; titulo; sin titulo; subtitulo; encabezado; header; heading; title; untitled; contenido; informacion; texto; seccion; nuevo; pagina (palabra)

### `etiqueta_generica`

Palabras que, solas, no dicen qué se debe ingresar en un campo. Una etiqueta formada solo por ellas se señala.

Criterios: TR-29

campo; texto; ingrese; escriba; input; field; dato; datos; label; etiqueta; valor; completar (palabra)

### `enlace_generico`

Palabras de un enlace que, solas, no dicen adónde lleva. Un enlace formado solo por ellas se señala.

Criterios: TR-55

aqui; aca; clic; click; haga; hacer; pulse; presione; mas; leer; ver; informacion; saber; link; enlace; vinculo; continuar; descargar; here; more; read; detalle; detalles; ir (palabra)

### `palabras_vacias_es`

Palabras muy comunes del español, usadas para reconocer el idioma de un pasaje. No son un diccionario: solo sirven para comparar idiomas.

Criterios: TR-56

el; la; los; las; de; del; que; y; en; un; una; por; con; para; se; su; sus; al; es; son; como; mas; pero; sobre; este; esta; estos; estas; todos; entre; cuando; puede; pueden (palabra)

### `palabras_vacias_en`

Palabras muy comunes del inglés, usadas para reconocer el idioma de un pasaje. No son un diccionario: solo sirven para comparar idiomas.

Criterios: TR-56

the; and; of; to; in; is; for; that; with; on; are; this; you; your; from; by; as; at; be; or; an; it; will; can; have; has; not; all; our; we (palabra)

### `palabras_vacias_pt`

Palabras muy comunes del portugués, usadas para reconocer el idioma de un pasaje. No son un diccionario: solo sirven para comparar idiomas.

Criterios: TR-56

o; a; os; as; de; do; da; dos; das; que; e; em; um; uma; para; com; nao; por; se; seu; sua; como; mais; mas; ao; sao; voce; nos (palabra)

### `palabras_vacias_fr`

Palabras muy comunes del francés, usadas para reconocer el idioma de un pasaje. No son un diccionario: solo sirven para comparar idiomas.

Criterios: TR-56

le; la; les; de; du; des; et; en; un; une; pour; que; qui; dans; est; sont; avec; sur; par; pas; au; aux; vous; nous; ce; cette; ou; plus (palabra)

### `visor_gestos`

Nombres de clase, identificador o dirección de mapas y visores que se manejan con gestos de varios dedos o de arrastre (zoom con dos dedos, deslizar).

Criterios: TR-32

leaflet; mapbox; ol-viewport; gm-style; openstreetmap; google\.com/maps; maps\.google; arcgis; swiper; carousel; slick; owl-carousel; glide; splide (regex)

### `control_alternativo`

Texto o clase de los controles que ofrecen una alternativa a un gesto: botones de acercar, alejar, siguiente, anterior, subir o bajar.

Criterios: TR-32, TR-36

zoom; acercar; alejar; siguiente; anterior; next; prev; previous; arriba; abajo; subir; bajar; mover; \+; − (regex)

### `codigo_accion_puntero`

Fragmentos de código que ejecutan una acción: navegar, enviar, abrir, descargar o activar algo.

Criterios: TR-33

location; \.href; submit\(; \.click\(; window\.open; fetch\(; XMLHttpRequest; navigate; \.play\(; download; dispatchEvent (regex)

### `movimiento_dispositivo`

Código que reacciona al movimiento del dispositivo (agitar, inclinar).

Criterios: TR-35

DeviceMotionEvent; devicemotion; deviceorientation; DeviceOrientationEvent; shake; shake\.js; accelerometer (regex)

### `arrastre`

Nombres de clase o identificador de componentes que se operan arrastrando (listas ordenables, deslizadores, tableros).

Criterios: TR-36

sortable; draggable; drag-?drop; dnd; slider-handle; ui-slider; noui; range-slider; reorder; kanban; dropzone (regex)

### `indicacion_formato`

Palabras que indican que se explica el formato esperado de un dato.

Criterios: TR-46

formato; ejemplo; ej.; dd/mm; aaaa; sin puntos; sin guion; con guion; solo numeros; hasta; minimo; maximo; caracteres; @ (frase)

### `transaccion_sensible`

Palabras de formularios con consecuencias legales, financieras o de datos (pagos, contratos, declaraciones, eliminación de datos).

Criterios: TR-47

pago; pagar; transferencia; compra; contrato; firma; firmar; declaracion jurada; postulacion; postular; eliminar cuenta; borrar cuenta; anular; desistimiento; donacion; inscripcion; renuncia; solicitud de; cambiar clave; cambio de clave (frase)

### `confirmacion_transaccion`

Palabras que indican un paso o una casilla de verificación o confirmación antes de completar una operación.

Criterios: TR-47

confirmar; confirmo; acepto; declaro; certifico; conforme; revisar; revise; resumen; verificar; estoy de acuerdo; deshacer; cancelar (frase)

### `captcha`

Nombres de clase, identificador o dirección de pruebas de verificación humana (CAPTCHA), que suelen exigir una prueba cognitiva.

Criterios: TR-48

recaptcha; hcaptcha; captcha; turnstile; arkose; funcaptcha (regex)

### `entrada_redundante`

Textos de etiqueta que piden repetir un dato ya ingresado.

Criterios: TR-49

confirme su; confirmar correo; confirmar email; confirmar contrasena; confirmar clave; repita; repetir; reingrese; vuelva a ingresar; vuelva a escribir; ingrese nuevamente; reescriba (frase)

### `mensaje_estado`

Frases típicas de mensajes de estado que deberían anunciarse sin recibir el foco (envío, guardado, carga, resultados).

Criterios: TR-52

se ha enviado; se envio; enviado con exito; enviado correctamente; guardado; cargando; no se encontraron resultados; sin resultados; resultados encontrados; correctamente; su mensaje; operacion exitosa; procesando; error al (frase)

### `contenedor_mensaje`

Nombres de clase o identificador de contenedores de avisos: toasts, notificaciones y alertas.

Criterios: TR-52

toast; snackbar; notif; alert; flash; aviso; mensaje-; message-; status-msg (regex)

### `funcion_buscar`

Nombres con que se identifica la búsqueda del sitio (campo, botón o enlace). Sirve para reconocer esa vía de acceso y para comparar cómo se llama en cada página.

Criterios: TR-28, TR-42

buscar; buscador; busqueda; search (palabra)

### `via_mapa_sitio`

Texto o dirección de un enlace al mapa del sitio.

Criterios: TR-28

mapa del sitio; mapa de sitio; mapa web; mapa sitio; sitemap; site map (frase)

### `via_migas`

Nombres de clase, identificador o etiqueta de las migas de pan (ruta de navegación).

Criterios: TR-7, TR-28, TR-41

breadcrumb; migas; ruta-navegacion; ruta de navegacion; trail (regex)

### `via_indice`

Texto de enlaces a un índice, directorio o tabla de contenidos del sitio.

Criterios: TR-28

indice; directorio; tabla de contenidos; guia del sitio; todos los temas; a-z; a a la z (frase)

### `mecanismo_ayuda`

Textos de los mecanismos de ayuda: contacto, soporte, preguntas frecuentes, chat o teléfono.

Criterios: TR-43

ayuda; contacto; contactenos; contactanos; soporte; mesa de ayuda; preguntas frecuentes; faq; atencion ciudadana; atencion al ciudadano; chat; whatsapp; telefono; oirs; consultas y reclamos; help; support; contact (palabra)

### `funcion_inicio`

Nombres con que se identifica el enlace a la página de inicio.

Criterios: TR-42

inicio; home; portada; pagina principal; pagina de inicio (palabra)

### `funcion_acceso`

Nombres con que se identifica el acceso o inicio de sesión.

Criterios: TR-42

iniciar sesion; ingresar; acceder; login; mi cuenta; clave unica; claveunica; entrar; sign in; log in (palabra)

### `funcion_idioma`

Nombres con que se identifica el cambio de idioma.

Criterios: TR-42

idioma; language; english; espanol; ingles; lengua; select language (palabra)

### `funcion_imprimir`

Nombres con que se identifica la función de imprimir.

Criterios: TR-42

imprimir; print; version imprimible (palabra)

### `pagina_excepcional`

Palabras de la dirección, el título o el encabezado principal de páginas excepcionales (acceso, formularios, configuración, pagos): se excluyen de la comparación de la navegación y de las vías de acceso.

Criterios: TR-28, TR-41

login; logout; iniciar sesion; ingresar; acceso; mi cuenta; clave unica; claveunica; recuperar clave; olvido su clave; registro; registrarse; formulario; postulacion; solicitud; configuracion; ajustes; preferencias; pago; pagos; checkout (palabra)

## Umbrales actuales

| Umbral | Valor | Criterios | Qué controla |
|---|---|---|---|
| `max_candidatos_pagina` | 10 | TR-1, TR-7, TR-8, TR-9, TR-16, TR-54, TR-11, TR-29, TR-55, TR-56, TR-32, TR-33, TR-35, TR-36, TR-44, TR-46, TR-47, TR-48, TR-49, TR-52, TR-57, TR-42, TR-43 | Máximo de candidatos que se señalan por criterio y página, para no saturar la revisión. |
| `tamano_min_imagen_px` | 24 | TR-1 | Ancho y alto mínimos (px) de una imagen para revisar su texto alternativo; las más pequeñas suelen ser decorativas. |
| `largo_max_texto_corto` | 80 | TR-7 | Largo máximo (caracteres) de un texto para considerarlo un posible título. |
| `razon_tamano_titulo_falso` | 1.25 | TR-7 | Un texto es candidato a título si su letra es al menos esta cantidad de veces la del texto base. |
| `min_items_lista_falsa` | 3 | TR-7 | Cantidad mínima de elementos seguidos con viñeta escrita a mano para considerarlos una lista. |
| `largo_max_instruccion` | 220 | TR-9 | Largo máximo (caracteres) de un texto para buscar instrucciones con rasgos sensoriales. |
| `orientacion_lado_corto_px` | 390 | TR-10 | Lado corto (px) de la pantalla simulada al probar la orientación (un teléfono). |
| `orientacion_lado_largo_px` | 844 | TR-10 | Lado largo (px) de la pantalla simulada al probar la orientación. |
| `orientacion_perdida_contenido_pct` | 80 | TR-10 | Porcentaje de texto visible que debe desaparecer en una orientación para señalarlo. |
| `zoom_texto_ancho_px` | 640 | TR-14 | Ancho (px) de la ventana que simula ampliar el texto al 200 % (la mitad de 1280). |
| `alto_min_recorte_px` | 4 | TR-14, TR-17 | Texto que sobresale al menos esta cantidad de px de su contenedor se considera recortado. |
| `razon_contraste_componentes` | 3 | TR-16 | Contraste mínimo (razón) que exige WCAG entre un componente y el fondo. |
| `palabras_min_alt_imagen_texto` | 4 | TR-54 | Cantidad de palabras de un texto alternativo a partir de la cual la imagen parece contener una frase. |
| `largo_max_encabezado` | 120 | TR-29 | Largo máximo (caracteres) de un encabezado antes de señalarlo por demasiado largo. |
| `largo_min_contexto_enlace` | 20 | TR-55 | Cantidad de caracteres de texto alrededor de un enlace (en su párrafo, ítem o celda) a partir de la cual se considera que su contexto lo explica. |
| `palabras_min_idioma` | 6 | TR-56 | Cantidad mínima de palabras de un pasaje para intentar reconocer su idioma. |
| `coincidencias_min_idioma` | 3 | TR-56 | Cantidad mínima de palabras comunes de otro idioma que debe tener un pasaje para señalarlo. |
| `proporcion_min_palabras_vacias_pct` | 20 | TR-56 | Porcentaje mínimo de las palabras del pasaje que deben ser comunes de otro idioma para señalarlo. |
| `largo_max_mensaje_estado` | 120 | TR-52 | Largo máximo (caracteres) de un texto para considerarlo un posible mensaje de estado. |
| `max_enlaces_huella` | 60 | TR-7, TR-28, TR-41 | Máximo de enlaces de cada bloque de navegación que se guardan para compararlos entre páginas. |
| `min_enlaces_navegacion` | 3 | TR-7, TR-28, TR-41 | Cantidad mínima de enlaces de un bloque para considerarlo un mecanismo de navegación. |
| `similitud_min_navegacion_pct` | 60 | TR-41 | Porcentaje mínimo de enlaces en común para considerar que dos bloques de navegación de distintas páginas son el mismo mecanismo. |
| `min_comunes_navegacion` | 3 | TR-41 | Cantidad mínima de enlaces en común para comparar su orden entre dos páginas. |
| `paginas_min_comparacion` | 2 | TR-41, TR-42, TR-43 | Cantidad mínima de páginas evaluadas para comparar mecanismos repetidos entre ellas. |
| `vias_minimas` | 2 | TR-28 | Cantidad de vías distintas (navegación, búsqueda, mapa del sitio, migas, índice) que debe ofrecer el conjunto de páginas. |
| `paginas_min_vias` | 3 | TR-28 | Cantidad mínima de páginas evaluadas para dar por incumplida la falta de vías; con menos, queda para revisión. |
| `densidad_min_enlaces_menu_pct` | 85 | TR-7, TR-28, TR-41 | Porcentaje mínimo del texto de un bloque que debe ser texto de enlaces para considerarlo un menú de navegación aunque no esté marcado como tal. |
| `zona_superior_menu_pct` | 33 | TR-7, TR-28, TR-41 | Parte superior de la página (porcentaje de su alto) donde se buscan menús sin marcado; la cabecera y el pie se consideran siempre. |
| `min_campos_pagina_excepcional` | 4 | TR-28, TR-41 | Cantidad de campos de un formulario a partir de la cual la página se considera excepcional (acceso, trámite, configuración). |
| `min_enlaces_menu_firme` | 5 | TR-7 | Cantidad mínima de enlaces de un menú sin marcado, en una página sin ningún elemento de navegación, para declarar la infracción. |
