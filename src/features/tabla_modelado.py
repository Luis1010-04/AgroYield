"""Tabla de modelado: qué pasó en un año objetivo y qué se sabía antes de él.

Una fila = un cultivo en un municipio, ciclo y modalidad, para un año objetivo. Sus
variables salen solo de años anteriores. Del año objetivo únicamente se guarda lo que
hay que predecir: el rendimiento y el precio.

Las medidas del año de prueba (2025) se borran antes de calcular nada. Sus filas
llevan variables, porque salen de 2024 o antes, pero no llevan objetivo.

Uso, desde la raíz del proyecto:  python -m src.features.tabla_modelado
"""

import numpy as np
import pandas as pd

from src.data.carga import CARPETA_INTERMEDIOS, RAIZ, leer_config
from src.data.limpieza import SUMABLES
from src.features.historial import (
    COMBINACION,
    datos_anteriores,
    mediana_ultimos_precios,
)

CARPETA_PROCESADOS = RAIZ / "data" / "processed"

MEDIDAS = [*SUMABLES, "Rendimiento", "Preciomediorural"]

# Cada medida del cierre, tomada del año anterior al objetivo.
DEL_ANIO_ANTERIOR = {
    "Rendimiento": "rendimiento_anterior",
    "Preciomediorural": "precio_anterior",
    "Sembrada": "sembrada_anterior",
    "Cosechada": "cosechada_anterior",
    "Siniestrada": "siniestrada_anterior",
    "Volumenproduccion": "volumen_anterior",
    "Valorproduccion": "valor_anterior",
}

# Variables calculadas con el pasado, para los modelos nuevos. El cultivo y la modalidad
# van en IDENTIFICACION. Sin `anios_historial`: el equipo la retiró el 15 de diciembre.
VARIABLES = [
    *DEL_ANIO_ANTERIOR.values(),
    "rendimiento_promedio",
    "precio_mediana",
]

# Lista congelada con la que se evaluó la fase 2, en el mismo orden. Incluye
# `anios_historial`. Solo sirve para repetir los resultados ya reportados (notebooks 03 y
# 07a, y `python -m src.evaluation.evaluar_modelos`), que el equipo decidió no rehacer.
VARIABLES_FASE_2 = [*VARIABLES, "anios_historial"]

IDENTIFICACION = {
    "Nommunicipio": "municipio",
    "Nomcicloproductivo": "ciclo",
    "Nommodalidad": "modalidad",
    "Nomcultivo": "cultivo",
    "es_perenne": "es_perenne",
    "en_mezquital": "en_mezquital",
}

# Lo que se quiere predecir, en su unidad y como cambio logarítmico.
REALES = {"Rendimiento": "rendimiento_real", "Preciomediorural": "precio_real"}
OBJETIVOS = ["objetivo_rendimiento", "objetivo_precio"]

COLUMNAS = [
    "parte",
    "anio_objetivo",
    *COMBINACION,
    *IDENTIFICACION.values(),
    # anios_historial se queda en la tabla: filtra las filas sin historial.
    *VARIABLES_FASE_2,
    *REALES.values(),
    *OBJETIVOS,
]


def anios_por_parte(config):
    """{2022: "entrenamiento", 2023: "entrenamiento", 2024: "validacion", ...}"""
    return {
        anio: parte
        for parte, anios in config["division_temporal"].items()
        for anio in anios
    }


def cerrar_prueba(limpio, config):
    """Vacía las medidas del año de prueba. Solo queda saber qué filas existen."""
    cerrado = limpio[
        ["Anio", *COMBINACION, "Nomunidad", *IDENTIFICACION, *MEDIDAS]
    ].copy()
    es_prueba = cerrado["Anio"] >= min(config["division_temporal"]["prueba"])
    cerrado[MEDIDAS] = cerrado[MEDIDAS].mask(es_prueba)
    return cerrado


def elegir_alcance(df, config):
    """Cultivos de ciclo en tonelada, más los perennes del equipo (alfalfa verde)."""
    en_tonelada = df["Nomunidad"] == config["unidad_ranking"]
    del_equipo = df["Nomcultivo"].isin(config["cultivos_equipo"])
    return df[en_tonelada & (~df["es_perenne"] | del_equipo)]


def resumir_pasado(alcance, anio_objetivo, config):
    """Variables de cada combinación, con datos anteriores a `anio_objetivo`."""
    previo = datos_anteriores(alcance, anio_objetivo, config)
    por_combinacion = previo.groupby(COMBINACION)
    pasado = por_combinacion.agg(
        rendimiento_promedio=("Rendimiento", "mean"),
        anios_historial=("Anio", "size"),
    )
    pasado["precio_mediana"] = mediana_ultimos_precios(
        previo, config["anios_para_precio"]
    )

    # El año anterior es exactamente A-1: un hueco no se llena con uno más viejo.
    anterior = previo[previo["Anio"] == anio_objetivo - 1].set_index(COMBINACION)
    anterior = anterior[list(DEL_ANIO_ANTERIOR)].rename(columns=DEL_ANIO_ANTERIOR)
    anterior["con_registro_anterior"] = True
    return pasado.join(anterior).reset_index()


def preparar_candidatas(limpio, config):
    """Une cada fila del alcance con su pasado, antes de descartar ninguna."""
    alcance = elegir_alcance(cerrar_prueba(limpio, config), config)
    partes = anios_por_parte(config)
    tablas = []
    for anio, parte in sorted(partes.items()):
        # Del año objetivo solo pasan la identificación y lo que se predice.
        del_anio = alcance.loc[
            alcance["Anio"] == anio, ["Anio", *COMBINACION, *IDENTIFICACION, *REALES]
        ].rename(columns={"Anio": "anio_objetivo", **IDENTIFICACION, **REALES})
        pasado = resumir_pasado(alcance, anio, config)
        unida = del_anio.merge(
            pasado, on=COMBINACION, how="left", validate="one_to_one"
        )
        tablas.append(unida.assign(parte=parte))

    candidatas = pd.concat(tablas, ignore_index=True)
    candidatas["con_registro_anterior"] = candidatas["con_registro_anterior"].notna()
    candidatas["anios_historial"] = candidatas["anios_historial"].fillna(0).astype(int)
    candidatas["objetivo_rendimiento"] = np.log(
        candidatas["rendimiento_real"] / candidatas["rendimiento_anterior"]
    )
    candidatas["objetivo_precio"] = np.log(
        candidatas["precio_real"] / candidatas["precio_anterior"]
    )
    return candidatas.sort_values(["anio_objetivo", *COMBINACION], ignore_index=True)


def marcar_descartes(candidatas):
    """Dice por qué sale cada fila. Cada una tiene un solo motivo: el primero.

    En la prueba no se sabe si hubo cosecha, porque ese dato sigue cerrado.
    """
    sin_cosecha = candidatas["rendimiento_real"].isna()
    return pd.Series(
        np.select(
            [
                sin_cosecha & (candidatas["parte"] != "prueba"),
                ~candidatas["con_registro_anterior"],
                candidatas["rendimiento_anterior"].isna(),
            ],
            [
                "sin cosecha ese año",
                "sin registro el año anterior",
                "sin cosecha el año anterior",
            ],
            default="se queda",
        ),
        index=candidatas.index,
    )


def construir_tabla(limpio, config):
    """Devuelve la tabla de modelado: solo filas con rendimiento el año anterior.

    `objetivo_precio` queda vacío cuando el precio de alguno de los dos años es
    inválido: esa fila sirve para el rendimiento, pero no para el precio.
    """
    candidatas = preparar_candidatas(limpio, config)
    se_quedan = marcar_descartes(candidatas) == "se queda"
    return candidatas.loc[se_quedan, COLUMNAS].reset_index(drop=True)


def contar_filas(limpio, config):
    """Cuenta, por año objetivo, cuántas filas quedan y por qué salen las demás."""
    candidatas = preparar_candidatas(limpio, config)
    motivo = marcar_descartes(candidatas)
    anio = candidatas["anio_objetivo"]
    sin_anterior = motivo == "sin registro el año anterior"
    columnas = {
        "en el alcance": motivo.notna(),
        "sin cosecha ese año": motivo == "sin cosecha ese año",
        "sin registro el año anterior": sin_anterior,
        "sin cosecha el año anterior": motivo == "sin cosecha el año anterior",
        "quedan para rendimiento": motivo == "se queda",
        "quedan para precio": candidatas["objetivo_precio"].notna(),
        "sin registro anterior, pero con uno más viejo": sin_anterior
        & (candidatas["anios_historial"] > 0),
    }
    conteo = pd.DataFrame(columnas).groupby(anio).sum().astype("Int64")

    # En la prueba estos dos conteos no son 0: no se conocen, y quedan vacíos.
    es_prueba = conteo.index.isin(config["division_temporal"]["prueba"])
    conteo.loc[es_prueba, ["sin cosecha ese año", "quedan para precio"]] = pd.NA
    return conteo


def dividir_por_anio(tabla, config):
    """Separa la tabla por año objetivo: entrenamiento, validacion y prueba."""
    return {
        parte: tabla[tabla["anio_objetivo"].isin(anios)]
        for parte, anios in config["division_temporal"].items()
    }


def main():
    config = leer_config()
    limpio = pd.read_csv(CARPETA_INTERMEDIOS / "cierre_hidalgo.csv")
    print("Filas por año objetivo:")
    print(contar_filas(limpio, config).T.to_string())

    partes = dividir_por_anio(construir_tabla(limpio, config), config)
    abiertas = pd.concat([partes["entrenamiento"], partes["validacion"]])
    # La prueba va en su propio archivo y sin columnas de resultado.
    cerrada = partes["prueba"].drop(columns=[*REALES.values(), *OBJETIVOS])
    archivos = {
        "tabla_modelado.csv": abiertas,
        "prueba_2025_sin_resultados.csv": cerrada,
    }
    for nombre, tabla in archivos.items():
        ruta = CARPETA_PROCESADOS / nombre
        tabla.to_csv(ruta, index=False, encoding="utf-8")
        print(f"{len(tabla):,} filas guardadas en {ruta}")


if __name__ == "__main__":
    main()
