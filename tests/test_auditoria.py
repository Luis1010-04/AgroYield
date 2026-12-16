"""Pruebas de la auditoría: que cuente bien y que no mire las medidas del año cerrado."""

import copy
import hashlib

import numpy as np
import pandas as pd

from src.evaluation import auditoria
from tests.ayudas import fila

CONFIG = {
    "anios": [2021, 2022, 2023, 2024, 2025],
    "division_temporal": {
        "entrenamiento": [2022, 2023],
        "validacion": [2024],
        "prueba": [2025],
    },
    "precio_minimo_valido": 50,
    "estado": {"id": 13, "nombre": "Hidalgo"},
}


# Valores que cualquier comprobación notaría: sin cosecha, precio imposible y siniestro.
MEDIDAS_ALTERADAS = {
    "Sembrada": 999.0,
    "Cosechada": 0.0,
    "Siniestrada": 999.0,
    "Volumenproduccion": 999.0,
    "Valorproduccion": 999.0,
    "Rendimiento": 0.0,
    "Preciomediorural": 1.0,
}


def alterar_medidas(crudo, anio):
    """Cambia todas las medidas de un año. Los vacíos se quedan: sí se pueden contar."""
    copia = crudo.copy()
    del_anio = copia["Anio"] == anio
    for medida, valor in MEDIDAS_ALTERADAS.items():
        copia.loc[del_anio & copia[medida].notna(), medida] = valor
    return copia


def tabla(*filas):
    """Tabla de ejemplo con las columnas que usa la auditoría."""
    base = {"Rendimiento": 1.0, "Preciomediorural": 5000.0}
    return pd.DataFrame([{**base, **f} for f in filas])


# --- Conteos ---------------------------------------------------------------------------


def test_filas_por_anio_cuenta_filas_municipios_y_cultivos():
    crudo = tabla(
        fila(Anio=2022, Idmunicipio=1, Idcultivo=1),
        fila(Anio=2022, Idmunicipio=2, Idcultivo=1),
        fila(Anio=2022, Idmunicipio=2, Idcultivo=2),
        fila(Anio=2023, Idmunicipio=1, Idcultivo=1),
    )
    resultado = auditoria.filas_por_anio(crudo)
    assert resultado.loc[2022, "filas"] == 3
    assert resultado.loc[2022, "municipios"] == 2
    assert resultado.loc[2022, "cultivos"] == 2
    assert resultado.loc["Total", "filas"] == 4


def test_municipios_de_estados_distintos_no_se_mezclan():
    # La clave 1 existe en dos estados: son dos municipios distintos.
    crudo = tabla(
        fila(Anio=2022, Idestado=13, Idmunicipio=1),
        fila(Anio=2022, Idestado=14, Idmunicipio=1),
    )
    assert auditoria.filas_por_anio(crudo).loc[2022, "municipios"] == 2


def test_nulos_separa_nacional_y_estado():
    crudo = tabla(
        fila(Idestado=13, Idmunicipio=1, Rendimiento=np.nan, Preciomediorural=np.nan),
        fila(Idestado=14, Idmunicipio=2, Rendimiento=np.nan),
        fila(Idestado=14, Idmunicipio=3),
    )
    resultado = auditoria.nulos(crudo, 13)
    assert resultado.loc["Rendimiento", "nacional"] == 2
    assert resultado.loc["Rendimiento", "estado"] == 1
    assert resultado.loc["Preciomediorural", "nacional"] == 1


def test_repeticiones_cuenta_todas_las_filas_que_comparten_clave():
    crudo = tabla(
        fila(Idestado=14, Idmunicipio=1, Sembrada=1.0),
        fila(Idestado=14, Idmunicipio=1, Sembrada=2.0),
        fila(Idestado=13, Idmunicipio=2),
    )
    resultado = auditoria.repeticiones(crudo, 13)
    assert resultado.loc["nacional", "filas_con_clave_repetida"] == 2
    assert resultado.loc["nacional", "estados_con_clave_repetida"] == 1
    assert resultado.loc["estado", "filas_con_clave_repetida"] == 0
    assert resultado.loc["nacional", "filas_exactas"] == 0
    assert resultado.loc["estado", "estados_con_clave_repetida"] == 0
    # El mismo cálculo, con el estado que sí tiene repeticiones.
    con_repetidas = auditoria.repeticiones(crudo, 14)
    assert con_repetidas.loc["estado", "filas_con_clave_repetida"] == 2
    assert con_repetidas.loc["estado", "estados_con_clave_repetida"] == 1


def test_repeticiones_de_un_estado_que_si_las_tiene(crudo):
    durango = auditoria.repeticiones(crudo, 10).loc["estado"]
    assert durango["filas_con_clave_repetida"] == 218
    assert durango["estados_con_clave_repetida"] == 1


def test_unidades_cuenta_tipos_y_proporcion_en_tonelada():
    crudo = tabla(
        fila(Idunidadmedida=200201),
        fila(Idunidadmedida=200201, Idmunicipio=2),
        fila(Idunidadmedida=200203, Idmunicipio=3),
    )
    resultado = auditoria.unidades(crudo, 13)
    assert resultado.loc["nacional", "unidades"] == 2
    assert round(resultado.loc["nacional", "proporcion_tonelada"], 3) == 0.667


# --- El año cerrado ---------------------------------------------------------------------


def test_anio_cerrado_sale_de_la_division_temporal(config):
    assert auditoria.anio_cerrado(CONFIG) == 2025
    assert auditoria.anio_cerrado(config) == 2025


def test_agregar_2026_no_abre_2025():
    con_2026 = copy.deepcopy(CONFIG)
    con_2026["anios"].append(2026)
    crudo = tabla(fila(Anio=2024), fila(Anio=2025), fila(Anio=2026))
    assert auditoria.anio_cerrado(con_2026) == 2025
    assert auditoria.anios_abiertos(crudo, con_2026)["Anio"].tolist() == [2024]


def test_las_comprobaciones_con_valores_ignoran_el_anio_cerrado():
    crudo = tabla(
        # Todo esto es del año cerrado: nada debe contarse.
        fila(Anio=2025, Cosechada=0.0, Rendimiento=0.0, Preciomediorural=0.0),
        fila(Anio=2025, Idmunicipio=2, Preciomediorural=1.0),
        fila(Anio=2025, Idmunicipio=3, Nomcultivo="Alfalfa verde", Siniestrada=999.0),
        # Esto es de un año abierto.
        fila(
            Anio=2024,
            Idmunicipio=4,
            Cosechada=0.0,
            Rendimiento=0.0,
            Preciomediorural=0.0,
        ),
        fila(Anio=2024, Idmunicipio=5, Preciomediorural=1.0),
    )
    sin_cosecha = auditoria.filas_sin_cosecha(crudo, CONFIG)
    assert sin_cosecha.loc["nacional", "filas_sin_cosecha"] == 1
    assert sin_cosecha.loc["nacional", "con_precio_0"] == 1

    bajos = auditoria.precios_invalidos(crudo, CONFIG)
    assert list(bajos.index) == [2024]
    assert bajos.loc[2024, "nacional"] == 1

    assert auditoria.alfalfa(crudo, CONFIG)["siniestrada_total_anios_abiertos"] == 0


def test_alfalfa_cuenta_filas_de_todos_los_anios_pero_siniestros_de_los_abiertos():
    crudo = tabla(
        fila(Anio=2024, Idmunicipio=1, Nomcultivo="Alfalfa verde", Siniestrada=2.0),
        fila(Anio=2025, Idmunicipio=2, Nomcultivo="Alfalfa verde", Siniestrada=500.0),
        fila(Anio=2024, Idmunicipio=3, Nomcultivo="Maíz grano", Siniestrada=7.0),
    )
    resultado = auditoria.alfalfa(crudo, CONFIG)
    assert resultado["filas_todos_los_anios"] == 2
    assert resultado["municipios_todos_los_anios"] == 2
    assert resultado["siniestrada_total_anios_abiertos"] == 2.0


def test_el_reporte_no_muestra_medidas_del_anio_cerrado(tmp_path):
    crudo = tabla(
        fila(Anio=2024, Idmunicipio=1),
        fila(
            Anio=2025, Idmunicipio=2, Nomcultivo="Alfalfa verde", Siniestrada=987654.0
        ),
    )
    (tmp_path / "PRECIPITACION_HORA.csv").write_text(
        "estacionID,fecha,Precipitacion\nA,2025-06-02T00:00:00,0.0\n", encoding="utf-8"
    )
    reporte = auditoria.construir_reporte(crudo, CONFIG, carpeta=tmp_path)
    assert "987654" not in reporte
    assert "Año cerrado: 2025" in reporte


def test_alterar_todas_las_medidas_de_2025_no_cambia_el_reporte(crudo, config):
    original = auditoria.construir_reporte(crudo, config)
    assert auditoria.construir_reporte(alterar_medidas(crudo, 2025), config) == original
    # Control: con un año abierto, la misma alteración sí se nota.
    assert auditoria.construir_reporte(alterar_medidas(crudo, 2024), config) != original


# --- Archivos ----------------------------------------------------------------------------


def test_huella_sha256_coincide_y_no_modifica_el_archivo(tmp_path):
    ruta = tmp_path / "ejemplo.csv"
    contenido = b"Anio,Valor\n2022,1\n"
    ruta.write_bytes(contenido)
    assert auditoria.huella_sha256(ruta) == hashlib.sha256(contenido).hexdigest()
    assert ruta.read_bytes() == contenido


def test_huellas_lista_solo_csv_ordenados(tmp_path):
    (tmp_path / "b.csv").write_bytes(b"b")
    (tmp_path / "a.csv").write_bytes(b"a")
    (tmp_path / "nota.txt").write_bytes(b"x")
    assert list(auditoria.huellas(tmp_path)) == ["a.csv", "b.csv"]


# --- Las cifras que cita el documento de verdad ---------------------------------------------


def test_cifras_del_documento_de_verdad(crudo, config):
    id_estado = config["estado"]["id"]
    assert len(crudo) == 177_886
    assert auditoria.tamano_del_estado(crudo, id_estado) == {
        "filas": 6_062,
        "municipios": 84,
    }
    vacios = auditoria.nulos(crudo, id_estado)
    assert vacios.loc["Rendimiento", "nacional"] == 873
    assert vacios.loc["Rendimiento", "estado"] == 7
    repetidas = auditoria.repeticiones(crudo, id_estado)
    assert repetidas.loc["nacional", "filas_exactas"] == 0
    assert repetidas.loc["nacional", "filas_con_clave_repetida"] == 8_770
    assert repetidas.loc["nacional", "estados_con_clave_repetida"] == 17
    assert repetidas.loc["estado", "filas_con_clave_repetida"] == 0
    resultado_alfalfa = auditoria.alfalfa(crudo, config)
    assert resultado_alfalfa["filas_todos_los_anios"] == 215
    assert resultado_alfalfa["municipios_todos_los_anios"] == 43
    assert resultado_alfalfa["siniestrada_total_anios_abiertos"] == 0
    bajos = auditoria.precios_invalidos(crudo, config)
    assert bajos.loc[2024, "nacional"] == 158
    assert bajos.loc[2024, "estado"] == 2
    assert (
        auditoria.filas_sin_cosecha(crudo, config).loc["estado", "con_precio_0"] == 50
    )
