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
