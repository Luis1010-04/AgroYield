"""Pruebas de los modelos de rendimiento y precio, y del criterio de aceptación.

Repiten las pruebas contra fuga de información, ahora con el modelo completo: si se
altera 2024 o 2025, ni los hiperparámetros ni las estimaciones de 2024 deben cambiar.
"""

import numpy as np
import pandas as pd
import pytest

from src.evaluation.evaluar_modelos import (
    agregar_intervalos,
    elegir_candidato,
    evaluar_modelos,
    juzgar,
)
from src.features.tabla_modelado import (
    VARIABLES,
    VARIABLES_FASE_2,
    construir_tabla,
    dividir_por_anio,
)
from src.models.regresion import (
    CATEGORICAS,
    COLUMNAS_X,
    ajustar,
    crear_candidatos,
    estimar,
    particion_interna,
    resumir_pesos,
)
from tests.ayudas import adulterar

MODELOS = ["Ridge", "Lasso", "Random Forest"]
MEDIDAS_OBJETIVO = ["rendimiento", "precio"]


@pytest.fixture(scope="module")
def partes(limpio, config):
    return dividir_por_anio(construir_tabla(limpio, config), config)


@pytest.fixture(scope="module")
def busquedas(partes, config):
    """Los seis modelos ajustados con el entrenamiento real."""
    return {
        (medida, nombre): ajustar(nombre, partes["entrenamiento"], medida, config)
        for medida in MEDIDAS_OBJETIVO
        for nombre in MODELOS
    }


def hiperparametros(busqueda):
    return {clave: str(valor) for clave, valor in busqueda.best_params_.items()}


# --- Fuga de información ---


def test_el_modelo_solo_recibe_las_variables_aprobadas(busquedas):
    assert COLUMNAS_X == [*VARIABLES, *CATEGORICAS]
    assert CATEGORICAS == ["cultivo", "modalidad", "ciclo"]
    assert "anios_historial" not in COLUMNAS_X
    for busqueda in busquedas.values():
        usadas = busqueda.best_estimator_["preprocesador"].get_feature_names_out()
        for nombre in usadas:
            assert nombre in VARIABLES or nombre.startswith(
                ("cultivo_", "modalidad_", "ciclo_")
            ), nombre


@pytest.mark.parametrize("medida", MEDIDAS_OBJETIVO)
@pytest.mark.parametrize("nombre", MODELOS)
def test_alterar_2024_y_2025_no_cambia_nada(
    limpio, config, partes, busquedas, medida, nombre
):
    """De los datos al modelo: ni hiperparámetros ni estimaciones ven el futuro."""
    original = busquedas[medida, nombre]
    tabla_alterada = construir_tabla(adulterar(limpio, [2024, 2025]), config)
    alteradas = dividir_por_anio(tabla_alterada, config)
    alterada = ajustar(nombre, alteradas["entrenamiento"], medida, config)

    assert hiperparametros(original) == hiperparametros(alterada)
    antes = estimar(original, partes["validacion"], medida)
    despues = estimar(alterada, alteradas["validacion"], medida)
    np.testing.assert_allclose(antes, despues)


def test_alterar_2023_si_cambia_las_estimaciones(limpio, config, partes, busquedas):
    """Control: si esta fallara, la prueba anterior no estaría midiendo nada."""
    alterado = limpio.copy()
    en_2023 = alterado["Anio"] == 2023
    alterado.loc[en_2023, "Rendimiento"] *= 2
    alteradas = dividir_por_anio(construir_tabla(alterado, config), config)
    alterada = ajustar("Ridge", alteradas["entrenamiento"], "rendimiento", config)
    antes = estimar(
        busquedas["rendimiento", "Ridge"], partes["validacion"], "rendimiento"
    )
    despues = estimar(alterada, alteradas["validacion"], "rendimiento")
    assert not np.allclose(antes, despues)


@pytest.mark.parametrize("parte", ["validacion", "prueba"])
def test_no_se_puede_entrenar_con_validacion_ni_prueba(partes, config, parte):
    with pytest.raises(ValueError, match="entrenamiento"):
        ajustar("Ridge", partes[parte], "rendimiento", config)


def test_la_particion_interna_respeta_el_tiempo(partes):
    entrenamiento = partes["entrenamiento"]
    [(antes, despues)] = particion_interna(entrenamiento)
    anios = entrenamiento["anio_objetivo"].to_numpy()
    assert set(anios[antes]) == {2022}
    assert set(anios[despues]) == {2023}
    assert len(antes) + len(despues) == len(entrenamiento)


def test_el_escalador_y_el_codificador_salen_solo_del_entrenamiento(
    partes, busquedas, config
):
    entrenamiento = partes["entrenamiento"]
    preprocesador = busquedas["rendimiento", "Ridge"].best_estimator_["preprocesador"]
    numericas = preprocesador.named_transformers_["numericas"]
    escalador = numericas["escalador"]
    assert escalador.n_samples_seen_ == len(entrenamiento)
    assert set(preprocesador.named_transformers_["cultivo"].categories_[0]) == set(
        entrenamiento["cultivo"]
    )


def test_la_prueba_2025_no_se_evalua(partes, config, busquedas):
    modelos = {
        medida: {"Ridge": busquedas[medida, "Ridge"]} for medida in MEDIDAS_OBJETIVO
    }
    with pytest.raises(ValueError, match="2025"):
        evaluar_modelos(partes["prueba"], modelos, config)


# --- Pipeline ---


def test_mismos_resultados_con_la_misma_semilla(partes, busquedas, config):
    otra = ajustar("Random Forest", partes["entrenamiento"], "precio", config)
    original = busquedas["precio", "Random Forest"]
    np.testing.assert_array_equal(
        estimar(original, partes["validacion"], "precio"),
        estimar(otra, partes["validacion"], "precio"),
    )
    assert original.best_estimator_["modelo"].random_state == 42


def test_cultivos_con_pocas_filas_van_a_otros(partes, busquedas, config):
    entrenamiento = partes["entrenamiento"]
    codificador = (
        busquedas["rendimiento", "Ridge"]
        .best_estimator_["preprocesador"]
        .named_transformers_["cultivo"]
    )
    filas = entrenamiento["cultivo"].value_counts()
    pocas = filas[filas < config["modelos"]["minimo_filas_cultivo"]].index
    assert len(pocas) > 0
    assert set(codificador.infrequent_categories_[0]) == set(pocas)


def test_un_cultivo_desconocido_no_rompe_la_estimacion(partes, busquedas):
    nueva = partes["validacion"].head(3).assign(cultivo="Cultivo inventado")
    for (medida, _), busqueda in busquedas.items():
        assert np.isfinite(estimar(busqueda, nueva, medida)).all()


def test_un_precio_anterior_vacio_no_rompe_el_rendimiento(partes, busquedas):
    """En 2024 hay dos precios inválidos: serán vacíos en las variables de 2025."""
    nueva = partes["validacion"].head(3).assign(precio_anterior=np.nan)
    for nombre in MODELOS:
        estimado = estimar(busquedas["rendimiento", nombre], nueva, "rendimiento")
        assert np.isfinite(estimado).all()


def test_estimar_devuelve_la_unidad_original(partes, busquedas):
    """Estimación = valor anterior x exp(cambio estimado)."""
    validacion = partes["validacion"]
    busqueda = busquedas["rendimiento", "Ridge"]
    cambio = busqueda.predict(validacion[COLUMNAS_X])
    estimado = estimar(busqueda, validacion, "rendimiento")
    np.testing.assert_allclose(
        np.log(estimado / validacion["rendimiento_anterior"]), cambio
    )


def test_los_candidatos_son_los_del_documento(config):
    assert list(crear_candidatos(config)) == MODELOS


def test_sin_indicarlo_los_candidatos_no_usan_anios_historial(config):
    for modelo, _ in crear_candidatos(config).values():
        [(_, _, numericas), *_] = modelo["preprocesador"].transformers
        assert numericas == VARIABLES


def test_la_fase_2_se_repite_con_sus_variables(partes, config):
    """Los notebooks 03 y 07a entrenan con la lista congelada, con anios_historial."""
    entrenamiento, validacion = partes["entrenamiento"], partes["validacion"]
    busqueda = ajustar(
        "Ridge", entrenamiento, "rendimiento", config, variables=VARIABLES_FASE_2
    )
    assert list(busqueda.feature_names_in_) == [*VARIABLES_FASE_2, *CATEGORICAS]
    assert set(resumir_pesos(busqueda).index) == {*VARIABLES_FASE_2, *CATEGORICAS}
    assert np.isfinite(estimar(busqueda, validacion, "rendimiento")).all()


def test_los_pesos_se_agrupan_por_variable_original(busquedas):
    for (_, nombre), busqueda in busquedas.items():
        pesos = resumir_pesos(busqueda)
        assert set(pesos.index) == set(COLUMNAS_X)
        assert (pesos >= 0).all()
        if nombre == "Random Forest":
            assert pesos.sum() == pytest.approx(1)


# --- Evaluación y criterio de aceptación ---

GRUPO_EQUIPO = "Maíz grano, riego"
GRUPO_MODALIDAD = "Cultivos de ciclo, riego"


def metricas_de(grupo, modelo, bases, filas=200):
    """Métricas de ejemplo. Cada estimación es (MAE en log, MAE en unidades)."""
    estimaciones = {"Ridge": modelo, **{f"Base {i}": b for i, b in enumerate(bases)}}
    return pd.DataFrame(
        [
            {
                "medida": "rendimiento",
                "grupo": grupo,
                "estimacion": nombre,
                "tipo": "modelo" if nombre == "Ridge" else "línea base",
                "filas": filas,
                "MAE (log)": en_log,
                "MAE (unidades)": en_unidades,
            }
            for nombre, (en_log, en_unidades) in estimaciones.items()
        ]
    )


@pytest.mark.parametrize(
    ("modelo", "grupo", "acepta"),
    [
        ((0.08, 0.9), GRUPO_EQUIPO, True),  # gana en las dos escalas
        ((0.08, 1.05), GRUPO_EQUIPO, True),  # justo 5 % peor en t/ha: tolerado
        ((0.08, 1.06), GRUPO_EQUIPO, False),  # más de 5 % peor en t/ha
        ((0.10, 0.5), GRUPO_EQUIPO, False),  # empata en log: no gana
        ((0.11, 0.5), GRUPO_EQUIPO, False),  # gana a una sola línea base en log
        ((0.08, 9.9), GRUPO_MODALIDAD, True),  # fuera del equipo solo cuenta log
    ],
)
def test_criterio_de_aceptacion(config, modelo, grupo, acepta):
    metricas = metricas_de(grupo, modelo, bases=[(0.10, 1.2), (0.12, 1.0)])
    [veredicto] = juzgar(metricas, {"rendimiento": "Ridge"}, config).to_dict("records")
    assert veredicto["se acepta"] == acepta


def test_se_marcan_los_grupos_con_pocas_filas(config):
    for filas, pocas in [(99, True), (100, False)]:
        metricas = metricas_de(GRUPO_EQUIPO, (0.1, 1), [(0.2, 1), (0.2, 1)], filas)
        veredicto = juzgar(metricas, {"rendimiento": "Ridge"}, config).iloc[0]
        assert veredicto["pocas filas"] == pocas


def test_se_elige_el_candidato_con_menor_mae_en_log_del_total():
    metricas = pd.DataFrame(
        [
            ("rendimiento", "Total", "Ridge", "modelo", 0.3),
            ("rendimiento", "Total", "Lasso", "modelo", 0.2),
            ("rendimiento", "Total", "Repetir", "línea base", 0.1),
            ("rendimiento", GRUPO_EQUIPO, "Ridge", "modelo", 0.01),
        ],
        columns=["medida", "grupo", "estimacion", "tipo", "MAE (log)"],
    )
    assert elegir_candidato(metricas) == {"rendimiento": "Lasso"}


def test_las_lineas_base_no_cambiaron(partes, busquedas, config):
    """Las mismas cifras aprobadas al cerrar la fase 1 (validación 2024, total)."""
    modelos = {
        medida: {"Ridge": busquedas[medida, "Ridge"]} for medida in MEDIDAS_OBJETIVO
    }
    metricas = evaluar_modelos(partes["validacion"], modelos, config)
    total = metricas[metricas["grupo"] == "Total"].set_index(["medida", "estimacion"])
    mae = total["MAE (log)"].round(3)
    assert mae["rendimiento", "Repetir el último año"] == 0.098
    assert mae["rendimiento", "Promedio histórico"] == 0.094
    assert mae["precio", "Repetir el último año"] == 0.154
    assert mae["precio", "Mediana de los últimos 3 años"] == 0.175


def test_las_unidades_solo_se_reportan_en_maiz_y_alfalfa(partes, busquedas, config):
    modelos = {
        medida: {"Ridge": busquedas[medida, "Ridge"]} for medida in MEDIDAS_OBJETIVO
    }
    metricas = evaluar_modelos(partes["validacion"], modelos, config)
    con_unidades = metricas.dropna(subset=["MAE (unidades)", "RMSE (unidades)"])
    assert set(con_unidades["grupo"]) == {
        "Maíz grano, riego",
        "Maíz grano, temporal",
        "Alfalfa verde (perenne, riego)",
    }
    assert metricas[["MAE (log)", "RMSE (log)"]].notna().all().all()


def test_los_intervalos_coinciden_con_las_metricas(partes, busquedas, config):
    """La diferencia reportada es la misma que sale de restar los MAE."""
    validacion = partes["validacion"]
    modelos = {
        medida: {"Ridge": busquedas[medida, "Ridge"]} for medida in MEDIDAS_OBJETIVO
    }
    metricas = evaluar_modelos(validacion, modelos, config)
    veredictos = juzgar(metricas, dict.fromkeys(MEDIDAS_OBJETIVO, "Ridge"), config)
    resultado = agregar_intervalos(veredictos, validacion, modelos, config)
    resta = resultado["MAE log, modelo"] - resultado["MAE log, mejor base"]
    np.testing.assert_allclose(resultado["diferencia log"], resta, atol=1e-12)
    assert (resultado["de"] <= resultado["a"]).all()
    pd.testing.assert_frame_equal(
        resultado, agregar_intervalos(veredictos, validacion, modelos, config)
    )


def test_el_maiz_se_juzga_por_modalidad(partes, busquedas, config):
    modelos = {
        medida: {"Ridge": busquedas[medida, "Ridge"]} for medida in MEDIDAS_OBJETIVO
    }
    metricas = evaluar_modelos(partes["validacion"], modelos, config)
    veredictos = juzgar(metricas, dict.fromkeys(MEDIDAS_OBJETIVO, "Ridge"), config)
    for _, por_medida in veredictos.groupby("medida"):
        assert list(por_medida["grupo"]) == [
            "Total",
            "Cultivos de ciclo, riego",
            "Cultivos de ciclo, temporal",
            "Maíz grano, riego",
            "Maíz grano, temporal",
            "Alfalfa verde (perenne, riego)",
        ]
