"""Pauta 1.2 (Multimedia dependiente del tiempo): TR-2, TR-3, TR-4, TR-5 y TR-6.

El bot no reproduce audio ni video (eso exigiría pulsar botones, lo que está prohibido) y NO descarga ningún archivo de medios ni de subtítulos:
las únicas peticiones de red son las de la propia navegación y las que la página hace por sí sola al cargar. Trabaja con lo que está en el código:
etiquetas <audio> y <video>, pistas <track>, reproductores incrustados de terceros (YouTube, Vimeo, Twitch...) y enlaces o textos cercanos
que ofrezcan una transcripción o una audiodescripción. Casi todo lo que encuentra es un *candidato* («conviene revisar este elemento»):
los reproductores de terceros no se pueden inspeccionar desde fuera, y la existencia de una transcripción no garantiza que sea completa.
"""
from bot_accesibilidad.analisis.modulos import criterio
from bot_accesibilidad.analisis.modulos.utilidades import JS_RUTA_UNICA, nuevo_hallazgo

MAX_ELEMENTOS = 15  # por página

# Función JS: inventario de los medios de la página (compartido por todos los criterios de esta pauta y por TR-12 y TR-24)
JS_MEDIOS = r"""() => {
""" + JS_RUTA_UNICA + r"""
  const PROV = [[/(youtube(-nocookie)?\.com\/(embed|live)|youtu\.be\/)/i, 'YouTube'], [/player\.vimeo\.com/i, 'Vimeo'],
    [/(player\.twitch\.tv|twitch\.tv\/embed)/i, 'Twitch'], [/facebook\.com\/plugins\/video/i, 'Facebook'],
    [/dailymotion\.com\/embed/i, 'Dailymotion'], [/(wistia\.(com|net)|fast\.wistia)/i, 'Wistia']];
  const ALT = /transcrip|texto alternativo|versi[oó]n (en )?texto|descripci[oó]n (en )?texto|resumen en texto|lengua de se[nñ]as|subt[ií]tulos? descargable/i;
  const AD = /audio ?descrip|descripci[oó]n de audio|audio description|audio-described|con audiodescripci/i;
  const EN_VIVO = /\b(en vivo|en directo|transmisi[oó]n en vivo|live stream|livestream|streaming en vivo)\b|\blive\b/i;
  const visible = e => { const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
    return r.width > 1 && r.height > 1 && cs.visibility !== 'hidden' && cs.display !== 'none'; };
  const nombre = e => (e.getAttribute('aria-label') || e.title || e.textContent || '').trim().slice(0, 120);
  // texto de los alrededores: hasta 3 ancestros (figura, tarjeta, sección), sin salir del <main>/<body>
  const entorno = e => { let n = e, texto = '', enlaces = [];
    for (let i = 0; i < 3 && n.parentElement && n.parentElement !== document.body && n.parentElement.tagName !== 'MAIN'; i++) n = n.parentElement;
    for (const x of n.querySelectorAll('a,button,summary,details,figcaption,[role=button]')) enlaces.push(nombre(x) + ' ' + (x.getAttribute('href') || ''));
    texto = (n.innerText || '').slice(0, 1500); return {texto, enlaces: enlaces.join(' | ')}; };
  const out = [];
  for (const e of document.querySelectorAll('audio,video,iframe,embed,object')) {
    const tag = e.tagName.toLowerCase(), src = e.currentSrc || e.src || e.getAttribute('data') || e.getAttribute('src') || '';
    let prov = null, tipo = tag;
    if (tag === 'iframe' || tag === 'embed' || tag === 'object') { const p = PROV.find(x => x[0].test(src)); if (!p) continue; prov = p[1]; tipo = 'tercero'; }
    if (!visible(e) && tipo !== 'audio') continue;  // un <audio> sin controles puede no tener caja pero sí sonar
    const env = entorno(e), q = (src.split('?')[1] || '').toLowerCase();
    const desc = (e.getAttribute('aria-describedby') || '').split(/\s+/).map(i => document.getElementById(i)).filter(Boolean).map(x => x.textContent).join(' ');
    const pistas = [...e.querySelectorAll('track')].map(t => ({kind: (t.kind || t.getAttribute('kind') || 'subtitles').toLowerCase(),
      lang: (t.getAttribute('srclang') || '').toLowerCase(), label: t.label || '', src: t.src || '', def: t.default}));
    const aria = (e.getAttribute('aria-hidden') || '') === 'true' || ['presentation', 'none'].includes(e.getAttribute('role') || '');
    const vivo = tipo === 'tercero' ? /\/live\b|live_stream|livestream|[?&]live=1/i.test(src)
      : (tipo === 'video' || tipo === 'audio') ? (e.duration === Infinity || /\.m3u8(\?|$)/i.test(src)) : false;
    out.push({tipo, prov, sel: ruta(e), html: e.outerHTML.slice(0, 600), src: src.slice(0, 300),
      autoplay: tipo === 'tercero' ? /(^|&)autoplay=1/.test(q) : (e.autoplay || e.hasAttribute('autoplay')),
      silencio: tipo === 'tercero' ? /(^|&)(mute|muted)=1/.test(q) : (e.muted || e.hasAttribute('muted')),
      bucle: tipo === 'tercero' ? /(^|&)loop=1/.test(q) : e.loop, controles: tipo === 'tercero' ? true : e.controls,
      reproduciendo: tipo === 'video' || tipo === 'audio' ? !e.paused && !e.ended : false,
      duracion: (tipo === 'video' || tipo === 'audio') && isFinite(e.duration) ? Math.round(e.duration * 10) / 10 : null,
      cc_forzado: /(^|&)cc_load_policy=1/.test(q), pistas, decorativo: aria, ancho: Math.round(e.getBoundingClientRect().width), alto: Math.round(e.getBoundingClientRect().height),
      etiqueta: nombre(e) + ' ' + desc, alternativa: ALT.test(env.enlaces) || ALT.test(env.texto) || desc.length > 120 || ALT.test(e.getAttribute('aria-label') || ''),
      audiodesc: pistas.some(t => t.kind === 'descriptions') || AD.test(env.enlaces) || AD.test(env.texto),
      vivo: vivo || (EN_VIVO.test(env.texto.slice(0, 400)) && tipo === 'tercero' && !/\b(grabaci|reemisi|repetici|rebroadcast)/i.test(env.texto))});
    if (out.length >= 40) break;
  }
  return out;
}"""

def inventario(page, ctx=None):
    """Inventario de medios de la página, calculado una sola vez y compartido entre criterios."""
    calcular = lambda: page.evaluate(JS_MEDIOS)
    return ctx.memo("medios", calcular) if ctx is not None else calcular()


def _h(tr, tipo, desc, m, detalle, corregir):
    return nuevo_hallazgo(tr, tipo, desc, m["sel"], m["html"], detalle=detalle, como_corregir=corregir)


def _nombre_medio(m):
    return {"audio": "audio", "video": "video"}.get(m["tipo"], f"reproductor de {m['prov']}")


def _mayuscula(texto):
    return texto[:1].upper() + texto[1:]  # str.capitalize() pondría en minúscula el resto («youtube»)


# ------------------------------------------------------------------ TR-2: solo audio o solo video pregrabado
@criterio("TR-2")
def solo_audio_o_solo_video(page, ctx=None):
    """Audio sin transcripción cercana y videos sin sonido (mudos, en bucle o automáticos, sin controles) sin alternativa. Un video sin
    sonido de fondo puramente decorativo no la necesita: el bot lo marca igual como candidato para que una persona lo confirme."""
    medios, hs = inventario(page, ctx), []
    cand = 0
    for m in medios:
        if m["decorativo"] or m["vivo"]:
            continue
        solo_video = m["tipo"] == "video" and m["silencio"] and not m["controles"] and not m["pistas"]
        if m["tipo"] != "audio" and not solo_video:
            continue
        cand += 1
        if m["alternativa"] or m["etiqueta"].strip() and len(m["etiqueta"].strip()) > 40:
            continue
        if len(hs) < MAX_ELEMENTOS:
            hs.append(_h("TR-2", "incompleto",
                         "Audio sin una transcripción cercana" if m["tipo"] == "audio" else "Video sin sonido y sin una alternativa textual cercana",
                         m, "No se encontró un enlace o texto de «transcripción» o «descripción» junto al elemento.",
                         "Ofrezca una transcripción completa del audio, o una descripción en texto del video (salvo que sea solo decorativo; en ese caso márquelo con aria-hidden=\"true\")."))
    if cand == 0:
        return "no_aplicable", []
    return "sin_infraccion", hs  # nunca «infracción»: no hay forma de saber si la transcripción es completa


# ------------------------------------------------------------------ TR-3: subtítulos
@criterio("TR-3")
def subtitulos(page, ctx=None):
    """Complementa la regla `video-caption` de axe-core (que solo mira videos propios sin pista de subtítulos): declara el idioma de las
    pistas que sí existen (para que una persona lo confirme) y señala los reproductores de terceros, cuyos subtítulos no se pueden ver
    desde fuera. No descarga los archivos de subtítulos."""
    medios, hs = inventario(page, ctx), []
    hay = False
    for m in medios:
        if m["decorativo"] or m["vivo"]:
            continue
        if m["tipo"] == "tercero":
            hay = True
            if len(hs) < MAX_ELEMENTOS:
                extra = " La dirección del reproductor fuerza los subtítulos (cc_load_policy=1)." if m["cc_forzado"] else ""
                hs.append(_h("TR-3", "incompleto", f"Video de {m['prov']}: no se pueden comprobar sus subtítulos desde fuera del reproductor",
                             m, "El bot no activa reproductores ni pulsa sus controles." + extra,
                             "Compruebe en el reproductor que el video tenga subtítulos (botón «CC») y que reflejen lo que se dice."))
            continue
        if m["tipo"] != "video" or (m["silencio"] and not m["controles"]):
            continue  # un video mudo no tiene diálogo que subtitular
        hay = True
        pistas = [t for t in m["pistas"] if t["kind"] in ("captions", "subtitles")]
        for t in pistas:  # el idioma se declara en el reporte para que una persona lo confirme; el bot no abre el archivo de subtítulos
            if len(hs) >= MAX_ELEMENTOS:
                break
            if t["lang"]:
                hs.append(_h("TR-3", "incompleto", f"Video con una pista de subtítulos declarada en «{t['lang']}»", m,
                             "El bot no abre el archivo de subtítulos: solo informa lo que el código declara.",
                             "Compruebe que los subtítulos aparezcan, estén en el idioma declarado y reflejen lo que se dice."))
            else:
                hs.append(_h("TR-3", "incompleto", "La pista de subtítulos no declara su idioma", m,
                             "Falta el atributo srclang.", "Agregue srclang=\"es\" (o el idioma que corresponda) a la etiqueta <track>."))
    if not hay:
        return "no_aplicable", []
    return "sin_infraccion", hs


# ------------------------------------------------------------------ TR-4 y TR-6: audiodescripción
@criterio("TR-4")
def audiodescripcion_o_alternativa(page, ctx=None):
    """Video con sonido sin audiodescripción ni alternativa textual (transcripción con la descripción visual) cercana."""
    medios, hs, hay = inventario(page, ctx), [], False
    for m in medios:
        if m["decorativo"] or m["vivo"] or m["tipo"] == "audio" or (m["tipo"] == "video" and m["silencio"] and not m["controles"]):
            continue
        hay = True
        if m["audiodesc"] or m["alternativa"] or len(m["etiqueta"].strip()) > 120 or len(hs) >= MAX_ELEMENTOS:
            continue
        hs.append(_h("TR-4", "incompleto", f"{_mayuscula(_nombre_medio(m))} sin audiodescripción ni alternativa textual cercana", m,
                     "No se encontró una pista de descripciones ni un enlace o texto de «transcripción» o «audiodescripción» junto al video.",
                     "Ofrezca una versión con audiodescripción, o una alternativa en texto que cuente también lo que se ve en pantalla."))
    return ("sin_infraccion", hs) if hay else ("no_aplicable", [])


@criterio("TR-6")
def audiodescripcion(page, ctx=None):
    """Nivel AA: a diferencia de TR-4, una transcripción no basta; hace falta una audiodescripción real (pista `descriptions` o una
    versión audiodescrita enlazada)."""
    medios, hs, hay = inventario(page, ctx), [], False
    for m in medios:
        if m["decorativo"] or m["vivo"] or m["tipo"] == "audio" or (m["tipo"] == "video" and m["silencio"] and not m["controles"]):
            continue
        hay = True
        if m["audiodesc"] or len(hs) >= MAX_ELEMENTOS:
            continue
        hs.append(_h("TR-6", "incompleto", f"{_mayuscula(_nombre_medio(m))} sin audiodescripción detectable", m,
                     "No hay una pista de descripciones ni un enlace a una versión audiodescrita. Si todo lo importante del video se dice en su "
                     "audio, no hace falta audiodescripción.",
                     "Agregue una pista <track kind=\"descriptions\"> o enlace una versión con audiodescripción."))
    return ("sin_infraccion", hs) if hay else ("no_aplicable", [])


# ------------------------------------------------------------------ TR-5: transmisiones en vivo
JS_ENLACES_EN_VIVO = r"""() => {
""" + JS_RUTA_UNICA + r"""
  const out = [];
  for (const a of document.querySelectorAll('a[href]')) {
    const t = (a.innerText || a.getAttribute('aria-label') || '').trim();
    if (/\b(en vivo|en directo|transmisi[oó]n en vivo|live)\b/i.test(t) && /(youtube\.com|youtu\.be|twitch\.tv|facebook\.com|vimeo\.com|zoom\.us|\/vivo|\/live|\/directo)/i.test(a.href)
        && a.getBoundingClientRect().width > 1) out.push({sel: ruta(a), href: a.href.slice(0, 200), texto: t.slice(0, 80), html: a.outerHTML.slice(0, 300)});
    if (out.length >= 5) break;
  }
  return out;
}"""


@criterio("TR-5")
def subtitulado_en_vivo(page, ctx=None):
    """Detecta reproductores y enlaces de transmisiones en vivo y deja el aviso: el subtitulado en tiempo real solo se puede comprobar
    mirando la transmisión mientras ocurre."""
    medios, hs = inventario(page, ctx), []
    vivos = [m for m in medios if m["vivo"] and not m["decorativo"]]
    for m in vivos[:MAX_ELEMENTOS]:
        hs.append(_h("TR-5", "incompleto", f"Transmisión en vivo detectada ({_nombre_medio(m)})", m,
                     "El sitio parece estar transmitiendo (o preparado para transmitir) en vivo. El bot no puede ver si hay subtitulado en tiempo real.",
                     "Verifique durante la transmisión que haya subtitulado en tiempo real (por ejemplo, el botón «CC» del reproductor o un servicio de subtitulado)."))
    for e in page.evaluate(JS_ENLACES_EN_VIVO):
        if len(hs) < MAX_ELEMENTOS:
            hs.append(nuevo_hallazgo("TR-5", "incompleto", "Enlace a una transmisión en vivo", e["sel"], e["html"],
                                     detalle=f"El enlace «{e['texto']}» lleva a {e['href']}. El bot no abre sitios externos.",
                                     como_corregir="Verifique que esa transmisión ofrezca subtitulado en tiempo real."))
    return ("sin_infraccion", hs) if hs else ("no_aplicable", [])
