"""Definición del esquema SQLite y sus migraciones."""
VERSION_ESQUEMA = 5
# Un esquema ya distribuido NUNCA se modifica: se sube de versión y se agrega aquí su migración.
# versión de origen -> columnas (tabla, columna, tipo) que se agregan para pasar a la siguiente. Las tablas nuevas las crea ESQUEMA.
MIGRACIONES = {
    1: [("hallazgo", "ayuda_url", "TEXT"), ("hallazgo", "como_corregir", "TEXT")],
    2: [("hallazgo", "ubicacion", "TEXT")],
    3: [("hallazgo", "detalle", "TEXT")],
    4: [],  # la versión 5 solo agrega tablas (revision_sitio y revision_veredicto), que crea ESQUEMA
}

ESQUEMA = """
CREATE TABLE IF NOT EXISTS ejecucion(id INTEGER PRIMARY KEY, fecha_inicio TEXT NOT NULL, fecha_termino TEXT,
  estado TEXT NOT NULL CHECK(estado IN('en_curso','interrumpida','completada')), version_bot TEXT NOT NULL,
  version_axe TEXT NOT NULL, parametros TEXT NOT NULL, hash_matriz TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sitio_ejecucion(id INTEGER PRIMARY KEY, ejecucion_id INTEGER NOT NULL REFERENCES ejecucion(id),
  nombre TEXT NOT NULL, dominio_base TEXT NOT NULL,
  estado TEXT NOT NULL CHECK(estado IN('pendiente','en_proceso','evaluado','parcial','no_evaluable')),
  modo TEXT NOT NULL CHECK(modo IN('normal','restrictivo')), motivo TEXT, paginas_completadas INTEGER NOT NULL DEFAULT 0,
  puntaje REAL, esfuerzo REAL, overlay_detectado INTEGER NOT NULL DEFAULT 0, proveedor_overlay TEXT);
CREATE TABLE IF NOT EXISTS pagina(id INTEGER PRIMARY KEY, sitio_ejecucion_id INTEGER NOT NULL REFERENCES sitio_ejecucion(id),
  url_solicitada TEXT NOT NULL, url_final TEXT, origen TEXT NOT NULL CHECK(origen IN('principal','subdominio_derivado')),
  capa INTEGER NOT NULL, profundidad INTEGER NOT NULL,
  estado TEXT NOT NULL CHECK(estado IN('pendiente','en_proceso','completada','error','omitida')),
  motivo TEXT, codigo_http INTEGER, duracion_ms INTEGER, intentos INTEGER);
CREATE TABLE IF NOT EXISTS resultado_criterio(id INTEGER PRIMARY KEY, pagina_id INTEGER NOT NULL REFERENCES pagina(id),
  tr_id TEXT NOT NULL, resultado TEXT NOT NULL CHECK(resultado IN('infraccion','sin_infraccion','no_aplicable','no_evaluable')),
  sujeto_revision INTEGER NOT NULL, n_elementos INTEGER NOT NULL,
  fuente_deteccion TEXT CHECK(fuente_deteccion IN('axe_core','modulo_propio','ambas')));
CREATE TABLE IF NOT EXISTS hallazgo(id INTEGER PRIMARY KEY, resultado_criterio_id INTEGER NOT NULL REFERENCES resultado_criterio(id),
  tipo TEXT NOT NULL CHECK(tipo IN('violacion','incompleto')), regla TEXT NOT NULL, descripcion TEXT NOT NULL,
  impacto TEXT, selector TEXT NOT NULL, fragmento_html TEXT, captura TEXT, ayuda_url TEXT, como_corregir TEXT, ubicacion TEXT, detalle TEXT);
-- Métricas de funcionamiento del bot: solo se escriben si el usuario las autoriza (ver entorno.preferencias)
CREATE TABLE IF NOT EXISTS metrica_ejecucion(id INTEGER PRIMARY KEY, ejecucion_id INTEGER NOT NULL REFERENCES ejecucion(id),
  duracion_s REAL, sitios INTEGER, sitios_evaluados INTEGER, sitios_parciales INTEGER, sitios_no_evaluables INTEGER,
  paginas_completadas INTEGER, paginas_omitidas INTEGER, paginas_error INTEGER, reintentos INTEGER, errores_analisis INTEGER,
  capturas_intentadas INTEGER, capturas_exitosas INTEGER, sistema_operativo TEXT, version_python TEXT, version_bot TEXT);
CREATE TABLE IF NOT EXISTS metrica_sitio(id INTEGER PRIMARY KEY, ejecucion_id INTEGER NOT NULL REFERENCES ejecucion(id),
  sitio_ejecucion_id INTEGER NOT NULL REFERENCES sitio_ejecucion(id), nombre TEXT, estado TEXT, modo TEXT, robots TEXT,
  paginas_completadas INTEGER, paginas_omitidas INTEGER, paginas_error INTEGER, duracion_total_s REAL,
  pagina_mediana_s REAL, pagina_p95_s REAL, reintentos INTEGER, bloqueos INTEGER, separacion_min_s REAL,
  enlaces_filtrados INTEGER, subdominios_evaluados INTEGER, dominios_inexistentes INTEGER,
  criterios_evaluados INTEGER, criterios_no_aplicables INTEGER, criterios_sin_cobertura INTEGER, criterios_no_evaluables INTEGER,
  criterios_sujetos_revision INTEGER, peso_evaluado REAL, errores_analisis INTEGER,
  capturas_intentadas INTEGER, capturas_exitosas INTEGER);
CREATE TABLE IF NOT EXISTS incidencia(id INTEGER PRIMARY KEY, ejecucion_id INTEGER NOT NULL REFERENCES ejecucion(id),
  sitio TEXT, url TEXT, tipo TEXT NOT NULL, detalle TEXT, fecha TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS revision_sitio(id INTEGER PRIMARY KEY, sitio_ejecucion_id INTEGER NOT NULL REFERENCES sitio_ejecucion(id),
  fecha TEXT NOT NULL, archivo TEXT, revisor1 TEXT, revisor2 TEXT, items INTEGER NOT NULL, revisados INTEGER NOT NULL,
  desacuerdos INTEGER NOT NULL, puntaje_original REAL, puntaje_revisado REAL, esfuerzo_original REAL, esfuerzo_revisado REAL,
  estrellas_originales REAL, estrellas_revisadas REAL);
CREATE TABLE IF NOT EXISTS revision_veredicto(id INTEGER PRIMARY KEY, revision_sitio_id INTEGER NOT NULL REFERENCES revision_sitio(id),
  item TEXT NOT NULL, tr_id TEXT NOT NULL, veredicto1 TEXT, observaciones1 TEXT, veredicto2 TEXT, observaciones2 TEXT, veredicto_final TEXT);
"""
