import pytest

from bot_accesibilidad import config
from bot_accesibilidad.analisis import puntuacion
from bot_accesibilidad.analisis.matriz import cargar_matriz
from bot_accesibilidad.modelos import Hallazgo, PaginaEvaluada, ResultadoCriterio, Sitio
from bot_accesibilidad.reportes.pdf_sitio import reporte_sitio
from bot_accesibilidad.reportes.pdf_unificado import reporte_unificado


def _sitio(nombre, sid, con_infraccion=True):
    matriz, _ = cargar_matriz(config.RUTA_MATRIZ)
    res = {m["id"]: ResultadoCriterio("sin_infraccion", fuente="axe_core") for m in matriz}
    res["TR-2"] = ResultadoCriterio("no_aplicable", fuente="axe_core")
    if con_infraccion:
        res["TR-1"] = ResultadoCriterio("infraccion", fuente="axe_core", hallazgos=[
            Hallazgo("violacion", "image-alt", "Las imágenes deben tener texto alternativo", fragmento="<img src='a.png'>",
                     ubicacion="Imagen sin texto alternativo\nEn el pie de página\nParte inferior de la página (≈98 %)")])
    S = Sitio(nombre=nombre, url="https://x.cl/", base="x.cl", sid=sid, carpeta=".", paginas=[PaginaEvaluada("https://x.cl/", res)])
    puntuacion.cerrar_sitio(S, matriz)
    return S, matriz


def test_reporte_de_sitio_y_unificado_con_marcadores(tmp_path):
    (a, matriz), (b, _) = _sitio("Sitio A", 1), _sitio("Sitio B", 2, con_infraccion=False)
    sin_eval = Sitio(nombre="Bloqueado", url="https://y.cl/", base="y.cl", sid=3, estado="no_evaluable", motivo="HTTP 403")
    reporte_sitio(tmp_path / "a.pdf", a, matriz, "t", "f")
    reporte_unificado(tmp_path / "u.pdf", [a, b, sin_eval], matriz, "t", "f")
    for nombre in ("a.pdf", "u.pdf"):
        datos = (tmp_path / nombre).read_bytes()
        assert datos.startswith(b"%PDF-1.") and b"/Outlines" in datos


def test_la_portada_separa_tres_categorias_y_hay_una_seccion_de_criterios_sujetos_a_revision(tmp_path):
    import shutil
    import subprocess
    matriz, _ = cargar_matriz(config.RUTA_MATRIZ)
    res = {m["id"]: ResultadoCriterio("sin_infraccion", fuente="axe_core") for m in matriz}
    res["TR-1"] = ResultadoCriterio("infraccion", fuente="axe_core", hallazgos=[Hallazgo("violacion", "image-alt", "d", fragmento="<img>")])
    res["TR-27"] = ResultadoCriterio("sin_infraccion", fuente="modulo_propio", sujeto=True, hallazgos=[
        Hallazgo("incompleto", "modulo_TR-27", "El foco retrocede", selector="a#c", fragmento="<a id='c'>", ubicacion="Enlace «tres»", detalle="Sube 1900 px")])
    S = Sitio(nombre="Sitio", url="https://x.cl/", base="x.cl", sid=1, carpeta=".", paginas=[PaginaEvaluada("https://x.cl/", res)])
    puntuacion.cerrar_sitio(S, matriz)
    info = S.info["TR-27"]
    assert info["sujeto"] and len(info["por_revisar"]) == 1 and info["por_revisar"][0].url == "https://x.cl/" and not info["paginas_infr"]
    reporte_sitio(tmp_path / "s.pdf", S, matriz, "t", "f")
    if shutil.which("pdftotext"):
        texto = subprocess.run(["pdftotext", "-layout", str(tmp_path / "s.pdf"), "-"], capture_output=True, text=True).stdout
        assert "Criterios sujetos a revisión" in texto and "Criterios que cumplen solo en lo evaluado" in texto
        assert "Qué no verifica la evaluación automática" in texto and "Sube 1900 px" in texto
