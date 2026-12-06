from bot_accesibilidad.entorno import preferencias as pref


class UI:
    def __init__(self, interactivo=True, respuesta=True):
        self.interactivo, self.respuesta, self.avisos, self.preguntas = interactivo, respuesta, [], 0

    def avisar(self, t):
        self.avisos.append(t)

    def preguntar(self, t):
        self.preguntas += 1
        return self.respuesta


def test_leer_y_escribir_env_conserva_el_resto(tmp_path):
    env = tmp_path / ".env"
    env.write_text("# mi nota\nOTRA=1\nBOT_METRICAS=no\n", encoding="utf-8")
    pref.escribir_env(env, "BOT_METRICAS", "si")
    assert pref.leer_env(env) == {"OTRA": "1", "BOT_METRICAS": "si"}
    assert "# mi nota" in env.read_text(encoding="utf-8")


def test_primera_vez_pregunta_y_guarda_la_decision(tmp_path):
    env, ui = tmp_path / ".env", UI(respuesta=True)
    assert pref.decidir_metricas(None, 1, env, ui) is True
    assert ui.preguntas == 1 and pref.leer_env(env)["BOT_METRICAS"] == "si"
    assert pref.decidir_metricas(None, 2, env, ui) is True and ui.preguntas == 1  # ya no vuelve a preguntar


def test_recordatorio_cada_n_ejecuciones(tmp_path):
    env = tmp_path / ".env"
    env.write_text("BOT_METRICAS=no\nBOT_RECORDATORIO_CADA=3\n", encoding="utf-8")
    ui = UI()
    resultados = [pref.decidir_metricas(None, n, env, ui) for n in (1, 2, 3, 4, 6)]
    assert resultados == [False] * 5
    assert len(ui.avisos) == 2 and ".env" in ui.avisos[0] and "DESACTIVADO" in ui.avisos[0]  # ejecuciones 3 y 6


def test_sin_terminal_y_sin_decision_no_guarda_metricas(tmp_path):
    ui = UI(interactivo=False)
    assert pref.decidir_metricas(None, 1, tmp_path / ".env", ui) is False and ui.preguntas == 0


def test_la_opcion_de_linea_de_comandos_manda_y_no_toca_el_env(tmp_path):
    env = tmp_path / ".env"
    assert pref.decidir_metricas("si", 1, env, UI()) is True
    assert not env.exists()
