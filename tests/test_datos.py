"""Pruebas de lectura y limpieza del cierre agrícola."""

import hashlib

import pandas as pd
import pytest

from src.data.carga import CARPETA_CRUDOS
from src.data.limpieza import CLAVE, SUMABLES, agrupar_cierre, limpiar_cierre
from tests.ayudas import fila

# Huellas registradas en docs/FASE_1_PREPARACION_ENTORNO.md.
HUELLAS = {
    "Cierre_agricola_mun_2021.csv": "1f03b2f405c18ea00b63766f9732c7ed2f944b589e815ba6492c723e9b2cb65b",
    "Cierre_agricola_mun_2022.csv": "745f5189592446aa4348ffeba2780fd858f7071aef8dfd338414abbf2bc46162",
    "Cierre_agricola_mun_2023.csv": "30b3e90714d646821a6320645681b18e8e8fdbba8b88f59d4b5904b23acf4bf6",
    "Cierre_agricola_mun_2024.csv": "cffa7d638d74b4fc18966154c411ff207530d8be962abc9e311d2b08f3ffbb11",
    "Cierre_agricola_mun_2025.csv": "1f72e2b0cde3aeb1cac40c205054ce662d65c5f4655831b997bf66c626650243",
    "PRECIPITACION_HORA.csv": "747b9793e7bdfec871e986e3292b05b75b6c06096c924e55d73c298ea0d3b542",
}


# --- Datos originales ---


@pytest.mark.parametrize("nombre", HUELLAS)
def test_los_csv_originales_no_cambiaron(nombre):
    contenido = (CARPETA_CRUDOS / nombre).read_bytes()
    assert hashlib.sha256(contenido).hexdigest() == HUELLAS[nombre]


def test_lectura_respeta_acentos_y_numeros(crudo):
    assert "Otoño-Invierno" in set(crudo["Nomcicloproductivo"])
    assert all(pd.api.types.is_numeric_dtype(crudo[c]) for c in SUMABLES)


# --- Agrupación ---


def test_agrupar_suma_y_recalcula_con_los_totales():
    # Mismo municipio en dos DDR: 10 ha con 10 t/ha y 90 ha con 1 t/ha.
    df = pd.DataFrame(
        [
            fila(),
            fila(
                Idddr=64,
                Sembrada=100.0,
                Cosechada=90.0,
                Siniestrada=10.0,
                Volumenproduccion=90.0,
                Valorproduccion=260_000.0,
            ),
        ]
    )
    resultado = agrupar_cierre(df)
    assert len(resultado) == 1
    unica = resultado.iloc[0]
    assert unica["Sembrada"] == 110
    assert unica["Siniestrada"] == 10
    assert unica["Rendimiento"] == pytest.approx(190 / 100)  # no (10 + 1) / 2
    assert unica["Preciomediorural"] == pytest.approx(760_000 / 190)


def test_agrupar_no_mezcla_unidades():
    df = pd.DataFrame([fila(), fila(Idunidadmedida=200205, Nomunidad="Manojo")])
    assert len(agrupar_cierre(df)) == 2


def test_agrupar_une_municipio_que_cambio_de_nombre():
    df = pd.DataFrame(
        [fila(Anio=2021, Nommunicipio="Viejo"), fila(Anio=2022, Nommunicipio="Nuevo")]
    )
    assert agrupar_cierre(df)["Nommunicipio"].tolist() == ["Nuevo", "Nuevo"]


# --- Casos especiales ---


def test_sin_cosecha_se_conserva_con_rendimiento_vacio(config):
    df = pd.DataFrame(
        [
            fila(
                Cosechada=0.0,
                Siniestrada=10.0,
                Volumenproduccion=0.0,
                Valorproduccion=0.0,
            )
        ]
    )
    unica = limpiar_cierre(df, config).iloc[0]
    assert not unica["con_cosecha"]
    assert pd.isna(unica["Rendimiento"]) and pd.isna(unica["Preciomediorural"])
    assert unica["Siniestrada"] == 10  # sigue contando para el riesgo


def test_precio_imposible_queda_vacio_pero_conserva_rendimiento(config):
    unica = limpiar_cierre(pd.DataFrame([fila(Valorproduccion=55.0)]), config).iloc[0]
    assert unica["precio_invalido"]
    assert pd.isna(unica["Preciomediorural"])
    assert unica["Rendimiento"] == 10


# --- Resultado con los datos reales ---


def test_una_fila_por_clave(limpio):
    assert not limpio.duplicated(CLAVE).any()


def test_la_limpieza_conserva_los_totales(crudo, limpio, config):
    original = crudo[crudo["Idestado"] == config["estado"]["id"]]
    antes = original.groupby("Anio")[SUMABLES].sum()
    despues = limpio.groupby("Anio")[SUMABLES].sum()
    pd.testing.assert_frame_equal(antes, despues)


def test_rendimiento_vacio_solo_si_no_hubo_cosecha(limpio):
    assert (limpio["Rendimiento"].isna() == ~limpio["con_cosecha"]).all()


def test_lista_del_mezquital_coincide_con_los_datos(limpio, config):
    en_datos = limpio[limpio["en_mezquital"]]
    nombres = dict(zip(en_datos["Idmunicipio"], en_datos["Nommunicipio"], strict=True))
    assert nombres == config["valle_mezquital"]
