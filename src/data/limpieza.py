"""Limpieza del cierre agrícola.

Pasos: filtrar el estado, agrupar, recalcular rendimiento y precio, y marcar casos
especiales. Aquí no se quitan atípicos ni se rellenan nulos: eso se aprende solo con
los años de entrenamiento, dentro del Pipeline del modelo.

Uso, desde la raíz del proyecto:  python -m src.data.limpieza
"""

import numpy as np

from src.data.carga import CARPETA_INTERMEDIOS, leer_cierres, leer_config

# Una fila limpia = un cultivo en un municipio, ciclo, modalidad, unidad y año.
CLAVE = [
    "Anio",
    "Idestado",
    "Idmunicipio",
    "Idciclo",
    "Idmodalidad",
    "Idcultivo",
    "Idunidadmedida",
]

# Nombre que corresponde a cada identificador (o grupo de identificadores).
NOMBRES = {
    "Nomestado": ["Idestado"],
    "Nommunicipio": ["Idestado", "Idmunicipio"],
    "Nomcicloproductivo": ["Idciclo"],
    "Nommodalidad": ["Idmodalidad"],
    "Nomcultivo": ["Idcultivo"],
    "Nomunidad": ["Idunidadmedida"],
}

# Cantidades que sí se pueden sumar. El rendimiento y el precio no se suman.
SUMABLES = [
    "Sembrada",
    "Cosechada",
    "Siniestrada",
    "Volumenproduccion",
    "Valorproduccion",
]

ID_PERENNES = 3


def dividir(numerador, denominador):
    """Divide dos columnas; si el denominador es 0, el resultado queda vacío."""
    return numerador / denominador.where(denominador > 0)


def agrupar_cierre(df):
    """Junta las filas de un mismo municipio repartidas en varios DDR o CADER.

    Se agrupa por identificadores y no por nombres, porque algunos municipios cambian
    de nombre entre años. Después se recalculan el rendimiento y el precio a partir de
    los totales: promediar los rendimientos daría el mismo peso a 1 ha que a 1,000 ha.
    """
    agrupado = df.groupby(CLAVE, as_index=False)[SUMABLES].sum()

    # Recuperamos los nombres: para cada identificador, el del año más reciente.
    ordenado = df.sort_values("Anio")
    for nombre, ids in NOMBRES.items():
        catalogo = ordenado.drop_duplicates(ids, keep="last")[[*ids, nombre]]
        agrupado = agrupado.merge(catalogo, on=ids, how="left", validate="many_to_one")

    agrupado["Rendimiento"] = dividir(
        agrupado["Volumenproduccion"], agrupado["Cosechada"]
    )
    agrupado["Preciomediorural"] = dividir(
        agrupado["Valorproduccion"], agrupado["Volumenproduccion"]
    )
    return agrupado


def marcar_casos(df, config):
    """Agrega columnas de apoyo (en minúsculas) sin borrar ninguna fila."""
    df = df.copy()
    df["es_perenne"] = df["Idciclo"] == ID_PERENNES
    df["con_cosecha"] = df["Cosechada"] > 0
    df["en_mezquital"] = (df["Idestado"] == config["estado"]["id"]) & df[
        "Idmunicipio"
    ].isin(config["valle_mezquital"])

    # Precios imposibles: no sabemos el valor correcto, así que quedan vacíos.
    df["precio_invalido"] = (df["Nomunidad"] == "Tonelada") & (
        df["Preciomediorural"] < config["precio_minimo_valido"]
    )
    df["Preciomediorural"] = df["Preciomediorural"].mask(df["precio_invalido"], np.nan)
    return df


def limpiar_cierre(df, config):
    """Aplica toda la limpieza y devuelve solo el estado configurado."""
    del_estado = df[df["Idestado"] == config["estado"]["id"]]
    limpio = marcar_casos(agrupar_cierre(del_estado), config)

    nombres = list(NOMBRES)
    primeras = ["Anio", *nombres]
    demas = [c for c in limpio.columns if c not in primeras]
    return limpio[primeras + demas].sort_values(CLAVE, ignore_index=True)


def main():
    config = leer_config()
    limpio = limpiar_cierre(leer_cierres(config["anios"]), config)
    ruta = CARPETA_INTERMEDIOS / "cierre_hidalgo.csv"
    limpio.to_csv(ruta, index=False, encoding="utf-8")
    print(f"{len(limpio):,} filas guardadas en {ruta}")


if __name__ == "__main__":
    main()
