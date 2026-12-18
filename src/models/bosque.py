"""Random Forest al estilo del curso: rendimiento (07a) y pérdida (07b).

Son experimentos explicativos. Los modelos de la fase 2 están en `regresion.py` y no
cambian; de ahí se reutilizan el preprocesador y la partición interna. Las variables del
rendimiento son `VARIABLES`; el 07a, que repite la fase 2, pasa `VARIABLES_FASE_2`.
"""

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.tree import DecisionTreeRegressor

from src.features.tabla_modelado import VARIABLES
from src.features.tabla_perdida import VARIABLES_PERDIDA
from src.models.regresion import CATEGORICAS, crear_preprocesador, particion_interna

OBJETIVO = "objetivo_rendimiento"
COLUMNAS_PERDIDA_X = [*VARIABLES_PERDIDA, "ciclo"]

REJILLA_RENDIMIENTO = {
    "modelo__max_depth": [5, None],
    "modelo__min_samples_leaf": [1, 3, 5, 10],
    "modelo__max_features": [0.33, 1.0],
}
REJILLA_PERDIDA = {
    "modelo__max_depth": [3, None],
    "modelo__min_samples_leaf": [1, 3, 5],
}


def exigir_anios(tabla, permitidos):
    """Se niega a entrenar con años que no son de entrenamiento."""
    ajenos = sorted(set(tabla["anio_objetivo"]) - set(permitidos))
    if ajenos:
        raise ValueError(f"{ajenos} no son años de entrenamiento")


# --- A. Rendimiento: predecir un número ---


def armar_regresor(modelo, config, variables=VARIABLES):
    """El mismo preprocesador que usó Random Forest en la fase 2, con otro modelo."""
    return Pipeline(
        [
            ("preprocesador", crear_preprocesador(config, False, variables)),
            ("modelo", modelo),
        ]
    )


def crear_bosque(config):
    # Sin n_jobs: sumar árboles en paralelo cambia el último decimal.
    return RandomForestRegressor(
        n_estimators=config["experimentos"]["arboles"],
        random_state=config["modelos"]["random_state"],
    )


def comparar_arbol_y_bosque(entrenamiento, config, variables=VARIABLES):
    """Error de un árbol y de un bosque, sin limitar, donde aprenden y donde no.

    Se ajustan con el objetivo 2022 y se miden en 2022 y en 2023. Es una comparación
    didáctica: 2024 no se toca, y el árbol no es candidato.
    """
    exigir_anios(entrenamiento, config["division_temporal"]["entrenamiento"])
    columnas = [*variables, *CATEGORICAS]
    [(antes, despues)] = particion_interna(entrenamiento)
    partes = {
        "al ajustar (2022)": entrenamiento.iloc[antes],
        "al validar (2023)": entrenamiento.iloc[despues],
    }
    modelos = {
        "Árbol": DecisionTreeRegressor(random_state=config["modelos"]["random_state"]),
        "Random Forest": crear_bosque(config),
    }
    filas = {}
    for nombre, modelo in modelos.items():
        de_ajuste = partes["al ajustar (2022)"]
        ajustado = armar_regresor(modelo, config, variables).fit(
            de_ajuste[columnas], de_ajuste[OBJETIVO]
        )
        filas[nombre] = {}
        for metrica, calcular in {
            "MAE": mean_absolute_error,
            "RMSE": root_mean_squared_error,
        }.items():
            for parte, datos in partes.items():
                filas[nombre][f"{metrica} {parte}"] = calcular(
                    datos[OBJETIVO], ajustado.predict(datos[columnas])
                )
    return pd.DataFrame(filas).T


def ajustar_bosque_rendimiento(entrenamiento, config, variables=VARIABLES):
    """Elige hiperparámetros (ajusta con 2022, mide en 2023) y ajusta con los dos años."""
    exigir_anios(entrenamiento, config["division_temporal"]["entrenamiento"])
    busqueda = GridSearchCV(
        armar_regresor(crear_bosque(config), config, variables),
        REJILLA_RENDIMIENTO,
        cv=particion_interna(entrenamiento),
        scoring="neg_mean_absolute_error",  # la métrica principal del proyecto
    )
    columnas = [*variables, *CATEGORICAS]
    return busqueda.fit(entrenamiento[columnas], entrenamiento[OBJETIVO])


# --- B. Pérdida: clasificar ---


def ajustar_bosque_perdida(entrenamiento, config):
    """Elige hiperparámetros con validación cruzada estratificada dentro de 2022.

    La búsqueda usa el F1 de la clase "pérdida": el recall solo premiaría avisar siempre,
    y la accuracy premiaría no avisar nunca.
    """
    exigir_anios(
        entrenamiento, config["experimentos"]["perdida"]["esquema"]["entrenamiento"]
    )
    semilla = config["modelos"]["random_state"]
    preprocesador = ColumnTransformer(
        [
            ("numericas", SimpleImputer(strategy="median"), VARIABLES_PERDIDA),
            (
                "ciclo",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                ["ciclo"],
            ),
        ],
        verbose_feature_names_out=False,
    )
    modelo = RandomForestClassifier(
        n_estimators=config["experimentos"]["arboles"],
        max_features="sqrt",
        class_weight="balanced",  # una pérdida pesa más, porque hay menos
        random_state=semilla,
    )
    busqueda = GridSearchCV(
        Pipeline([("preprocesador", preprocesador), ("modelo", modelo)]),
        REJILLA_PERDIDA,
        cv=StratifiedKFold(n_splits=5, shuffle=True, random_state=semilla),
        scoring="f1",
    )
    return busqueda.fit(entrenamiento[COLUMNAS_PERDIDA_X], entrenamiento["perdida"])


def resumir_importancias_perdida(busqueda):
    """Importancia de cada variable, de mayor a menor. Las columnas de ciclo se suman."""
    elegido = busqueda.best_estimator_
    importancias = pd.Series(
        elegido["modelo"].feature_importances_,
        index=elegido["preprocesador"].get_feature_names_out(),
    )
    return (
        importancias.groupby(lambda c: "ciclo" if c.startswith("ciclo_") else c)
        .sum()
        .sort_values(ascending=False)
    )
