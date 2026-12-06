import pytest

from bot_accesibilidad import config
from bot_accesibilidad.analisis import matriz as m


def test_la_matriz_incluida_es_valida():
    criterios, sha = m.cargar_matriz(config.RUTA_MATRIZ)
    assert len(criterios) == 60 and len(sha) == 64
    assert sum(c["puntaje"] for c in criterios) == pytest.approx(100)


def test_se_rechaza_una_matriz_que_no_suma_100(tmp_path):
    texto = config.RUTA_MATRIZ.read_text(encoding="utf-8").replace(",3.4,", ",9.9,", 1)
    ruta = tmp_path / "m.csv"
    ruta.write_text(texto, encoding="utf-8")
    with pytest.raises(ValueError, match="no suman 100"):
        m.cargar_matriz(ruta)


def test_archivos_de_axe_coinciden_con_su_resumen():
    m.verificar_axe(config.RUTA_AXE)
    m.verificar_axe_es(config.RUTA_AXE_ES)


def test_todo_criterio_tiene_referencia_a_wcag_o_se_declara_sin_equivalente():
    criterios, _ = m.cargar_matriz(config.RUTA_MATRIZ)
    for c in criterios:
        refs = m.referencias(c)
        assert refs[0][1].startswith(m.SENADIS_URL)
        assert len(refs) == 2, c["id"]  # SENADIS + (WCAG o "sin equivalente")


def test_criterios_con_numeracion_distinta_apuntan_al_equivalente_por_nombre():
    criterios, _ = m.cargar_matriz(config.RUTA_MATRIZ)
    por_id = {c["id"]: c for c in criterios}
    assert m.referencias(por_id["TR-48"])[1][1].endswith("accessible-authentication-minimum")
    assert m.referencias(por_id["TR-57"])[1] == ("Sin equivalente en WCAG 2.2", None)
