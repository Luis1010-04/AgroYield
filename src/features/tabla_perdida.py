"""Tabla de pérdida: ¿se perdió 20 % o más del maíz grano de temporal?

Es la base de un experimento EXPLORATORIO (notebook 07b). El esquema de años es
provisional: el equipo todavía no decide cómo validar el modelo de pérdida.

Una fila = el maíz grano de temporal de un municipio y un ciclo, para un año objetivo. A
diferencia de la tabla de rendimiento, aquí sí entran las filas sin cosecha: son las
pérdidas totales. Las variables salen solo de años anteriores al objetivo.

El año de prueba (2025) se descarta antes de calcular nada.

Uso, desde la raíz del proyecto:  python -m src.features.tabla_perdida
"""

import pandas as pd

from src.data.carga import CARPETA_INTERMEDIOS, leer_config
from src.data.limpieza import dividir
from src.features.historial import COMBINACION, datos_anteriores
from src.features.tabla_modelado import (
    CARPETA_PROCESADOS,
    VARIABLES,
    resumir_pasado,
)

# Las de la tabla de modelado, menos los años de historial: el equipo los retiró de
# cualquier modelo nuevo.
VARIABLES_PERDIDA = [
    *[variable for variable in VARIABLES if variable != "anios_historial"],
    "proporcion_siniestrada_anterior",
    "frecuencia_perdida",
]

IDENTIFICACION = {"Nommunicipio": "municipio", "Nomcicloproductivo": "ciclo"}

COLUMNAS_PERDIDA = [
    "parte",
    "anio_objetivo",
    *COMBINACION,
    *IDENTIFICACION.values(),
    *VARIABLES_PERDIDA,
    "perdida",
]


def anios_del_esquema(config):
    """{2022: "entrenamiento", 2023: "validacion", 2024: "falsas_alarmas"}"""
    esquema = config["experimentos"]["perdida"]["esquema"]
    anios = {anio: parte for parte, lista in esquema.items() for anio in lista}
    cerrados = sorted(set(anios) & set(config["division_temporal"]["prueba"]))
    if cerrados:
        raise ValueError(f"La prueba sigue cerrada: {cerrados} no se puede usar")
    return anios


def elegir_filas(limpio, config):
    """Maíz grano de temporal con superficie sembrada, sin el año de prueba.

    Agrega `perdida`: 1 si lo siniestrado es al menos 20 % de lo sembrado, 0 si no.
    """
    reglas = config["experimentos"]["perdida"]
    filas = limpio[
        (limpio["Anio"] < min(config["division_temporal"]["prueba"]))
        & (limpio["Nomcultivo"] == reglas["cultivo"])
        & (limpio["Nommodalidad"] == reglas["modalidad"])
        & (limpio["Nomunidad"] == config["unidad_ranking"])
        & (limpio["Sembrada"] > 0)
    ].copy()
    filas["proporcion_siniestrada"] = dividir(filas["Siniestrada"], filas["Sembrada"])
    # El margen evita que el redondeo de la computadora deje fuera un 20 % exacto.
    filas["perdida"] = (
        filas["proporcion_siniestrada"] >= reglas["umbral"] - 1e-9
    ).astype(int)
    return filas


def resumir_perdidas_pasadas(filas, anio_objetivo, config):
    """Pérdidas de cada municipio y ciclo, con datos anteriores a `anio_objetivo`."""
    previo = datos_anteriores(filas, anio_objetivo, config)
    anterior = previo[previo["Anio"] == anio_objetivo - 1].set_index(COMBINACION)
    return pd.DataFrame(
        {
            # En cuántos de los años anteriores hubo pérdida: 0.5 es uno de cada dos.
            "frecuencia_perdida": previo.groupby(COMBINACION)["perdida"].mean(),
            "proporcion_siniestrada_anterior": anterior["proporcion_siniestrada"],
        }
    ).reset_index()


def preparar_candidatas_perdida(limpio, config):
    """Une cada fila con su pasado, antes de descartar las que no tienen año anterior."""
    filas = elegir_filas(limpio, config)
    tablas = []
    for anio, parte in sorted(anios_del_esquema(config).items()):
        # Del año objetivo solo pasan la identificación y la respuesta.
        del_anio = filas.loc[
            filas["Anio"] == anio, ["Anio", *COMBINACION, *IDENTIFICACION, "perdida"]
        ].rename(columns={"Anio": "anio_objetivo", **IDENTIFICACION})
        for pasado in [
            resumir_pasado(filas, anio, config),
            resumir_perdidas_pasadas(filas, anio, config),
        ]:
            del_anio = del_anio.merge(
                pasado, on=COMBINACION, how="left", validate="one_to_one"
            )
        tablas.append(del_anio.assign(parte=parte))

    candidatas = pd.concat(tablas, ignore_index=True)
    candidatas["con_registro_anterior"] = candidatas["con_registro_anterior"].notna()
    return candidatas.sort_values(["anio_objetivo", *COMBINACION], ignore_index=True)


def construir_tabla_perdida(limpio, config):
    """Devuelve la tabla de pérdida: solo filas con registro el año anterior.

    Si el año anterior se perdió todo, la fila se queda: su rendimiento anterior está
    vacío, pero se sabe que hubo una pérdida total, y eso importa aquí.
    """
    candidatas = preparar_candidatas_perdida(limpio, config)
    return candidatas.loc[
        candidatas["con_registro_anterior"], COLUMNAS_PERDIDA
    ].reset_index(drop=True)


def contar_perdidas(limpio, config):
    """Por año: cuántos casos con y sin pérdida hay, y cuántos llegan a la tabla.

    El primer año de los datos solo sirve como historial, así que no llega a la tabla.
    """
    filas = elegir_filas(limpio, config)
    por_anio = filas.groupby("Anio")
    conteo = pd.DataFrame(
        {
            "filas": por_anio.size(),
            "con pérdida": por_anio["perdida"].sum(),
            "sin pérdida": por_anio.size() - por_anio["perdida"].sum(),
            "sin nada de cosecha": por_anio["con_cosecha"].agg(lambda s: (~s).sum()),
        }
    )
    candidatas = preparar_candidatas_perdida(limpio, config)
    con_anterior = candidatas["con_registro_anterior"]
    anio = candidatas["anio_objetivo"]
    del_esquema = {
        "sin registro el año anterior": ~con_anterior,
        "en la tabla": con_anterior,
        "en la tabla, con pérdida": con_anterior & (candidatas["perdida"] == 1),
    }
    for nombre, marca in del_esquema.items():
        conteo[nombre] = marca.groupby(anio).sum()
    return conteo.astype("Int64")


def dividir_por_esquema(tabla, config):
    """Separa la tabla según el esquema provisional de años."""
    esquema = config["experimentos"]["perdida"]["esquema"]
    return {
        parte: tabla[tabla["anio_objetivo"].isin(anios)]
        for parte, anios in esquema.items()
    }


def main():
    config = leer_config()
    limpio = pd.read_csv(CARPETA_INTERMEDIOS / "cierre_hidalgo.csv")
    print("Maíz grano de temporal en Hidalgo, por año:")
    print(contar_perdidas(limpio, config).T.to_string())

    tabla = construir_tabla_perdida(limpio, config)
    ruta = CARPETA_PROCESADOS / "tabla_perdida.csv"
    tabla.to_csv(ruta, index=False, encoding="utf-8")
    print(f"{len(tabla):,} filas guardadas en {ruta}")


if __name__ == "__main__":
    main()
