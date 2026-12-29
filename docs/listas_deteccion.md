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

No edite el archivo distribuido: se sobrescribe al actualizar el bot. Cree un archivo **`listas_personalizadas.toml`** en la carpeta desde la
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
- Los números (cantidad máxima de elementos, distancias, duraciones) no están en estas listas: están en `config.py` y en las constantes de cada módulo.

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

