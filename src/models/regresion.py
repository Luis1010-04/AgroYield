"""Modelos de rendimiento y precio: Ridge, Lasso y Random Forest.

Estiman el cambio respecto al año anterior, log(valor / valor del año anterior), con un
solo modelo por medida y la modalidad como variable.

Los hiperparámetros se eligen solo con datos de entrenamiento: se ajusta con el objetivo
2022 y se mide en 2023. Es la única partición que no entrena con el futuro. Después se
vuelve a ajustar con los dos años.
"""

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Lasso, Ridge
from sklearn.model_selection import GridSearchCV
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

from src.features.tabla_modelado import VARIABLES

# El municipio no es variable: lo representa su historial.
CATEGORICAS = ["cultivo", "modalidad", "ciclo"]
COLUMNAS_X = [*VARIABLES, *CATEGORICAS]

LOGARITMO = FunctionTransformer(np.log1p, feature_names_out="one-to-one")


def crear_preprocesador(config, lineal):
    """Prepara cada tipo de columna. Las que no se nombran aquí no llegan al modelo."""
    pasos = [("imputador", SimpleImputer(strategy="median"))]
    if lineal:
        # Random Forest no necesita ni logaritmo ni escalado: solo mira el orden.
        pasos += [("escala", LOGARITMO), ("escalador", StandardScaler())]

    cultivo = OneHotEncoder(
        min_frequency=config["modelos"]["minimo_filas_cultivo"],  # los demás: "otros"
        handle_unknown="ignore",
        sparse_output=False,
    )
    otras = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
    return ColumnTransformer(
        [
            ("numericas", Pipeline(pasos), VARIABLES),
            ("cultivo", cultivo, ["cultivo"]),
            ("otras", otras, ["modalidad", "ciclo"]),
        ],
        verbose_feature_names_out=False,
    )


def crear_candidatos(config):
    """Cada candidato: su Pipeline y los hiperparámetros que se prueban."""
    semilla = config["modelos"]["random_state"]

    def armar(modelo, lineal):
        return Pipeline(
            [
                ("preprocesador", crear_preprocesador(config, lineal)),
                ("modelo", modelo),
            ]
        )

    # En los lineales también se prueba si conviene pasar las variables a logaritmo, y
    # si conviene el intercepto: con él, el modelo repite el cambio promedio de los años
    # de entrenamiento; sin él, parte de "igual que el año pasado".
    opciones_lineales = {
        "preprocesador__numericas__escala": ["passthrough", LOGARITMO],
        "modelo__fit_intercept": [True, False],
    }
    return {
        "Ridge": (
            armar(Ridge(), lineal=True),
            {**opciones_lineales, "modelo__alpha": np.logspace(-2, 5, 15)},
        ),
        "Lasso": (
            armar(Lasso(max_iter=100_000), lineal=True),
            {**opciones_lineales, "modelo__alpha": np.logspace(-4, 0, 17)},
        ),
        "Random Forest": (
            armar(
                # Sin n_jobs: sumar árboles en paralelo cambia el último decimal.
                RandomForestRegressor(n_estimators=300, random_state=semilla),
                lineal=False,
            ),
            {
                "modelo__min_samples_leaf": [2, 5, 10, 20, 40, 80],
                "modelo__max_features": [0.33, 1.0],
            },
        ),
    }


def particion_interna(entrenamiento):
    """Posiciones para ajustar (años anteriores) y para medir (el último año)."""
    anios = entrenamiento["anio_objetivo"].to_numpy()
    ultimo = anios.max()
    return [(np.flatnonzero(anios < ultimo), np.flatnonzero(anios == ultimo))]


def ajustar(nombre, entrenamiento, medida, config):
    """Elige hiperparámetros con la partición interna y ajusta con todo el entrenamiento."""
    ajenos = set(entrenamiento["anio_objetivo"]) - set(
        config["division_temporal"]["entrenamiento"]
    )
    if ajenos:
        raise ValueError(f"{sorted(ajenos)} no son años de entrenamiento")

    datos = entrenamiento.dropna(subset=[f"objetivo_{medida}"])
    modelo, opciones = crear_candidatos(config)[nombre]
    busqueda = GridSearchCV(
        modelo,
        opciones,
        cv=particion_interna(datos),
        scoring="neg_mean_absolute_error",
    )
    return busqueda.fit(datos[COLUMNAS_X], datos[f"objetivo_{medida}"])


def estimar(busqueda, tabla, medida):
    """Estimación en t/ha o pesos: valor del año anterior x exp(cambio estimado)."""
    return tabla[f"{medida}_anterior"] * np.exp(busqueda.predict(tabla[COLUMNAS_X]))


def resumir_pesos(busqueda):
    """Cuánto pesa cada variable original, de mayor a menor.

    En los lineales se suman los valores absolutos de los coeficientes; en Random
    Forest, las importancias (que suman 1). Las columnas one-hot se juntan en la suya.
    """
    preprocesador = busqueda.best_estimator_["preprocesador"]
    modelo = busqueda.best_estimator_["modelo"]
    if hasattr(modelo, "coef_"):
        valores = np.abs(modelo.coef_)
    else:
        valores = modelo.feature_importances_

    def variable_original(columna):
        if columna in VARIABLES:
            return columna
        return next(c for c in CATEGORICAS if columna.startswith(f"{c}_"))

    pesos = pd.Series(valores, index=preprocesador.get_feature_names_out())
    return pesos.groupby(variable_original).sum().sort_values(ascending=False)
