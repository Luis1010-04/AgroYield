"""Evalúa el comparador: lo arma con datos hasta t-1 y lo contrasta con el año t."""

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error

from src.features.historial import COMBINACION, datos_anteriores, resumir_historial

# Un grupo = los cultivos que compiten entre sí en un mismo ranking.
GRUPO = ["Idmunicipio", "Idciclo", "Idmodalidad"]

# Con menos cultivos, acertar los 3 primeros es casi automático.
MINIMO_CULTIVOS = 5

# Columna que ordena cada ranking que se compara.
RANKINGS = {
    "Comparador (promedio histórico)": "valor_por_ha",
    "Repetir el último año": "valor_ultimo_anio",
    "Mismo orden en todo el estado": "valor_estatal",
}


def estimar_y_unir(limpio, anio, config):
    """Une las estimaciones para `anio` con lo que se registró ese año.

    La columna `registrado` indica si el cultivo apareció en los datos de ese año.
    """
    estimado = resumir_historial(limpio, anio, config)

    # Referencia 1: el último rendimiento y precio disponibles antes del año.
    previo = datos_anteriores(limpio, anio, config)
    # .last() toma el último valor no vacío de cada columna.
    ultimo = previo.groupby(COMBINACION)[["Rendimiento", "Preciomediorural"]].last()
    ultimo.columns = ["rendimiento_ultimo_anio", "precio_ultimo_anio"]
    estimado = estimado.merge(ultimo.reset_index(), on=COMBINACION, how="left")
    estimado["valor_ultimo_anio"] = (
        estimado["rendimiento_ultimo_anio"] * estimado["precio_ultimo_anio"]
    )

    # Referencia 2: un valor por cultivo, igual para todos los municipios.
    estimado["valor_estatal"] = estimado.groupby(
        ["Idciclo", "Idmodalidad", "Idcultivo"]
    )["valor_por_ha"].transform("median")

    del_anio = (limpio["Anio"] == anio) & (
        limpio["Nomunidad"] == config["unidad_ranking"]
    )
    real = limpio.loc[
        del_anio,
        [*COMBINACION, "Rendimiento", "Preciomediorural", "Sembrada", "Siniestrada"],
    ].rename(
        columns={
            "Rendimiento": "rendimiento_real",
            "Preciomediorural": "precio_real",
            "Sembrada": "sembrada_real",
            "Siniestrada": "siniestrada_real",
        }
    )
    real["valor_real"] = real["rendimiento_real"] * real["precio_real"]

    unido = estimado.merge(real, on=COMBINACION, how="left")
    unido["registrado"] = unido["sembrada_real"].notna()
    return unido


def solo_ranking(unido, config):
    """Cultivos de ciclo con historial suficiente: los del ranking principal."""
    suficiente = unido["anios_historial"] >= config["minimo_anios_historial"]
    return unido[suficiente & ~unido["es_perenne"]]


def errores(real, estimado):
    """Métricas de una estimación. El error mediano en % no depende de la escala."""
    validos = real.notna() & estimado.notna()
    real, estimado = real[validos], estimado[validos]
    return {
        "registros": len(real),
        "MAE": mean_absolute_error(real, estimado),
        "RMSE": root_mean_squared_error(real, estimado),
        "R²": r2_score(real, estimado),
        "error mediano %": 100 * ((estimado - real).abs() / real).median(),
    }


def evaluar_grupo(grupo, columna):
    """Compara el orden estimado de un grupo con el orden real por valor."""
    estimado = grupo.sort_values(columna, ascending=False)
    real = grupo.sort_values("valor_real", ascending=False)
    primeros_reales = set(real["Idcultivo"].head(3))
    return {
        "correlación de orden": grupo[columna].corr(
            grupo["valor_real"], method="spearman"
        ),
        "acierta el 1.º": estimado["Idcultivo"].iloc[0] == real["Idcultivo"].iloc[0],
        "aciertos en los 3 primeros": len(
            primeros_reales & set(estimado["Idcultivo"].head(3))
        )
        / 3,
    }


def evaluar_rankings(ranking):
    """Promedia las métricas de orden sobre todos los grupos comparables."""
    comparables = ranking.dropna(subset=["valor_real", *RANKINGS.values()])
    tamanio = comparables.groupby(GRUPO)["Idcultivo"].transform("size")
    comparables = comparables[tamanio >= MINIMO_CULTIVOS]
    grupos = [grupo for _, grupo in comparables.groupby(GRUPO)]

    filas = {
        nombre: pd.DataFrame([evaluar_grupo(g, columna) for g in grupos]).mean()
        for nombre, columna in RANKINGS.items()
    }
    # Lo que se espera si se ordenan al azar n cultivos: 1/n y 3/n.
    tamanios = np.array([len(g) for g in grupos])
    filas["Al azar (valor esperado)"] = {
        "correlación de orden": 0.0,
        "acierta el 1.º": (1 / tamanios).mean(),
        "aciertos en los 3 primeros": (3 / tamanios).mean(),
    }
    return pd.DataFrame(filas).T.astype(float), tamanios
