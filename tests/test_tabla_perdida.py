"""Pruebas de la tabla de pérdida (experimento del notebook 07b).

Son las mismas pruebas contra fuga de información que tiene la tabla de rendimiento, más
las reglas propias: qué es una pérdida y qué filas entran.
"""

import copy

import pandas as pd
import pytest

from src.data.limpieza import limpiar_cierre
from src.features.historial import COMBINACION
from src.features.tabla_perdida import (
    COLUMNAS_PERDIDA,
    VARIABLES_PERDIDA,
    construir_tabla_perdida,
    contar_perdidas,
    dividir_por_esquema,
    preparar_candidatas_perdida,
)
from tests.ayudas import adulterar, fila

CLAVE_TABLA = ["anio_objetivo", *COMBINACION]


@pytest.fixture(scope="module")
def tabla(limpio, config):
    return construir_tabla_perdida(limpio, config)


def temporal(anio, siniestrada=0.0, **cambios):
    """Maíz grano de temporal, 10 ha sembradas. Lo que no se pierde, se cosecha."""
    cosechada = 10.0 - siniestrada
    base = {
        "Anio": anio,
        "Idmodalidad": 2,
        "Nommodalidad": "Temporal",
        "Siniestrada": siniestrada,
        "Cosechada": cosechada,
        "Volumenproduccion": 2 * cosechada,
        "Valorproduccion": 10_000 * cosechada,
    }
    return fila(**{**base, **cambios})


def limpiar(filas, config):
    return limpiar_cierre(pd.DataFrame(filas), config)


def tabla_de(filas, config):
    return construir_tabla_perdida(limpiar(filas, config), config)


# --- Fuga de información ---


@pytest.mark.parametrize("anio", [2022, 2023, 2024])
def test_ninguna_variable_sale_del_anio_objetivo_ni_de_uno_posterior(
    limpio, config, anio
):
    """Si alteramos el año objetivo y los siguientes, sus variables no cambian."""
    futuro = [a for a in config["anios"] if a >= anio]
    original = preparar_candidatas_perdida(limpio, config)
    alterada = preparar_candidatas_perdida(adulterar(limpio, futuro), config)

    columnas = [*CLAVE_TABLA, *VARIABLES_PERDIDA]
    hasta_objetivo = original["anio_objetivo"] <= anio
    pd.testing.assert_frame_equal(
        original.loc[hasta_objetivo, columnas], alterada.loc[hasta_objetivo, columnas]
    )


def test_el_anio_anterior_si_cambia_las_variables(limpio, config):
    """Control: si esta fallara, la prueba anterior no estaría midiendo nada."""
    original = preparar_candidatas_perdida(limpio, config)
    alterada = preparar_candidatas_perdida(adulterar(limpio, [2023]), config)
    de_2024 = original["anio_objetivo"] == 2024
    for variable in VARIABLES_PERDIDA:
        antes, despues = original.loc[de_2024, variable], alterada.loc[de_2024]
        assert not antes.equals(despues[variable]), variable


def test_la_tabla_no_trae_medidas_del_mismo_anio(tabla):
    """Del año objetivo solo queda la respuesta: si hubo pérdida o no."""
    assert list(tabla.columns) == COLUMNAS_PERDIDA
    prohibidas = {
        "Sembrada",
        "Cosechada",
        "Siniestrada",
        "Volumenproduccion",
        "Valorproduccion",
        "Rendimiento",
        "Preciomediorural",
        "con_cosecha",
        "proporcion_siniestrada",
    }
    assert not prohibidas & set(tabla.columns)
    assert "perdida" not in VARIABLES_PERDIDA


def test_los_anios_de_historial_no_son_variable():
    """El equipo la retiró de cualquier modelo nuevo el 15 de diciembre de 2026."""
    assert "anios_historial" not in VARIABLES_PERDIDA


# --- 2025 sigue cerrado ---


def test_2025_no_aparece_ni_influye(limpio, config, tabla):
    assert tabla["anio_objetivo"].max() == 2024
    alterada = construir_tabla_perdida(adulterar(limpio, [2025]), config)
    pd.testing.assert_frame_equal(tabla, alterada)
    assert 2025 not in contar_perdidas(limpio, config).index


def test_no_se_puede_pedir_2025(limpio, config):
    abierta = copy.deepcopy(config)
    abierta["experimentos"]["perdida"]["esquema"]["falsas_alarmas"] = [2024, 2025]
    with pytest.raises(ValueError, match="2025"):
        construir_tabla_perdida(limpio, abierta)


# --- Esquema provisional ---


def test_cada_parte_tiene_su_anio(tabla, config):
    partes = dividir_por_esquema(tabla, config)
    anios = {nombre: set(parte["anio_objetivo"]) for nombre, parte in partes.items()}
    assert anios == {
        "entrenamiento": {2022},
        "validacion": {2023},
        "falsas_alarmas": {2024},
    }
    assert sum(len(parte) for parte in partes.values()) == len(tabla)


def test_mismos_resultados_con_las_filas_en_otro_orden(limpio, config, tabla):
    revuelta = construir_tabla_perdida(limpio.sample(frac=1, random_state=42), config)
    pd.testing.assert_frame_equal(tabla, revuelta)


# --- Qué filas entran ---


def test_una_fila_por_combinacion_y_anio(tabla):
    assert not tabla.duplicated(CLAVE_TABLA).any()


def test_solo_maiz_grano_de_temporal_en_tonelada(config):
    filas = []
    for anio in [2021, 2022]:
        filas += [
            temporal(anio),
            temporal(anio, Idmodalidad=1, Nommodalidad="Riego"),
            temporal(anio, Idcultivo=2, Nomcultivo="Cebada grano"),
            temporal(anio, Idunidadmedida=2, Nomunidad="Manojo"),
        ]
    assert len(tabla_de(filas, config)) == 1


def test_las_perdidas_totales_si_entran(config):
    """La tabla de rendimiento las excluye; aquí son los casos que más importan."""
    unica = tabla_de([temporal(2021), temporal(2022, siniestrada=10.0)], config).iloc[0]
    assert unica["perdida"] == 1


def test_las_perdidas_totales_reales_estan_en_la_tabla(limpio, config, tabla):
    """Hidalgo: 3 municipios sin cosecha de maíz de temporal en 2022 y 11 en 2023."""
    sin_cosecha = limpio[
        (limpio["Nomcultivo"] == "Maíz grano")
        & (limpio["Nommodalidad"] == "Temporal")
        & limpio["Anio"].isin([2022, 2023])
        & ~limpio["con_cosecha"]
    ]
    unidas = sin_cosecha.merge(
        tabla, left_on=["Anio", *COMBINACION], right_on=CLAVE_TABLA, how="inner"
    )
    assert len(sin_cosecha) == len(unidas) == 14
    assert (unidas["perdida"] == 1).all()


def test_sin_superficie_sembrada_no_entra(config):
    filas = [temporal(2021), temporal(2022, Sembrada=0.0, Cosechada=0.0)]
    assert tabla_de(filas, config).empty


def test_sin_registro_el_anio_anterior_queda_fuera_y_se_cuenta(config):
    filas = [temporal(2021), temporal(2023, siniestrada=5.0)]
    assert tabla_de(filas, config).empty
    conteo = contar_perdidas(limpiar(filas, config), config)
    assert conteo.loc[2023, "con pérdida"] == 1
    assert conteo.loc[2023, "sin registro el año anterior"] == 1
    assert conteo.loc[2023, "en la tabla"] == 0


# --- Qué es una pérdida y cómo se calculan las variables ---


@pytest.mark.parametrize(
    ("siniestrada", "perdida"), [(0.0, 0), (1.99, 0), (2.0, 1), (2.01, 1), (10.0, 1)]
)
def test_hay_perdida_desde_el_20_por_ciento_exacto(config, siniestrada, perdida):
    filas = [temporal(2021), temporal(2022, siniestrada=siniestrada)]
    assert tabla_de(filas, config).iloc[0]["perdida"] == perdida


def test_variables_calculadas_a_mano(config):
    # Se pierde 0 %, 30 %, 100 % y 0 % de la superficie.
    perdidas = {2021: 0.0, 2022: 3.0, 2023: 10.0, 2024: 0.0}
    tabla = tabla_de([temporal(a, s) for a, s in perdidas.items()], config)
    por_anio = tabla.set_index("anio_objetivo")
    assert por_anio["perdida"].to_dict() == {2022: 1, 2023: 1, 2024: 0}

    anterior = por_anio["proporcion_siniestrada_anterior"]
    assert anterior.to_dict() == pytest.approx({2022: 0.0, 2023: 0.3, 2024: 1.0})
    frecuencia = por_anio["frecuencia_perdida"]
    assert frecuencia.to_dict() == pytest.approx({2022: 0, 2023: 1 / 2, 2024: 2 / 3})

    # Tras una pérdida total no hay rendimiento anterior, pero la fila se queda.
    assert por_anio["rendimiento_anterior"].isna().to_dict() == {
        2022: False,
        2023: False,
        2024: True,
    }
    assert por_anio.loc[2024, "rendimiento_promedio"] == 2


def test_cada_ciclo_lleva_su_propio_historial(config):
    filas = []
    for anio in [2021, 2022]:
        filas.append(temporal(anio, siniestrada=5.0))
        filas.append(
            temporal(anio, Idciclo=1, Nomcicloproductivo="Otoño-Invierno"),
        )
    por_ciclo = tabla_de(filas, config).set_index("ciclo")["frecuencia_perdida"]
    assert por_ciclo.to_dict() == {"Primavera-Verano": 1, "Otoño-Invierno": 0}


def test_los_conteos_son_los_del_documento_de_verdad(limpio, config):
    """Contradicción 1: 8 de 106, 30 de 105, 37 de 104 y 0 de 105."""
    conteo = contar_perdidas(limpio, config)
    assert conteo["filas"].to_dict() == {2021: 106, 2022: 105, 2023: 104, 2024: 105}
    assert conteo["con pérdida"].to_dict() == {2021: 8, 2022: 30, 2023: 37, 2024: 0}
    assert (conteo["con pérdida"] + conteo["sin pérdida"] == conteo["filas"]).all()


def test_el_conteo_cuadra_con_la_tabla(limpio, config, tabla):
    conteo = contar_perdidas(limpio, config).loc[2022:]
    por_anio = tabla.groupby("anio_objetivo")["perdida"].agg(["size", "sum"])
    assert (conteo["en la tabla"] == por_anio["size"]).all()
    assert (conteo["en la tabla, con pérdida"] == por_anio["sum"]).all()
    assert (
        conteo["filas"] - conteo["sin registro el año anterior"] == por_anio["size"]
    ).all()
