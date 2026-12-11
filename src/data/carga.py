"""Lectura de la configuración y de los CSV originales.

Este módulo solo lee: nunca escribe en data/raw/.
"""

from pathlib import Path

import pandas as pd
import yaml

RAIZ = Path(__file__).resolve().parents[2]
CARPETA_CRUDOS = RAIZ / "data" / "raw"
CARPETA_INTERMEDIOS = RAIZ / "data" / "interim"
RUTA_CONFIG = RAIZ / "configs" / "proyecto.yaml"


def leer_config(ruta=RUTA_CONFIG):
    """Devuelve la configuración del proyecto como diccionario."""
    with open(ruta, encoding="utf-8") as archivo:
        return yaml.safe_load(archivo)


def leer_cierre(anio, carpeta=CARPETA_CRUDOS):
    """Lee el cierre agrícola de un año.

    - encoding="latin-1": los archivos no son UTF-8; sin esto fallan los acentos.
    - thousands=",": convierte "1,172.00" en el número 1172.0.
    """
    ruta = Path(carpeta) / f"Cierre_agricola_mun_{anio}.csv"
    return pd.read_csv(ruta, encoding="latin-1", thousands=",")


def leer_cierres(anios, carpeta=CARPETA_CRUDOS):
    """Lee varios años y los une en una sola tabla."""
    return pd.concat([leer_cierre(anio, carpeta) for anio in anios], ignore_index=True)
