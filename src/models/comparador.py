"""Comparador de cultivos con promedios históricos (fase 1).

Responde "¿qué cultivo me conviene considerar?" para un municipio, ciclo y modalidad.

Uso, desde la raíz del proyecto:
    python -m src.models.comparador "Ixmiquilpan" "Primavera-Verano" "Riego"
"""

import argparse
import difflib

import pandas as pd

from src.data.carga import CARPETA_INTERMEDIOS, leer_config
from src.features.historial import resumir_historial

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

    El ranking se ordena por valor estimado por hectárea, de mayor a menor. El riesgo
    va en su propia columna: no se mezcla en el orden para que el usuario lo valore.
    """
    ciclos = set(limpio.loc[~limpio["es_perenne"], "Nomcicloproductivo"])
    verificar_opcion(municipio, set(limpio["Nommunicipio"]), "el municipio")
    verificar_opcion(ciclo, ciclos, "el ciclo")
    verificar_opcion(modalidad, set(limpio["Nommodalidad"]), "la modalidad")

    resumen = resumir_historial(limpio, anio_objetivo, config)
    del_lugar = resumen[
        (resumen["municipio"] == municipio) & (resumen["modalidad"] == modalidad)
    ].sort_values("valor_por_ha", ascending=False)

    del_ciclo = del_lugar[del_lugar["ciclo"] == ciclo]
    suficiente = del_ciclo["anios_historial"] >= config["minimo_anios_historial"]
    tablas = {
        "ranking": del_ciclo[suficiente],
        "poco_historial": del_ciclo[~suficiente],
        "perennes": del_lugar[del_lugar["es_perenne"]],
    }
    return {nombre: t.reset_index(drop=True) for nombre, t in tablas.items()}


def dar_formato(tabla):
    """Prepara una tabla para leerla: unidades claras y "sin dato" en los vacíos."""

    def texto(columna, formato):
        return columna.map(lambda v: SIN_DATO if pd.isna(v) else formato.format(v))

    return pd.DataFrame(
        {
            "Cultivo": tabla["cultivo"],
            "Rendimiento (t/ha)": texto(tabla["rendimiento_esperado"], "{:,.2f}"),
            "Precio ($/t)": texto(tabla["precio_esperado"], "{:,.0f}"),
            "Valor ($/ha)": texto(tabla["valor_por_ha"], "{:,.0f}"),
            "Riesgo": texto(tabla["riesgo"], "{:.1%}"),
            "Años incluidos": tabla["anios_incluidos"].map(
                lambda anios: ", ".join(map(str, anios)) or SIN_DATO
            ),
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
    print(f"Estimación para {anio} con datos anteriores a ese año.")
    for nombre, titulo in titulos.items():
        print(f"\n{titulo}")
        tabla = tablas[nombre]
        vacia = "Ningún cultivo en esta sección."
        print(vacia if tabla.empty else dar_formato(tabla).to_string(index=False))
    print(
        "\nRiesgo = superficie siniestrada / sembrada en los años incluidos. "
        "0.0% significa que no se registraron pérdidas esos años, no que no haya riesgo."
    )


if __name__ == "__main__":
    main()
