from bot_accesibilidad.rastreo.alcance import clasificar, normalizar, patron_url, sin_www, url_valida


def test_patron_agrupa_articulos_con_identificador():
    assert patron_url("https://www.sii.cl/12344") == patron_url("https://www.sii.cl/72346") == "/{v}"
    assert patron_url("https://www.sii.cl/noticias/ley-de-presupuestos-del-sector") == "/noticias/{v}"


def test_patron_no_confunde_secciones_con_una_cifra_suelta():
    # w3-channel.html contiene un "3" pero no es un identificador: las secciones deben seguir siendo distintas
    a = patron_url("https://www.dt.gob.cl/portal/1626/w3-channel.html")
    b = patron_url("https://www.dt.gob.cl/legislacion/1624/w3-channel.html")
    c = patron_url("https://www.dt.gob.cl/portal/1626/alt-contents.html")
    assert len({a, b, c}) == 3


def test_patron_ignora_valores_de_la_consulta():
    assert patron_url("https://x.cl/ayuda?id=5&x=1") == patron_url("https://x.cl/ayuda?id=9&x=2") == "/ayuda?id&x"


def test_clasificar_hosts():
    assert clasificar("www.sii.cl", {"sii.cl"}, "sii.cl") == "principal"
    assert clasificar("zeusr.sii.cl", {"www.sii.cl"}, "sii.cl") == "derivado"
    assert clasificar("otro.cl", {"www.sii.cl"}, "sii.cl") == "externo"


def test_normalizar_y_validar():
    assert normalizar("HTTPS://WWW.Sii.CL/a#seccion") == "https://www.sii.cl/a"
    assert sin_www("www.sii.cl") == "sii.cl"
    assert url_valida("https://sii.cl") and not url_valida("sii.cl") and not url_valida("ftp://sii.cl")
