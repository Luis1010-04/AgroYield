"""Compara los modelos con las líneas base en validación y aplica el criterio.

Criterio (documento de verdad, Decisiones del equipo): un modelo se acepta si su MAE en
logaritmo es menor que el de las dos líneas base y no es claramente peor en la otra
escala. Se juzga por grupo: donde no cumple, el sistema usa la línea base.

Uso, desde la raíz del proyecto:  python -m src.evaluation.evaluar_modelos
"""

import numpy as np
import pandas as pd

from src.data.carga import CARPETA_INTERMEDIOS, RAIZ, leer_config
from src.evaluation.lineas_base import (
    LINEAS_BASE,
    elegir_grupos,
    evaluar_lineas_base,
)
from src.features.tabla_modelado import (
    VARIABLES,
    VARIABLES_FASE_2,
    construir_tabla,
    dividir_por_anio,
)
from src.models.regresion import ajustar, crear_candidatos, estimar

# t/ha y pesos solo se reportan, y solo cuentan, en los cultivos del equipo.
GRUPOS_DEL_EQUIPO = [
    "Maíz grano, riego",
    "Maíz grano, temporal",
    "Alfalfa verde (perenne, riego)",
]
GRUPOS_JUZGADOS = [
    "Total",
    "Cultivos de ciclo, riego",
    "Cultivos de ciclo, temporal",
    *GRUPOS_DEL_EQUIPO,
]


def ajustar_todos(entrenamiento, config, variables=VARIABLES):
    """Ajusta los tres candidatos para cada medida: {medida: {nombre: modelo}}."""
    return {
        medida: {
            nombre: ajustar(nombre, entrenamiento, medida, config, variables)
            for nombre in crear_candidatos(config)
        }
        for medida in LINEAS_BASE
    }


def evaluar_modelos(tabla, modelos, config):
    """Métricas de los modelos y de las líneas base, sobre las mismas filas.

    El maíz va por modalidad, y t/ha y pesos solo aparecen en los cultivos del equipo.
    """
    con_estimaciones = tabla.copy()
    columnas = {medida: dict(lineas) for medida, lineas in LINEAS_BASE.items()}
    for medida, por_nombre in modelos.items():
        for nombre, modelo in por_nombre.items():
            columna = f"{medida} según {nombre}"
            con_estimaciones[columna] = estimar(modelo, tabla, medida)
            columnas[medida][nombre] = columna

    metricas = evaluar_lineas_base(con_estimaciones, config, columnas)
    metricas = metricas.rename(columns={"linea_base": "estimacion"})
    metricas = metricas[metricas["grupo"].isin(GRUPOS_JUZGADOS)].reset_index(drop=True)
    fuera_del_equipo = ~metricas["grupo"].isin(GRUPOS_DEL_EQUIPO)
    metricas.loc[fuera_del_equipo, ["MAE (unidades)", "RMSE (unidades)"]] = np.nan
    es_base = [
        estimacion in LINEAS_BASE[medida]
        for medida, estimacion in zip(
            metricas["medida"], metricas["estimacion"], strict=True
        )
    ]
    metricas.insert(
        4, "tipo", pd.Series(es_base).map({True: "línea base", False: "modelo"})
    )
    return metricas


def elegir_candidato(metricas):
    """Por medida, el modelo con menor MAE en log en el total. Uno solo por medida."""
    total = metricas[(metricas["grupo"] == "Total") & (metricas["tipo"] == "modelo")]
    mejores = total.loc[total.groupby("medida", sort=False)["MAE (log)"].idxmin()]
    return dict(zip(mejores["medida"], mejores["estimacion"], strict=True))


def juzgar(metricas, elegidos, config):
    """Aplica el criterio de aceptación a cada grupo del modelo elegido."""
    reglas = config["modelos"]
    veredictos = []
    for medida, nombre in elegidos.items():
        de_medida = metricas[metricas["medida"] == medida]
        for grupo in GRUPOS_JUZGADOS:
            t = de_medida[de_medida["grupo"] == grupo].set_index("estimacion")
            if t.empty:
                continue
            modelo, bases = t.loc[nombre], t[t["tipo"] == "línea base"]
            base_log = bases["MAE (log)"].min()
            base_unidades = bases["MAE (unidades)"].min()
            gana = modelo["MAE (log)"] < base_log

            del_equipo = grupo in GRUPOS_DEL_EQUIPO
            limite = base_unidades * (1 + reglas["tolerancia_otra_escala"])
            peor = del_equipo and modelo["MAE (unidades)"] > limite + 1e-12
            veredictos.append(
                {
                    "medida": medida,
                    "modelo": nombre,
                    "grupo": grupo,
                    "filas": modelo["filas"],
                    "pocas filas": modelo["filas"] < reglas["pocas_filas"],
                    "MAE log, modelo": modelo["MAE (log)"],
                    "MAE log, mejor base": base_log,
                    "mejor base": bases["MAE (log)"].idxmin(),
                    "cambio log (%)": 100 * (modelo["MAE (log)"] / base_log - 1),
                    "gana en log": gana,
                    "MAE unidades, modelo": modelo["MAE (unidades)"]
                    if del_equipo
                    else None,
                    "MAE unidades, mejor base": base_unidades if del_equipo else None,
                    "claramente peor en unidades": peor if del_equipo else None,
                    "se acepta": bool(gana and not peor),
                }
            )
    return pd.DataFrame(veredictos)


def agregar_intervalos(veredictos, tabla, modelos, config, repeticiones=2000):
    """Agrega un intervalo de 95 % de la diferencia de MAE en log (modelo - base).

    Se repite el cálculo con municipios elegidos al azar, con reemplazo. Si el intervalo
    incluye el 0, la diferencia podría ser casualidad. Es informativo: no cambia el
    criterio de aceptación.
    """
    grupos = elegir_grupos(tabla)
    limites = []
    for fila in veredictos.to_dict("records"):
        medida = fila["medida"]
        t = tabla[grupos[fila["grupo"]]].dropna(subset=[f"objetivo_{medida}"])
        modelo = estimar(modelos[medida][fila["modelo"]], t, medida)
        base = t[LINEAS_BASE[medida][fila["mejor base"]]]
        real = t[f"{medida}_real"]
        diferencia = np.log(real / modelo).abs() - np.log(real / base).abs()

        por_municipio = diferencia.groupby(t["Idmunicipio"]).agg(["sum", "size"])
        # Una semilla por grupo: el resultado no depende del orden de las filas.
        azar = np.random.default_rng(config["modelos"]["random_state"])
        sorteo = azar.integers(
            len(por_municipio), size=(repeticiones, len(por_municipio))
        )
        sumas = por_municipio["sum"].to_numpy()[sorteo].sum(axis=1)
        filas = por_municipio["size"].to_numpy()[sorteo].sum(axis=1)
        bajo, alto = np.quantile(sumas / filas, [0.025, 0.975])
        limites.append(
            {
                "diferencia log": diferencia.mean(),
                "de": bajo,
                "a": alto,
                "puede ser casualidad": bool(bajo <= 0 <= alto),
            }
        )
    return veredictos.join(pd.DataFrame(limites, index=veredictos.index))


def main():
    config = leer_config()
    limpio = pd.read_csv(CARPETA_INTERMEDIOS / "cierre_hidalgo.csv")
    partes = dividir_por_anio(construir_tabla(limpio, config), config)
    # Repite la comparación ya reportada, con las variables de la fase 2. El equipo
    # decidió no volver a correrla en 2024 por haber retirado anios_historial.
    modelos = ajustar_todos(partes["entrenamiento"], config, VARIABLES_FASE_2)
    metricas = evaluar_modelos(partes["validacion"], modelos, config)
    veredictos = juzgar(metricas, elegir_candidato(metricas), config)
    veredictos = agregar_intervalos(veredictos, partes["validacion"], modelos, config)

    for nombre, tabla in {
        "metricas_modelos_2024.csv": metricas,
        "veredictos_modelos_2024.csv": veredictos,
    }.items():
        ruta = RAIZ / "reports" / "results" / nombre
        tabla.to_csv(ruta, index=False, encoding="utf-8")
        print(f"Guardado en {ruta}")
    columnas = ["medida", "modelo", "grupo", "filas", "cambio log (%)", "se acepta"]
    print(veredictos[columnas].round(1).to_string(index=False))


if __name__ == "__main__":
    main()
