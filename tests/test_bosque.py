"""Pruebas de los experimentos con Random Forest (notebooks 07a y 07b)."""

import numpy as np
import pandas as pd
import pytest
from sklearn.model_selection import StratifiedKFold

from src.evaluation.evaluar_perdida import (
    avisar_lineas_base,
    comparar_recall,
    evaluar_avisos,
    medir_avisos,
)
from src.features.tabla_modelado import (
    VARIABLES,
    VARIABLES_FASE_2,
    construir_tabla,
    dividir_por_anio,
)
from src.features.tabla_perdida import (
    VARIABLES_PERDIDA,
    construir_tabla_perdida,
    dividir_por_esquema,
)
from src.models.bosque import (
    COLUMNAS_PERDIDA_X,
    ajustar_bosque_perdida,
    ajustar_bosque_rendimiento,
    armar_regresor,
    comparar_arbol_y_bosque,
    crear_bosque,
    resumir_importancias_perdida,
)
from src.models.regresion import CATEGORICAS, estimar, resumir_pesos
from tests.ayudas import adulterar


@pytest.fixture(scope="module")
def partes(limpio, config):
    return dividir_por_anio(construir_tabla(limpio, config), config)


@pytest.fixture(scope="module")
def bosque(partes, config):
    """El bosque del 07a, que repite la fase 2 con sus variables congeladas."""
    return ajustar_bosque_rendimiento(
        partes["entrenamiento"], config, variables=VARIABLES_FASE_2
    )


@pytest.fixture(scope="module")
def partes_perdida(limpio, config):
    return dividir_por_esquema(construir_tabla_perdida(limpio, config), config)


@pytest.fixture(scope="module")
def clasificador(partes_perdida, config):
    return ajustar_bosque_perdida(partes_perdida["entrenamiento"], config)


# --- A. Rendimiento ---


def test_la_rejilla_del_rendimiento_es_la_pedida(bosque):
    assert bosque.param_grid == {
        "modelo__max_depth": [5, None],
        "modelo__min_samples_leaf": [1, 3, 5, 10],
        "modelo__max_features": [0.33, 1.0],
    }
    modelo = bosque.best_estimator_["modelo"]
    assert (modelo.n_estimators, modelo.random_state) == (100, 42)
    assert bosque.scoring == "neg_mean_absolute_error"


def test_usa_las_mismas_variables_que_la_fase_2(bosque):
    columnas = [*VARIABLES_FASE_2, *CATEGORICAS]
    assert list(bosque.feature_names_in_) == columnas
    assert set(resumir_pesos(bosque).index) == set(columnas)


def test_sin_indicarlo_el_bosque_no_usa_anios_historial(config):
    preprocesador = armar_regresor(crear_bosque(config), config)["preprocesador"]
    [(_, _, numericas), *_] = preprocesador.transformers
    assert numericas == VARIABLES


def test_los_hiperparametros_se_eligen_con_2022_y_2023(bosque, partes):
    [(antes, despues)] = bosque.cv
    anios = partes["entrenamiento"]["anio_objetivo"].to_numpy()
    assert set(anios[antes]) == {2022}
    assert set(anios[despues]) == {2023}


def test_alterar_2024_y_2025_no_cambia_el_bosque(limpio, config, partes, bosque):
    tabla = construir_tabla(adulterar(limpio, [2024, 2025]), config)
    alteradas = dividir_por_anio(tabla, config)
    otro = ajustar_bosque_rendimiento(
        alteradas["entrenamiento"], config, variables=VARIABLES_FASE_2
    )
    assert otro.best_params_ == bosque.best_params_
    np.testing.assert_array_equal(
        estimar(bosque, partes["validacion"], "rendimiento"),
        estimar(otro, alteradas["validacion"], "rendimiento"),
    )


@pytest.mark.parametrize("parte", ["validacion", "prueba"])
def test_el_rendimiento_solo_se_entrena_con_entrenamiento(partes, config, parte):
    for funcion in [ajustar_bosque_rendimiento, comparar_arbol_y_bosque]:
        with pytest.raises(ValueError, match="entrenamiento"):
            funcion(partes[parte], config)


def test_arbol_y_bosque_se_ajustan_sin_ver_2023(partes, config):
    """Si cambia la respuesta de 2023, cambia el error de 2023, pero no el de 2022."""
    entrenamiento = partes["entrenamiento"]
    alterado = entrenamiento.copy()
    alterado.loc[alterado["anio_objetivo"] == 2023, "objetivo_rendimiento"] += 1
    original = comparar_arbol_y_bosque(entrenamiento, config)
    otra = comparar_arbol_y_bosque(alterado, config)
    assert list(original.index) == ["Árbol", "Random Forest"]
    de_ajuste = ["MAE al ajustar (2022)", "RMSE al ajustar (2022)"]
    pd.testing.assert_frame_equal(original[de_ajuste], otra[de_ajuste])
    al_validar = "MAE al validar (2023)"
    assert (original[al_validar] != otra[al_validar]).all()


# --- B. Pérdida: el modelo ---


def test_el_clasificador_es_el_pedido(clasificador):
    assert clasificador.param_grid == {
        "modelo__max_depth": [3, None],
        "modelo__min_samples_leaf": [1, 3, 5],
    }
    modelo = clasificador.best_estimator_["modelo"]
    assert modelo.class_weight == "balanced"
    assert modelo.max_features == "sqrt"
    assert (modelo.n_estimators, modelo.random_state) == (100, 42)
    assert isinstance(clasificador.cv, StratifiedKFold)
    assert clasificador.scoring == "f1"


def test_el_clasificador_solo_recibe_variables_del_pasado(clasificador):
    assert COLUMNAS_PERDIDA_X == [*VARIABLES_PERDIDA, "ciclo"]
    assert list(clasificador.feature_names_in_) == COLUMNAS_PERDIDA_X


def test_alterar_2023_en_adelante_no_cambia_el_clasificador(
    limpio, config, partes_perdida, clasificador
):
    """Ni el modelo ni sus avisos para 2023 pueden ver lo que pasó en 2023."""
    tabla = construir_tabla_perdida(adulterar(limpio, [2023, 2024, 2025]), config)
    alteradas = dividir_por_esquema(tabla, config)
    otro = ajustar_bosque_perdida(alteradas["entrenamiento"], config)
    assert otro.best_params_ == clasificador.best_params_
    np.testing.assert_array_equal(
        clasificador.predict_proba(partes_perdida["validacion"][COLUMNAS_PERDIDA_X]),
        otro.predict_proba(alteradas["validacion"][COLUMNAS_PERDIDA_X]),
    )


@pytest.mark.parametrize("parte", ["validacion", "falsas_alarmas"])
def test_la_perdida_solo_se_entrena_con_2022(partes_perdida, config, parte):
    with pytest.raises(ValueError, match="entrenamiento"):
        ajustar_bosque_perdida(partes_perdida[parte], config)


def test_un_rendimiento_anterior_vacio_no_rompe_el_clasificador(
    partes_perdida, clasificador
):
    """Tras una pérdida total no hay rendimiento ni precio del año anterior."""
    de_2024 = partes_perdida["falsas_alarmas"]
    vacias = de_2024[de_2024["rendimiento_anterior"].isna()]
    assert len(vacias) > 0
    assert set(clasificador.predict(vacias[COLUMNAS_PERDIDA_X])) <= {0, 1}


def test_las_importancias_se_agrupan_y_suman_uno(clasificador):
    importancias = resumir_importancias_perdida(clasificador)
    assert set(importancias.index) == set(COLUMNAS_PERDIDA_X)
    assert importancias.sum() == pytest.approx(1)


# --- B. Pérdida: líneas base y métricas ---


def test_lineas_base_calculadas_a_mano(config):
    entrenamiento = pd.DataFrame({"perdida": [0, 0, 1]})
    tabla = pd.DataFrame({"frecuencia_perdida": [0, 1 / 3, 1 / 2, 2 / 3, 1]})
    avisos = avisar_lineas_base(tabla, entrenamiento, config)
    # En el empate (la mitad de los años) sí avisa.
    assert avisos["Frecuencia histórica"].tolist() == [0, 0, 1, 1, 1]
    assert avisos["Clase más frecuente"].tolist() == [0, 0, 0, 0, 0]


def test_la_clase_mas_frecuente_sale_del_entrenamiento(config):
    entrenamiento = pd.DataFrame({"perdida": [1, 1, 0]})
    tabla = pd.DataFrame({"frecuencia_perdida": [0.0, 0.0], "perdida": [0, 0]})
    avisos = avisar_lineas_base(tabla, entrenamiento, config)
    assert avisos["Clase más frecuente"].tolist() == [1, 1]


def test_metricas_de_avisos_a_mano():
    real = np.array([1, 1, 1, 1, 0, 0, 0])
    aviso = np.array([1, 1, 1, 0, 1, 1, 0])
    medidas = medir_avisos(real, aviso)
    assert medidas["filas"] == 7
    assert medidas["pérdidas reales"] == 4
    assert medidas["avisos"] == 5
    assert medidas["aciertos"] == 3
    assert medidas["falsas alarmas"] == 2
    assert medidas["recall"] == pytest.approx(3 / 4)
    assert medidas["precision"] == pytest.approx(3 / 5)
    assert medidas["F1"] == pytest.approx(2 / 3)


def test_sin_perdidas_reales_el_recall_queda_vacio():
    """Es el caso de 2024: no hay nada que encontrar, solo falsas alarmas."""
    medidas = medir_avisos(np.zeros(4, dtype=int), np.array([1, 0, 0, 0]))
    assert medidas["falsas alarmas"] == 1
    for nombre in ["recall", "precision", "F1"]:
        assert pd.isna(medidas[nombre]), nombre


def test_evaluar_incluye_al_modelo_y_a_las_dos_lineas_base(
    partes_perdida, clasificador, config
):
    resultado = evaluar_avisos(
        partes_perdida["falsas_alarmas"],
        clasificador,
        partes_perdida["entrenamiento"],
        config,
    )
    assert list(resultado.index) == [
        "Random Forest",
        "Frecuencia histórica",
        "Clase más frecuente",
    ]
    assert (resultado["pérdidas reales"] == 0).all()
    assert resultado["recall"].isna().all()


def test_comparar_recall_coincide_con_la_resta(config):
    real = np.array([1, 1, 1, 1, 0])
    modelo = np.array([1, 1, 1, 0, 1])
    base = np.array([1, 0, 0, 0, 0])
    comparacion = comparar_recall(real, modelo, base, config)
    assert comparacion["diferencia"] == pytest.approx(3 / 4 - 1 / 4)
    assert comparacion["de"] <= comparacion["diferencia"] <= comparacion["a"]
    assert comparacion == comparar_recall(real, modelo, base, config)
