"""Pruebas de la tabla de modelado, la división temporal y las líneas base.

Lo más importante es la fuga de información: ninguna variable puede salir del año
objetivo ni de uno posterior, y las medidas de 2025 (la prueba) no se usan para nada.
"""

import numpy as np
import pandas as pd
import pytest

from src.data.limpieza import limpiar_cierre
from src.evaluation.lineas_base import evaluar_lineas_base
from src.features.historial import COMBINACION
from src.features.tabla_modelado import (
    COLUMNAS,
    VARIABLES,
    VARIABLES_FASE_2,
    construir_tabla,
    contar_filas,
    dividir_por_anio,
    preparar_candidatas,
)
from tests.ayudas import adulterar, fila

CLAVE_TABLA = ["anio_objetivo", *COMBINACION]


@pytest.fixture(scope="module")
def tabla(limpio, config):
    return construir_tabla(limpio, config)


def tabla_de(filas, config):
    """Limpia unas filas de ejemplo y arma su tabla de modelado."""
    return construir_tabla(limpiar_cierre(pd.DataFrame(filas), config), config)


def sin_cosecha(**cambios):
    """Una fila de ejemplo que se perdió por completo."""
    perdida = {
        "Cosechada": 0.0,
        "Siniestrada": 10.0,
        "Volumenproduccion": 0.0,
        "Valorproduccion": 0.0,
    }
    return fila(**{**perdida, **cambios})


# --- Fuga de información ---


@pytest.mark.parametrize("anio", [2022, 2023, 2024, 2025])
def test_ninguna_variable_sale_del_anio_objetivo_ni_de_uno_posterior(
    limpio, config, anio
):
    """Si alteramos el año objetivo y los siguientes, sus variables no cambian."""
    futuro = [a for a in config["anios"] if a >= anio]
    original = preparar_candidatas(limpio, config)
    alterada = preparar_candidatas(adulterar(limpio, futuro), config)

    # Incluye anios_historial: la siguen usando los notebooks 03 y 07a.
    columnas = [*CLAVE_TABLA, *VARIABLES_FASE_2]
    hasta_objetivo = original["anio_objetivo"] <= anio
    pd.testing.assert_frame_equal(
        original.loc[hasta_objetivo, columnas], alterada.loc[hasta_objetivo, columnas]
    )


def test_el_anio_anterior_si_cambia_las_variables(limpio, config):
    """Control: si esta fallara, la prueba anterior no estaría midiendo nada."""
    original = preparar_candidatas(limpio, config)
    alterada = preparar_candidatas(adulterar(limpio, [2023]), config)
    de_2024 = original["anio_objetivo"] == 2024
    for variable in VARIABLES:
        antes, despues = original.loc[de_2024, variable], alterada.loc[de_2024]
        assert not antes.equals(despues[variable]), variable


def test_anios_historial_ya_no_es_variable_de_modelo():
    """El equipo la retiró el 15 de diciembre. Sigue en la tabla, para filtrar filas."""
    assert "anios_historial" not in VARIABLES
    assert "anios_historial" in COLUMNAS


def test_las_variables_de_la_fase_2_quedan_congeladas():
    """Los notebooks 03 y 07a repiten la fase 2 con esta lista, en este orden."""
    assert VARIABLES_FASE_2 == [
        "rendimiento_anterior",
        "precio_anterior",
        "sembrada_anterior",
        "cosechada_anterior",
        "siniestrada_anterior",
        "volumen_anterior",
        "valor_anterior",
        "rendimiento_promedio",
        "precio_mediana",
        "anios_historial",
    ]


def test_la_tabla_no_trae_medidas_del_mismo_anio(tabla):
    """Solo las columnas esperadas; del año objetivo, únicamente lo que se predice."""
    assert list(tabla.columns) == COLUMNAS
    prohibidas = {
        "Sembrada",
        "Cosechada",
        "Siniestrada",
        "Volumenproduccion",
        "Valorproduccion",
        "Rendimiento",
        "Preciomediorural",
        "con_cosecha",
        "precio_invalido",
    }
    assert not prohibidas & set(tabla.columns)
    assert not [v for v in VARIABLES if v.endswith("_real") or v.startswith("objetivo")]


# --- La prueba 2025 sigue cerrada ---


def test_2025_no_influye_en_nada(limpio, config, tabla):
    alterada = construir_tabla(adulterar(limpio, [2025]), config)
    pd.testing.assert_frame_equal(tabla, alterada)


def test_2025_no_muestra_lo_que_hay_que_predecir(tabla, config):
    prueba = dividir_por_anio(tabla, config)["prueba"]
    assert len(prueba) > 0
    cerradas = [
        "rendimiento_real",
        "precio_real",
        "objetivo_rendimiento",
        "objetivo_precio",
    ]
    assert prueba[cerradas].isna().all().all()


def test_las_lineas_base_se_niegan_a_evaluar_2025(tabla, config):
    prueba = dividir_por_anio(tabla, config)["prueba"]
    with pytest.raises(ValueError, match="2025"):
        evaluar_lineas_base(prueba, config)


# --- División temporal ---


def test_division_temporal_segun_el_documento(tabla, config):
    partes = dividir_por_anio(tabla, config)
    anios = {nombre: set(parte["anio_objetivo"]) for nombre, parte in partes.items()}
    assert anios == {
        "entrenamiento": {2022, 2023},
        "validacion": {2024},
        "prueba": {2025},
    }


def test_las_partes_no_se_mezclan(tabla, config):
    partes = dividir_por_anio(tabla, config)
    indices = [set(parte.index) for parte in partes.values()]
    assert sum(len(i) for i in indices) == len(set().union(*indices)) == len(tabla)
    juntas = pd.concat(partes.values())
    assert not juntas.duplicated(CLAVE_TABLA).any()


# --- Reproducibilidad ---


def test_mismos_resultados_con_las_filas_en_otro_orden(limpio, config, tabla):
    """Nada depende del orden de entrada. El orden se altera con random_state=42."""
    revuelta = construir_tabla(limpio.sample(frac=1, random_state=42), config)
    pd.testing.assert_frame_equal(tabla, revuelta)

    abierta = tabla[tabla["anio_objetivo"] <= 2024]
    pd.testing.assert_frame_equal(
        evaluar_lineas_base(abierta, config), evaluar_lineas_base(abierta, config)
    )


# --- Reglas de datos ---


def test_una_fila_por_combinacion_y_anio(tabla):
    assert not tabla.duplicated(CLAVE_TABLA).any()


def test_alcance_ciclo_en_tonelada_mas_alfalfa_verde(config):
    filas = []
    for anio in [2021, 2022]:
        filas += [
            fila(Anio=anio),
            fila(Anio=anio, Idcultivo=2, Nomcultivo="Alfalfa verde", Idciclo=3),
            fila(Anio=anio, Idcultivo=3, Nomcultivo="Nopalitos", Idciclo=3),
            fila(Anio=anio, Idcultivo=4, Idunidadmedida=2, Nomunidad="Manojo"),
        ]
    resultado = tabla_de(filas, config).set_index("Idcultivo")
    assert set(resultado.index) == {1, 2}
    assert resultado.loc[2, "es_perenne"] and not resultado.loc[1, "es_perenne"]


def test_variables_y_objetivos_calculados_a_mano(config):
    # Rendimientos 10, 20 y 40 t/ha; precios 5,000, 1,000 y 2,000 pesos/t.
    volumenes = {2021: 100.0, 2022: 200.0, 2023: 400.0}
    valores = {2021: 500_000.0, 2022: 200_000.0, 2023: 800_000.0}
    filas = [
        fila(Anio=a, Volumenproduccion=volumenes[a], Valorproduccion=valores[a])
        for a in volumenes
    ]
    de_2023 = tabla_de(filas, config).set_index("anio_objetivo").loc[2023]
    assert de_2023["rendimiento_anterior"] == 20
    assert de_2023["rendimiento_promedio"] == 15
    assert de_2023["precio_anterior"] == 1_000
    assert de_2023["precio_mediana"] == 3_000
    assert de_2023["anios_historial"] == 2
    assert de_2023["objetivo_rendimiento"] == pytest.approx(np.log(40 / 20))
    assert de_2023["objetivo_precio"] == pytest.approx(np.log(2_000 / 1_000))


def test_riego_y_temporal_no_comparten_historial(config):
    filas = []
    for anio in [2021, 2022]:
        filas.append(fila(Anio=anio, Volumenproduccion=100.0))
        filas.append(
            fila(
                Anio=anio,
                Idmodalidad=2,
                Nommodalidad="Temporal",
                Volumenproduccion=20.0,
            )
        )
    resultado = tabla_de(filas, config).set_index("modalidad")
    assert resultado["rendimiento_promedio"].to_dict() == {"Riego": 10, "Temporal": 2}


def test_un_hueco_no_se_llena_con_un_anio_mas_viejo(config):
    """El año anterior es A-1. Si falta, la fila queda fuera y se cuenta."""
    filas = [fila(Anio=2021), fila(Anio=2023)]
    assert tabla_de(filas, config).empty
    conteo = contar_filas(limpiar_cierre(pd.DataFrame(filas), config), config)
    assert conteo.loc[2023, "sin registro el año anterior"] == 1
    assert conteo.loc[2023, "quedan para rendimiento"] == 0


def test_sin_cosecha_queda_fuera_y_se_cuenta(config):
    # 2022 se perdió: no es objetivo de 2022 ni sirve como año anterior de 2023.
    filas = [fila(Anio=2021), sin_cosecha(Anio=2022), fila(Anio=2023)]
    assert tabla_de(filas, config).empty
    conteo = contar_filas(limpiar_cierre(pd.DataFrame(filas), config), config)
    assert conteo.loc[2022, "sin cosecha ese año"] == 1
    assert conteo.loc[2023, "sin cosecha el año anterior"] == 1


def test_precio_invalido_sale_del_precio_pero_no_del_rendimiento(config):
    filas = [fila(Anio=2021), fila(Anio=2022, Valorproduccion=100.0)]
    unica = tabla_de(filas, config).iloc[0]
    assert pd.isna(unica["precio_real"]) and pd.isna(unica["objetivo_precio"])
    assert unica["objetivo_rendimiento"] == 0


def test_el_conteo_cuadra_con_la_tabla(limpio, config, tabla):
    conteo = contar_filas(limpio, config)
    por_anio = tabla.groupby("anio_objetivo").size()
    assert (conteo["quedan para rendimiento"] == por_anio).all()
    fuera = conteo[
        [
            "sin cosecha ese año",
            "sin registro el año anterior",
            "sin cosecha el año anterior",
        ]
    ].sum(axis=1)
    assert (conteo["en el alcance"] - fuera == por_anio).all()


def test_el_conteo_no_inventa_ceros_para_2025(limpio, config):
    de_prueba = contar_filas(limpio, config).loc[2025]
    assert pd.isna(de_prueba["sin cosecha ese año"])
    assert pd.isna(de_prueba["quedan para precio"])


# --- Líneas base ---


def test_metricas_calculadas_a_mano(config):
    # Maíz de riego: 10 -> 20 -> 10 t/ha, con el mismo precio por tonelada.
    filas = [
        fila(Anio=a, Volumenproduccion=v, Valorproduccion=v * 1_000)
        for a, v in {2021: 100.0, 2022: 200.0, 2023: 100.0}.items()
    ]
    metricas = evaluar_lineas_base(tabla_de(filas, config), config)
    total = metricas[
        (metricas["medida"] == "rendimiento") & (metricas["grupo"] == "Total")
    ].set_index("linea_base")

    # Repetir: estima 10 y 20 cuando fueron 20 y 10. Falla 10 t/ha y log(2).
    repetir = total.loc["Repetir el último año"]
    assert repetir["filas"] == 2
    assert repetir["MAE (unidades)"] == pytest.approx(10)
    assert repetir["RMSE (unidades)"] == pytest.approx(10)
    assert repetir["MAE (log)"] == pytest.approx(np.log(2))

    # Promedio: estima 10 y 15. Falla 10 y 5 t/ha, y log(2) y log(1.5).
    promedio = total.loc["Promedio histórico"]
    assert promedio["MAE (unidades)"] == pytest.approx(7.5)
    assert promedio["RMSE (unidades)"] == pytest.approx(np.sqrt((100 + 25) / 2))
    assert promedio["MAE (log)"] == pytest.approx((np.log(2) + np.log(1.5)) / 2)


def test_se_reporta_por_modalidad_y_por_cultivo_del_equipo(tabla, config):
    metricas = evaluar_lineas_base(tabla[tabla["anio_objetivo"] <= 2024], config)
    grupos = {
        "Total",
        "Cultivos de ciclo, riego",
        "Cultivos de ciclo, temporal",
        "Maíz grano",
        "Maíz grano, riego",
        "Maíz grano, temporal",
        "Alfalfa verde (perenne, riego)",
    }
    for _, parte in metricas.groupby(["medida", "parte", "linea_base"]):
        assert set(parte["grupo"]) == grupos
        filas = parte.set_index("grupo")["filas"]
        assert filas["Total"] == (
            filas["Cultivos de ciclo, riego"]
            + filas["Cultivos de ciclo, temporal"]
            + filas["Alfalfa verde (perenne, riego)"]
        )
    assert metricas.notna().all().all()
