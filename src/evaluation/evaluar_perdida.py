"""Mide los avisos de pérdida del experimento 07b y los compara con las líneas base.

Un "aviso" es predecir que se perderá 20 % o más de la superficie. Es exploratorio: no
aplica el criterio de aceptación ni decide qué usa el sistema.
"""

import numpy as np
import pandas as pd
from sklearn.metrics import f1_score, precision_score, recall_score

from src.models.bosque import COLUMNAS_PERDIDA_X


def avisar_lineas_base(tabla, entrenamiento, config):
    """Avisos de las dos líneas base, una columna para cada una.

    - Frecuencia histórica: avisa si ese municipio y ciclo tuvo pérdida en al menos la
      mitad de los años anteriores. En el empate avisa, que es lo más difícil de superar
      en recall.
    - Clase más frecuente: repite siempre la respuesta más común del entrenamiento.
    """
    minimo = config["experimentos"]["perdida"]["frecuencia_para_avisar"]
    return pd.DataFrame(
        {
            "Frecuencia histórica": (tabla["frecuencia_perdida"] >= minimo).astype(int),
            "Clase más frecuente": int(entrenamiento["perdida"].mode()[0]),
        },
        index=tabla.index,
    )


def medir_avisos(real, aviso):
    """Aciertos, falsas alarmas, recall, precision y F1 de la clase "pérdida".

    Sin pérdidas reales (como en 2024) no hay nada que encontrar: las tres métricas
    quedan vacías, no en 0.
    """
    real, aviso = np.asarray(real), np.asarray(aviso)
    hay_perdidas = real.sum() > 0
    metricas = {
        "recall": recall_score,
        "precision": precision_score,
        "F1": f1_score,
    }
    return {
        "filas": len(real),
        "pérdidas reales": int(real.sum()),
        "avisos": int(aviso.sum()),
        "aciertos": int((real * aviso).sum()),
        "falsas alarmas": int(((1 - real) * aviso).sum()),
        **{
            nombre: calcular(real, aviso, zero_division=0) if hay_perdidas else np.nan
            for nombre, calcular in metricas.items()
        },
    }


def evaluar_avisos(tabla, modelo, entrenamiento, config):
    """Una fila por estimación: el bosque y las dos líneas base, en las mismas filas."""
    avisos = avisar_lineas_base(tabla, entrenamiento, config)
    avisos.insert(0, "Random Forest", modelo.predict(tabla[COLUMNAS_PERDIDA_X]))
    return pd.DataFrame(
        {nombre: medir_avisos(tabla["perdida"], avisos[nombre]) for nombre in avisos}
    ).T.astype(
        {
            "filas": int,
            "pérdidas reales": int,
            "avisos": int,
            "aciertos": int,
            "falsas alarmas": int,
        }
    )


def comparar_recall(real, modelo, base, config, repeticiones=2000):
    """Diferencia de recall (modelo - base), con un intervalo de 95 %.

    Se repite el cálculo con las pérdidas reales elegidas al azar, con reemplazo. Si el
    intervalo incluye el 0, la diferencia podría ser casualidad. Es informativo.
    """
    hubo_perdida = np.asarray(real) == 1
    diferencia = (np.asarray(modelo) - np.asarray(base))[hubo_perdida]
    azar = np.random.default_rng(config["modelos"]["random_state"])
    sorteos = azar.choice(diferencia, size=(repeticiones, len(diferencia)))
    bajo, alto = np.quantile(sorteos.mean(axis=1), [0.025, 0.975])
    return {"diferencia": diferencia.mean(), "de": bajo, "a": alto}
