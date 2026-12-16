"""Líneas base de rendimiento y precio: lo mínimo que un modelo tiene que superar.

No entrenan nada: cada una es una columna de la tabla de modelado que ya se conocía
antes del año objetivo. El error se mide en dos escalas:

- log: sobre log(valor / valor del año anterior), el objetivo de los modelos. Es un
  error relativo: 0.10 equivale a fallar alrededor de 10 %.
- unidades: en t/ha para rendimiento y pesos por tonelada para precio.

Uso, desde la raíz del proyecto:  python -m src.evaluation.lineas_base
"""

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, root_mean_squared_error

from src.data.carga import CARPETA_INTERMEDIOS, RAIZ, leer_config
from src.features.tabla_modelado import construir_tabla

# Para cada medida, la columna que contiene la estimación de cada línea base.
LINEAS_BASE = {
    "rendimiento": {
        "Repetir el último año": "rendimiento_anterior",
        "Promedio histórico": "rendimiento_promedio",
    },
    "precio": {
        "Repetir el último año": "precio_anterior",
        "Mediana de los últimos 3 años": "precio_mediana",
    },
}


def elegir_grupos(tabla):
    """Los grupos que se reportan. La alfalfa va aparte por ser perenne."""
    de_ciclo = ~tabla["es_perenne"]
    riego = tabla["modalidad"] == "Riego"
    maiz = tabla["cultivo"] == "Maíz grano"
    return {
        "Total": pd.Series(True, index=tabla.index),
        "Cultivos de ciclo, riego": de_ciclo & riego,
        "Cultivos de ciclo, temporal": de_ciclo & ~riego,
        "Maíz grano": maiz,
        "Maíz grano, riego": maiz & riego,
        "Maíz grano, temporal": maiz & ~riego,
        "Alfalfa verde (perenne, riego)": tabla["cultivo"] == "Alfalfa verde",
    }


def medir(tabla, medida, columna):
    """MAE y RMSE de una estimación, en las dos escalas."""
    real, estimado = tabla[f"{medida}_real"], tabla[columna]
    objetivo = tabla[f"objetivo_{medida}"]
    objetivo_estimado = np.log(estimado / tabla[f"{medida}_anterior"])
    return {
        "filas": len(tabla),
        "MAE (log)": mean_absolute_error(objetivo, objetivo_estimado),
        "RMSE (log)": root_mean_squared_error(objetivo, objetivo_estimado),
        "MAE (unidades)": mean_absolute_error(real, estimado),
        "RMSE (unidades)": root_mean_squared_error(real, estimado),
    }


def evaluar_lineas_base(tabla, config, estimaciones=LINEAS_BASE):
    """Una fila por medida, parte, grupo y línea base. No acepta el año de prueba.

    Con `estimaciones` se miden otras columnas, como las de los modelos, con el mismo
    cálculo y sobre las mismas filas.
    """
    cerrados = set(tabla["anio_objetivo"]) & set(config["division_temporal"]["prueba"])
    if cerrados:
        raise ValueError(f"La prueba sigue cerrada: {sorted(cerrados)} no se evalúa")

    filas = []
    for medida, lineas in estimaciones.items():
        validas = tabla.dropna(subset=[f"objetivo_{medida}"])
        for parte, de_la_parte in validas.groupby("parte", sort=True):
            for grupo, pertenece in elegir_grupos(de_la_parte).items():
                for linea, columna in lineas.items():
                    if pertenece.any():
                        encabezado = {
                            "medida": medida,
                            "parte": parte,
                            "grupo": grupo,
                            "linea_base": linea,
                        }
                        metricas = medir(de_la_parte[pertenece], medida, columna)
                        filas.append({**encabezado, **metricas})
    return pd.DataFrame(filas)


def main():
    config = leer_config()
    limpio = pd.read_csv(CARPETA_INTERMEDIOS / "cierre_hidalgo.csv")
    tabla = construir_tabla(limpio, config)
    abierta = tabla[tabla["parte"] != "prueba"]
    metricas = evaluar_lineas_base(abierta, config)

    ruta = RAIZ / "reports" / "results" / "lineas_base.csv"
    metricas.to_csv(ruta, index=False, encoding="utf-8")
    print(metricas.round(3).to_string(index=False))
    print(f"\nGuardado en {ruta}")


if __name__ == "__main__":
    main()
