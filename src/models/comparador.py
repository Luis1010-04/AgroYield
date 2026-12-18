"""Comparador de cultivos con la línea base del sistema: repetir el último año.

Responde "¿qué cultivo me conviene considerar?" para un municipio, ciclo y modalidad.
Estima el rendimiento y el precio con el último año que tiene registro, con la misma
función que la API v0 (`repetir_ultimo_anio`), para que haya una sola implementación.

Uso, desde la raíz del proyecto:
    python -m src.models.comparador "Ixmiquilpan" "Primavera-Verano" "Riego"
"""

import argparse
import difflib

import pandas as pd

from src.api.servicio import SIN_PERDIDAS, repetir_ultimo_anio
from src.data.carga import CARPETA_INTERMEDIOS, leer_config

SIN_DATO = "sin dato"


def verificar_opcion(valor, opciones, nombre):
    """Detiene el programa con un mensaje claro si la opción no existe."""
    if valor in opciones:
        return
    parecidas = difflib.get_close_matches(valor, opciones, n=3) or sorted(opciones)
    raise ValueError(
        f"No existe {nombre} '{valor}'. Opciones: {', '.join(parecidas[:10])}"
    )


def comparar_cultivos(limpio, municipio, ciclo, modalidad, anio_objetivo, config):
    """Devuelve tres tablas: ranking, poco_historial y perennes.

    El ranking se ordena por ingreso estimado por hectárea, de mayor a menor. El riesgo
    va en su propia columna: no se mezcla en el orden para que el usuario lo valore.
    """
    ciclos = set(limpio.loc[~limpio["es_perenne"], "Nomcicloproductivo"])
    verificar_opcion(municipio, set(limpio["Nommunicipio"]), "el municipio")
    verificar_opcion(ciclo, ciclos, "el ciclo")
    verificar_opcion(modalidad, set(limpio["Nommodalidad"]), "la modalidad")

    estimaciones = repetir_ultimo_anio(limpio, anio_objetivo, config)
    del_lugar = estimaciones[
        (estimaciones["municipio"] == municipio)
        & (estimaciones["modalidad"] == modalidad)
    ].sort_values(["ingreso", "cultivo"], ascending=[False, True])

    del_ciclo = del_lugar[(del_lugar["ciclo"] == ciclo) & ~del_lugar["es_perenne"]]
    suficiente = del_ciclo["anios_historial"] >= config["minimo_anios_historial"]
    tablas = {
        "ranking": del_ciclo[suficiente],
        "poco_historial": del_ciclo[~suficiente],
        "perennes": del_lugar[del_lugar["es_perenne"]],
    }
    return {nombre: t.reset_index(drop=True) for nombre, t in tablas.items()}


def describir_riesgo(riesgo):
    """0 -> "sin pérdidas registradas"; un riesgo diminuto no se escribe como "0.0%"."""
    if pd.isna(riesgo):
        return SIN_DATO
    if riesgo == 0:
        return SIN_PERDIDAS
    if riesgo < 0.001:
        return "menos de 0.1%"
    return f"{riesgo:.1%}"


def dar_formato(tabla):
    """Prepara una tabla para leerla: unidades claras y "sin dato" en los vacíos."""

    def texto(columna, formato):
        return columna.map(lambda v: SIN_DATO if pd.isna(v) else formato.format(v))

    return pd.DataFrame(
        {
            "Cultivo": tabla["cultivo"],
            "Rendimiento (t/ha)": texto(tabla["rendimiento"], "{:,.2f}"),
            "Año del rendimiento": texto(tabla["anio_rendimiento"], "{:.0f}"),
            "Precio ($/t)": texto(tabla["precio"], "{:,.0f}"),
            "Año del precio": texto(tabla["anio_precio"], "{:.0f}"),
            "Valor ($/ha)": texto(tabla["ingreso"], "{:,.0f}"),
            "Riesgo": tabla["riesgo"].map(describir_riesgo),
            "Años con registro": tabla["anios_historial"],
            "Aviso": tabla["aviso"],
        }
    )


def main():
    parser = argparse.ArgumentParser(description="Compara cultivos con su historial.")
    parser.add_argument("municipio")
    parser.add_argument("ciclo", help="Otoño-Invierno o Primavera-Verano")
    parser.add_argument("modalidad", help="Riego o Temporal")
    opciones = parser.parse_args()

    config = leer_config()
    anio = config["anio_a_estimar"]
    limpio = pd.read_csv(CARPETA_INTERMEDIOS / "cierre_hidalgo.csv")
    try:
        tablas = comparar_cultivos(
            limpio,
            opciones.municipio,
            opciones.ciclo,
            opciones.modalidad,
            anio,
            config,
        )
    except ValueError as error:
        parser.error(str(error))

    titulos = {
        "ranking": "RANKING, por valor estimado por hectárea (no es ganancia)",
        "poco_historial": "POCO HISTORIAL: menos de "
        f"{config['minimo_anios_historial']} años, no compiten en el ranking",
        "perennes": "PERENNES: duran varios años, no son una decisión de cada ciclo",
    }
    print(f"{opciones.municipio} | {opciones.ciclo} | {opciones.modalidad}")
    print(
        f"Estimación para {anio} con datos anteriores a ese año: se repite el último "
        "año con registro (línea base del sistema)."
    )
    for nombre, titulo in titulos.items():
        print(f"\n{titulo}")
        tabla = tablas[nombre]
        vacia = "Ningún cultivo en esta sección."
        print(vacia if tabla.empty else dar_formato(tabla).to_string(index=False))
    print(
        "\nRendimiento y precio: los del último año con registro; si no es el año "
        "anterior, la columna del año lo dice.\n"
        "Riesgo = superficie siniestrada / sembrada en los años con registro. "
        f'"{SIN_PERDIDAS}" no significa que no haya riesgo.'
    )


if __name__ == "__main__":
    main()
