"""Auditoría de los datos originales: cuenta lo básico que cita el documento de verdad.

Reproduce: filas, municipios y cultivos por año; rendimientos y precios vacíos;
unidades de medida; filas repetidas; filas sin cosecha; precios imposibles; tamaño y
superficie siniestrada de la alfalfa; cobertura de la lluvia, y huellas SHA-256.

No reproduce las cifras de rendimientos repetidos entre municipios, cambio anual,
siniestros de los demás cultivos ni historial disponible: siguen en los notebooks.

Solo lee data/raw/. No modifica nada ni guarda archivos.

Regla del año cerrado (`division_temporal: prueba` en configs/proyecto.yaml, hoy 2025):
es la prueba final y sus medidas no se miran. De ese año en adelante solo se cuentan
filas, claves, vacíos y repeticiones. Toda comprobación que necesita mirar valores
(filas sin cosecha, precios, siniestros) usa únicamente los años anteriores.

Uso, desde la raíz del proyecto:  python -m src.evaluation.auditoria
"""

import hashlib
import numbers
from pathlib import Path

import pandas as pd

from src.data.carga import CARPETA_CRUDOS, leer_cierres, leer_config

# Una fila única = un cultivo en un municipio, ciclo, modalidad, unidad y año.
CLAVE = [
    "Anio",
    "Idestado",
    "Idmunicipio",
    "Idciclo",
    "Idmodalidad",
    "Idcultivo",
    "Idunidadmedida",
]

CULTIVO_ALFALFA = "Alfalfa verde"
ID_UNIDAD_TONELADA = 200201
ARCHIVO_PRECIPITACION = "PRECIPITACION_HORA.csv"


def anio_cerrado(config):
    """El año reservado para la prueba final, según `division_temporal`.

    No se toma el último de `anios`: al agregar 2026, 2025 quedaría abierto.
    """
    return min(config["division_temporal"]["prueba"])


def anios_abiertos(tabla, config):
    """Filas de los años cuyas medidas sí se pueden mirar: los anteriores al cerrado."""
    return tabla[tabla["Anio"] < anio_cerrado(config)]


# --- Solo cuentan filas, claves y nulos: valen para todos los años -----------------


def filas_por_anio(crudo):
    """Filas, municipios y cultivos distintos por año, y el total."""
    municipios = crudo[["Anio", "Idestado", "Idmunicipio"]].drop_duplicates()
    por_anio = pd.DataFrame(
        {
            "filas": crudo.groupby("Anio").size(),
            "municipios": municipios.groupby("Anio").size(),
            "cultivos": crudo.groupby("Anio")["Idcultivo"].nunique(),
        }
    )
    por_anio.loc["Total"] = [
        len(crudo),
        len(crudo[["Idestado", "Idmunicipio"]].drop_duplicates()),
        crudo["Idcultivo"].nunique(),
    ]
    return por_anio


def nulos(crudo, id_estado):
    """Cuántos rendimientos y precios faltan, en el total nacional y en el estado."""
    columnas = ["Rendimiento", "Preciomediorural"]
    nacional = crudo[columnas].isna().sum()
    estado = crudo.loc[crudo["Idestado"] == id_estado, columnas].isna().sum()
    return pd.DataFrame({"nacional": nacional, "estado": estado})


def nulos_por_anio(crudo, id_estado):
    """Rendimientos vacíos por año, nacional y del estado."""
    vacios = crudo["Rendimiento"].isna()
    en_estado = crudo["Idestado"] == id_estado
    return pd.DataFrame(
        {
            "nacional": vacios.groupby(crudo["Anio"]).sum(),
            "estado": (vacios & en_estado).groupby(crudo["Anio"]).sum(),
        }
    )


def unidades(crudo, id_estado):
    """Unidades de medida distintas y proporción en tonelada (por clave de unidad)."""
    estado = crudo[crudo["Idestado"] == id_estado]
    return pd.DataFrame(
        {
            "unidades": [
                crudo["Idunidadmedida"].nunique(),
                estado["Idunidadmedida"].nunique(),
            ],
            "proporcion_tonelada": [
                (crudo["Idunidadmedida"] == ID_UNIDAD_TONELADA).mean(),
                (estado["Idunidadmedida"] == ID_UNIDAD_TONELADA).mean(),
            ],
        },
        index=["nacional", "estado"],
    )


def contar_repeticiones(tabla):
    """Filas repetidas de una tabla y en cuántos estados hay claves repetidas.

    Una clave repetida cuenta todas las filas que la comparten, no solo las sobrantes.
    """
    con_clave_repetida = tabla[tabla.duplicated(CLAVE, keep=False)]
    return {
        "filas_exactas": tabla.duplicated().sum(),
        "filas_con_clave_repetida": len(con_clave_repetida),
        "estados_con_clave_repetida": con_clave_repetida["Idestado"].nunique(),
    }


def repeticiones(crudo, id_estado):
    """Filas exactamente repetidas y filas que comparten clave, nacional y del estado."""
    estado = crudo[crudo["Idestado"] == id_estado]
    return pd.DataFrame(
        [contar_repeticiones(crudo), contar_repeticiones(estado)],
        index=["nacional", "estado"],
    )


def tamano_del_estado(crudo, id_estado):
    """Filas y municipios del estado."""
    estado = crudo[crudo["Idestado"] == id_estado]
    return {"filas": len(estado), "municipios": estado["Idmunicipio"].nunique()}


# --- Miran valores: solo con los años abiertos --------------------------------------


def filas_sin_cosecha(crudo, config):
    """Filas sin superficie cosechada y cuántas traen rendimiento o precio igual a 0."""
    abiertos = anios_abiertos(crudo, config)
    sin = abiertos[abiertos["Cosechada"] == 0]
    sin_estado = sin[sin["Idestado"] == config["estado"]["id"]]
    return pd.DataFrame(
        {
            "filas_sin_cosecha": [len(sin), len(sin_estado)],
            "con_rendimiento_0": [
                (sin["Rendimiento"] == 0).sum(),
                (sin_estado["Rendimiento"] == 0).sum(),
            ],
            "con_precio_0": [
                (sin["Preciomediorural"] == 0).sum(),
                (sin_estado["Preciomediorural"] == 0).sum(),
            ],
        },
        index=["nacional", "estado"],
    )


def precios_invalidos(crudo, config):
    """Precios por tonelada entre 0 y el mínimo válido, por año. El 0 se cuenta aparte."""
    abiertos = anios_abiertos(crudo, config)
    en_tonelada = abiertos[abiertos["Idunidadmedida"] == ID_UNIDAD_TONELADA]
    precio = en_tonelada["Preciomediorural"]
    bajos = en_tonelada[(precio > 0) & (precio < config["precio_minimo_valido"])]
    en_estado = bajos[bajos["Idestado"] == config["estado"]["id"]]
    return (
        pd.DataFrame(
            {
                "nacional": bajos.groupby("Anio").size(),
                "estado": en_estado.groupby("Anio").size(),
            }
        )
        .reindex(sorted(abiertos["Anio"].unique()))
        .fillna(0)
    )


def alfalfa(crudo, config):
    """Alfalfa verde en el estado.

    Filas y municipios se cuentan en todos los años (son claves). La superficie
    siniestrada solo mira los años abiertos.
    """
    en_estado = crudo[
        (crudo["Idestado"] == config["estado"]["id"])
        & (crudo["Nomcultivo"] == CULTIVO_ALFALFA)
    ]
    abiertas = anios_abiertos(en_estado, config)
    return {
        "filas_todos_los_anios": len(en_estado),
        "municipios_todos_los_anios": en_estado["Idmunicipio"].nunique(),
        "siniestrada_total_anios_abiertos": float(abiertas["Siniestrada"].sum()),
    }


# --- Archivos ------------------------------------------------------------------------


def huella_sha256(ruta):
    """Huella SHA-256 de un archivo, leído por bloques."""
    resumen = hashlib.sha256()
    with open(ruta, "rb") as archivo:
        for bloque in iter(lambda: archivo.read(1 << 20), b""):
            resumen.update(bloque)
    return resumen.hexdigest()


def huellas(carpeta=CARPETA_CRUDOS):
    """Huella de cada CSV de la carpeta, ordenados por nombre."""
    return {
        ruta.name: huella_sha256(ruta) for ruta in sorted(Path(carpeta).glob("*.csv"))
    }


def resumen_precipitacion(carpeta=CARPETA_CRUDOS):
    """Filas, estaciones y rango de fechas del archivo de precipitación."""
    tabla = pd.read_csv(Path(carpeta) / ARCHIVO_PRECIPITACION)
    fechas = pd.to_datetime(tabla["fecha"])
    return {
        "filas": len(tabla),
        "estaciones": tabla["estacionID"].nunique(),
        "primera_fecha": fechas.min().isoformat(),
        "ultima_fecha": fechas.max().isoformat(),
    }


# --- Presentación --------------------------------------------------------------------


def _tabla(df):
    """Tabla en texto con formato Markdown, sin depender de paquetes extra."""
    df = df.copy()
    df.index = df.index.map(str)
    df = df.reset_index()
    columnas = [str(c) for c in df.columns]
    lineas = ["| " + " | ".join(columnas) + " |", "|" + "---|" * len(columnas)]
    for _, fila in df.iterrows():
        lineas.append("| " + " | ".join(_formato(v) for v in fila) + " |")
    return "\n".join(lineas)


def _formato(valor):
    if isinstance(valor, bool):
        return str(valor)
    if isinstance(valor, numbers.Real):
        if float(valor).is_integer():
            return f"{int(valor):,}"
        return f"{float(valor):.3f}"
    return str(valor)


def _diccionario(d):
    return _tabla(pd.DataFrame({"valor": d}))


def construir_reporte(crudo, config, carpeta=CARPETA_CRUDOS):
    """Arma el reporte completo en texto."""
    id_estado = config["estado"]["id"]
    cerrado = anio_cerrado(config)
    partes = [
        "# Auditoría de datos",
        f"Año cerrado: {cerrado}. De ese año en adelante solo se cuentan filas, claves y vacíos; "
        f"las comprobaciones que miran valores usan los años anteriores.",
        "## Filas, municipios y cultivos por año",
        _tabla(filas_por_anio(crudo)),
        f"## {config['estado']['nombre']}: filas y municipios",
        _diccionario(tamano_del_estado(crudo, id_estado)),
        "## Rendimientos y precios vacíos",
        _tabla(nulos(crudo, id_estado)),
        "### Rendimientos vacíos por año",
        _tabla(nulos_por_anio(crudo, id_estado)),
        "## Unidades de medida",
        _tabla(unidades(crudo, id_estado)),
        "## Repeticiones",
        _tabla(repeticiones(crudo, id_estado)),
        f"## Con valores, años anteriores a {cerrado}",
        "### Filas sin cosecha",
        _tabla(filas_sin_cosecha(crudo, config)),
        f"### Precios entre 0 y {config['precio_minimo_valido']} pesos por tonelada",
        _tabla(precios_invalidos(crudo, config)),
        f"### {CULTIVO_ALFALFA} en {config['estado']['nombre']}",
        _diccionario(alfalfa(crudo, config)),
        "## Precipitación",
        _diccionario(resumen_precipitacion(carpeta)),
        "## Huellas SHA-256",
        _diccionario(huellas(carpeta)),
    ]
    return "\n\n".join(partes)


def main():
    config = leer_config()
    crudo = leer_cierres(config["anios"])
    print(construir_reporte(crudo, config))


if __name__ == "__main__":
    main()
