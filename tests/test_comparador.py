"""Pruebas del comparador: fuga de información, precio, riesgo y secciones."""

import pandas as pd
import pytest

from src.data.limpieza import limpiar_cierre
from src.evaluation.evaluar_comparador import (
    estimar_y_unir,
    evaluar_rankings,
    solo_ranking,
)
from src.features.historial import resumir_historial
from src.models.comparador import SIN_DATO, comparar_cultivos, dar_formato
from tests.ayudas import fila

MEDIDAS = [
    "Sembrada",
    "Cosechada",
    "Siniestrada",
    "Volumenproduccion",
    "Valorproduccion",
    "Rendimiento",
    "Preciomediorural",
]


def adulterar(limpio, anios):
    """Cambia por completo las medidas de los años indicados."""
    copia = limpio.copy()
    copia.loc[copia["Anio"].isin(anios), MEDIDAS] = 999_999.0
    return copia


def historial(config, filas, anio_objetivo=2025):
    """Limpia unas filas de ejemplo y resume su historial."""
    return resumir_historial(
        limpiar_cierre(pd.DataFrame(filas), config), anio_objetivo, config
    )


# --- Fuga de información ---


@pytest.mark.parametrize("anio", [2022, 2023, 2024, 2025])
def test_sin_fuga_el_futuro_no_cambia_la_estimacion(limpio, config, anio):
    """Si alteramos o borramos el año objetivo y los siguientes, nada debe cambiar."""
    original = resumir_historial(limpio, anio, config)
    futuro = [a for a in config["anios"] if a >= anio]

    alterado = resumir_historial(adulterar(limpio, futuro), anio, config)
    borrado = resumir_historial(limpio[limpio["Anio"] < anio], anio, config)

    pd.testing.assert_frame_equal(original, alterado)
    pd.testing.assert_frame_equal(original, borrado)
    assert original["anios_incluidos"].map(max).max() < anio


def test_el_pasado_si_cambia_la_estimacion(limpio, config):
    """Control: si esta fallara, la prueba anterior no estaría midiendo nada."""
    original = resumir_historial(limpio, 2024, config)
    alterado = resumir_historial(adulterar(limpio, [2023]), 2024, config)
    assert not original["valor_por_ha"].equals(alterado["valor_por_ha"])


def test_evaluar_2024_no_usa_2025(limpio, config):
    tablas = []
    for datos in [limpio, adulterar(limpio, [2025])]:
        ranking = solo_ranking(estimar_y_unir(datos, 2024, config), config)
        tablas.append(evaluar_rankings(ranking)[0])
    pd.testing.assert_frame_equal(*tablas)


# --- Precio ---


def test_precio_es_la_mediana_de_los_ultimos_tres_disponibles(config):
    # Precios por tonelada: 1,000 (2021), 2,000 (2022), inválido (2023), 9,000 (2024).
    valores = {2021: 100_000.0, 2022: 200_000.0, 2023: 100.0, 2024: 900_000.0}
    filas = [fila(Anio=a, Valorproduccion=v) for a, v in valores.items()]
    unica = historial(config, filas).iloc[0]
    assert unica["precio_esperado"] == 2_000  # 2023 se salta y entra 2021


def test_precio_ignora_los_anios_mas_viejos(config):
    valores = {2021: 100_000.0, 2022: 500_000.0, 2023: 600_000.0, 2024: 700_000.0}
    filas = [fila(Anio=a, Valorproduccion=v) for a, v in valores.items()]
    assert historial(config, filas).iloc[0]["precio_esperado"] == 6_000


# --- Riesgo y avisos ---


def test_anio_ausente_no_cuenta_como_cero_perdidas(config):
    # 10 de 100 ha perdidas cada año; 2023 no tiene registro.
    filas = [
        fila(Anio=a, Sembrada=100.0, Cosechada=90.0, Siniestrada=10.0)
        for a in [2021, 2022, 2024]
    ]
    unica = historial(config, filas).iloc[0]
    assert unica["riesgo"] == pytest.approx(0.10)  # y no 30 / 400
    assert unica["anios_incluidos"] == [2021, 2022, 2024]
    assert unica["anios_faltantes"] == [2023]
    assert "Falta 2023: no se sabe si hubo pérdidas" in unica["aviso"]


def test_aviso_distingue_cultivo_no_publicado_en_2021(config):
    filas = [fila(Anio=a) for a in [2022, 2023, 2024]]
    aviso = historial(config, filas).iloc[0]["aviso"]
    assert aviso == "Falta 2021: no se publicó este cultivo"


def test_aviso_agrupa_los_anios_faltantes(config):
    # El otro cultivo demuestra que en 2021 sí hubo publicación.
    filas = [fila(Anio=2024), fila(Anio=2021, Idcultivo=2, Nomcultivo="Frijol")]
    maiz = historial(config, filas).set_index("cultivo").loc["Maíz grano"]
    assert maiz["aviso"] == (
        "Poco historial; Falta 2021: no se publicó este cultivo; "
        "Faltan 2022 y 2023: no se sabe si hubo pérdidas"
    )


def test_perdida_total_cuenta_en_el_riesgo_y_se_avisa(config):
    filas = [fila(Anio=a) for a in [2021, 2022, 2023]]
    filas.append(
        fila(
            Anio=2024,
            Cosechada=0.0,
            Siniestrada=10.0,
            Volumenproduccion=0.0,
            Valorproduccion=0.0,
        )
    )
    unica = historial(config, filas).iloc[0]
    assert unica["riesgo"] == pytest.approx(10 / 40)
    assert unica["rendimiento_esperado"] == 10  # solo años con cosecha
    assert "Años sin cosecha: 1" in unica["aviso"]


def test_sin_datos_se_muestra_sin_dato_y_no_cero(config):
    vacia = fila(
        Anio=2024,
        Sembrada=0.0,
        Cosechada=0.0,
        Volumenproduccion=0.0,
        Valorproduccion=0.0,
    )
    visible = dar_formato(historial(config, [vacia])).iloc[0]
    for columna in ["Rendimiento (t/ha)", "Precio ($/t)", "Valor ($/ha)", "Riesgo"]:
        assert visible[columna] == SIN_DATO


# --- Secciones ---


def test_secciones_no_se_mezclan(limpio, config):
    tablas = comparar_cultivos(
        limpio, "Ixmiquilpan", "Primavera-Verano", "Riego", 2024, config
    )
    minimo = config["minimo_anios_historial"]
    assert (tablas["ranking"]["anios_historial"] >= minimo).all()
    assert (tablas["poco_historial"]["anios_historial"] < minimo).all()
    assert tablas["poco_historial"]["aviso"].str.contains("Poco historial").all()
    assert tablas["perennes"]["es_perenne"].all()
    assert not tablas["ranking"]["es_perenne"].any()
    assert tablas["ranking"]["valor_por_ha"].is_monotonic_decreasing
    assert all(len(tabla) > 0 for tabla in tablas.values())


def test_municipio_inexistente_da_un_mensaje_claro(limpio, config):
    with pytest.raises(ValueError, match="Actopan"):
        comparar_cultivos(limpio, "Actopam", "Primavera-Verano", "Riego", 2025, config)
