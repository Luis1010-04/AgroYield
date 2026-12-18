"""Pruebas de la API v0: respuestas, errores, avisos y que 2025 siga cerrado."""

import copy

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from src.api import servicio
from src.api.main import crear_app
from src.data.limpieza import limpiar_cierre
from src.features.tabla_modelado import construir_tabla
from tests.ayudas import adulterar, fila

CAMPOS_PREDICT = {
    "municipio",
    "cultivo",
    "ciclo",
    "modalidad",
    "anio_estimado",
    "rendimiento_esperado",
    "anio_rendimiento",
    "precio_esperado",
    "anio_precio",
    "ingreso_por_ha",
    "ingreso_leyenda",
    "riesgo_historico",
    "riesgo_leyenda",
    "anios_historial",
    "avisos",
    "fuente",
    "indice",
    "componentes",
    "indice_nota",
}
MAIZ = {
    "municipio": "Ixmiquilpan",
    "cultivo": "Maíz grano",
    "modalidad": "Riego",
    "ciclo": "Primavera-Verano",
}
ALFALFA = {
    "Idciclo": 3,
    "Nomcicloproductivo": "Perennes",
    "Idcultivo": 5,
    "Nomcultivo": "Alfalfa verde",
}


def abrir(limpio, config):
    """Cliente de pruebas con datos en memoria: no necesita el CSV ni un servidor."""
    return TestClient(crear_app(lambda: servicio.preparar(limpio, config)))


def preparar_filas(filas, config):
    return servicio.preparar(limpiar_cierre(pd.DataFrame(filas), config), config)


def predecir_filas(filas, config, **cambios):
    """Estima el maíz de riego de Actopan con unas filas de ejemplo."""
    pedido = {"municipio": "Actopan", "cultivo": "Maíz grano", "modalidad": "Riego"}
    return servicio.predecir(preparar_filas(filas, config), **{**pedido, **cambios})


def sin_cosecha(**cambios):
    perdida = {
        "Cosechada": 0.0,
        "Siniestrada": 10.0,
        "Volumenproduccion": 0.0,
        "Valorproduccion": 0.0,
    }
    return fila(**{**perdida, **cambios})


@pytest.fixture(scope="module")
def datos(limpio, config):
    return servicio.preparar(limpio, config)


@pytest.fixture(scope="module")
def cliente(limpio, config):
    with abrir(limpio, config) as abierto:
        yield abierto


# --- Cada endpoint responde con el esquema esperado ---


def test_salud_dice_que_anios_usa(cliente):
    respuesta = cliente.get("/salud")
    assert respuesta.status_code == 200
    assert respuesta.json() == {
        "estado": "ok",
        "version": "v0",
        "anio_estimado": 2025,
        "ultimo_anio_de_datos": 2024,
    }


def test_cultivos_son_los_del_alcance(cliente):
    cultivos = cliente.get("/cultivos").json()
    assert all(set(c) == {"clave", "nombre", "es_perenne"} for c in cultivos)
    nombres = [c["nombre"] for c in cultivos]
    assert len(nombres) == len(set(nombres)) == 43
    assert "Maíz grano" in nombres
    # La alfalfa verde es el único perenne del alcance.
    assert [c["nombre"] for c in cultivos if c["es_perenne"]] == ["Alfalfa verde"]


def test_municipios_marcan_el_mezquital(cliente, config):
    municipios = cliente.get("/municipios").json()
    assert all(set(m) == {"clave", "nombre", "en_valle_mezquital"} for m in municipios)
    assert len(municipios) == 84
    marcados = {m["clave"] for m in municipios if m["en_valle_mezquital"]}
    assert marcados == set(config["valle_mezquital"])


def test_predict_devuelve_el_json_del_documento(cliente):
    respuesta = cliente.post("/predict", json=MAIZ)
    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert set(cuerpo) == CAMPOS_PREDICT
    assert {c: cuerpo[c] for c in MAIZ} == MAIZ
    assert cuerpo["anio_estimado"] == 2025
    assert cuerpo["fuente"] == "línea base: repetir el último año"
    assert cuerpo["ingreso_leyenda"] == "no es ganancia: no incluye costos"
    assert cuerpo["indice"] is None and cuerpo["componentes"] is None
    assert cuerpo["indice_nota"] == "no disponible en la v0"


def test_predict_acepta_clave_o_nombre_sin_acentos(cliente):
    municipios = {m["nombre"]: m["clave"] for m in cliente.get("/municipios").json()}
    cultivos = {c["nombre"]: c["clave"] for c in cliente.get("/cultivos").json()}
    original = cliente.post("/predict", json=MAIZ).json()
    con_claves = {
        "municipio": municipios["Ixmiquilpan"],
        "cultivo": cultivos["Maíz grano"],
    }
    sin_acentos = {"municipio": " ixmiquilpan ", "cultivo": "MAIZ GRANO"}
    for cambios in [con_claves, sin_acentos]:
        assert cliente.post("/predict", json={**MAIZ, **cambios}).json() == original


def test_ranking_ordena_por_ingreso_y_coincide_con_predict(cliente):
    lugar = {"municipio": "Ixmiquilpan", "modalidad": "Riego"}
    cuerpo = cliente.get("/ranking", params=lugar).json()
    assert set(cuerpo) == {
        "municipio",
        "modalidad",
        "anio_estimado",
        "avisos",
        "cultivos",
        "perennes",
    }
    cultivos = cuerpo["cultivos"]
    ingresos = [c["ingreso_por_ha"] for c in cultivos]
    assert len(cultivos) > 5 and ingresos == sorted(ingresos, reverse=True)
    assert [c["posicion"] for c in cultivos] == list(range(1, len(cultivos) + 1))
    for puesto in cultivos:
        assert set(puesto) == CAMPOS_PREDICT | {"posicion"}
        del puesto["posicion"]
        pedido = {**lugar, "cultivo": puesto["cultivo"], "ciclo": puesto["ciclo"]}
        assert cliente.post("/predict", json=pedido).json() == puesto


def test_la_alfalfa_va_aparte_y_no_ocupa_un_lugar_del_ranking(cliente):
    lugar = {"municipio": "Ixmiquilpan", "modalidad": "Riego"}
    cuerpo = cliente.get("/ranking", params=lugar).json()
    assert "Perennes" not in {c["ciclo"] for c in cuerpo["cultivos"]}
    assert [c["cultivo"] for c in cuerpo["perennes"]] == ["Alfalfa verde"]

    # Mismo resultado y mismos avisos que en /predict, sin posición.
    alfalfa = cuerpo["perennes"][0]
    assert set(alfalfa) == CAMPOS_PREDICT
    assert any("perenne" in aviso for aviso in alfalfa["avisos"])
    pedido = {**lugar, "cultivo": "Alfalfa verde"}
    assert cliente.post("/predict", json=pedido).json() == alfalfa


def test_ningun_municipio_mezcla_la_alfalfa_con_los_de_ciclo(datos):
    con_alfalfa = 0
    for municipio in datos.municipios:
        for modalidad in ["Riego", "Temporal"]:
            resultado = servicio.rankear(datos, municipio["clave"], modalidad)
            de_ciclo = {c["cultivo"] for c in resultado["cultivos"]}
            perennes = [c["cultivo"] for c in resultado["perennes"]]
            assert "Alfalfa verde" not in de_ciclo
            assert perennes in ([], ["Alfalfa verde"])
            con_alfalfa += len(perennes)
    assert con_alfalfa == 43  # los municipios con alfalfa verde, todos de riego


def test_ranking_no_mezcla_riego_y_temporal(cliente):
    for modalidad in ["Riego", "Temporal"]:
        lugar = {"municipio": "Actopan", "modalidad": modalidad}
        cultivos = cliente.get("/ranking", params=lugar).json()["cultivos"]
        assert {c["modalidad"] for c in cultivos} == {modalidad}


def test_swagger_se_genera_en_espanol(cliente):
    assert cliente.get("/docs").status_code == 200
    esquema = cliente.get("/openapi.json").json()
    assert set(esquema["paths"]) == {
        "/salud",
        "/cultivos",
        "/municipios",
        "/predict",
        "/ranking",
    }
    campos = esquema["components"]["schemas"]["Prediccion"]["properties"]
    assert all(campo.get("description") for campo in campos.values())


# --- Errores ---


@pytest.mark.parametrize(
    "cambios, buscado",
    [
        ({"municipio": "Guadalajara"}, "Guadalajara"),
        ({"municipio": 999}, "999"),
        ({"cultivo": "Aguacate"}, "Aguacate"),  # perenne fuera del alcance
        ({"cultivo": "Maiz gran"}, "Maíz grano"),  # sugiere el parecido
    ],
)
def test_fuera_del_alcance_da_404_con_mensaje_claro(cliente, cambios, buscado):
    respuesta = cliente.post("/predict", json={**MAIZ, **cambios})
    assert respuesta.status_code == 404
    assert buscado in respuesta.json()["detail"]


def test_ranking_de_un_municipio_inexistente_da_404(cliente):
    lugar = {"municipio": "Guadalajara", "modalidad": "Riego"}
    assert cliente.get("/ranking", params=lugar).status_code == 404


@pytest.mark.parametrize(
    "cambios",
    [
        {"modalidad": "Invernadero"},
        {"ciclo": "Verano"},
        {"municipio": "  "},
        {"municipio": None},
        {"cultivo": 3.5},
    ],
)
def test_entrada_invalida_da_422(cliente, cambios):
    assert cliente.post("/predict", json={**MAIZ, **cambios}).status_code == 422


def test_falta_un_campo_da_422(cliente):
    assert cliente.post("/predict", json={"cultivo": "Frijol"}).status_code == 422
    assert cliente.get("/ranking", params={"municipio": 3}).status_code == 422


def test_si_hay_dos_ciclos_pide_el_ciclo(cliente, datos):
    claves = ["Idmunicipio", "Idcultivo", "modalidad"]
    ciclos = datos.estimaciones.groupby(claves)["ciclo"].nunique()
    municipio, cultivo, modalidad = ciclos[ciclos == 2].index[0]
    pedido = {
        "municipio": int(municipio),
        "cultivo": int(cultivo),
        "modalidad": modalidad,
    }
    respuesta = cliente.post("/predict", json=pedido)
    assert respuesta.status_code == 422
    error = respuesta.json()["detail"][0]
    assert error["loc"] == ["body", "ciclo"]
    assert "Otoño-Invierno" in error["msg"] and "Primavera-Verano" in error["msg"]
    con_ciclo = {**pedido, "ciclo": "Primavera-Verano"}
    assert cliente.post("/predict", json=con_ciclo).status_code == 200


# --- Repetir el último año ---


def test_con_el_anio_exacto_no_avisa(config):
    # 10 t/ha y 5,000 pesos hasta 2023; 20 t/ha y 4,000 pesos en 2024.
    filas = [fila(Anio=a) for a in [2021, 2022, 2023]]
    filas.append(fila(Anio=2024, Volumenproduccion=200.0, Valorproduccion=800_000.0))
    resultado = predecir_filas(filas, config)
    assert resultado["rendimiento_esperado"] == 20
    assert resultado["precio_esperado"] == 4_000
    assert resultado["ingreso_por_ha"] == 80_000
    assert resultado["anio_rendimiento"] == resultado["anio_precio"] == 2024
    assert resultado["anios_historial"] == 4
    assert not any("2023" in aviso for aviso in resultado["avisos"])


@pytest.mark.parametrize("hueco", [[], [sin_cosecha(Anio=2024)]])
def test_sin_cosecha_en_2024_usa_un_anio_mas_viejo_y_avisa(config, hueco):
    """Da igual que 2024 falte o que se haya perdido todo: el dato es de 2023."""
    filas = [fila(Anio=a) for a in [2021, 2022, 2023]] + hueco
    resultado = predecir_filas(filas, config)
    assert resultado["rendimiento_esperado"] == 10
    assert resultado["anio_rendimiento"] == resultado["anio_precio"] == 2023
    assert (
        "Rendimiento y precio de 2023: no hay cosecha registrada en 2024"
        in resultado["avisos"]
    )


def test_un_precio_invalido_usa_el_anterior_y_avisa(config):
    filas = [fila(Anio=a) for a in [2021, 2022, 2023]]
    filas.append(fila(Anio=2024, Volumenproduccion=200.0, Valorproduccion=100.0))
    resultado = predecir_filas(filas, config)
    assert (resultado["rendimiento_esperado"], resultado["anio_rendimiento"]) == (
        20,
        2024,
    )
    assert (resultado["precio_esperado"], resultado["anio_precio"]) == (5_000, 2023)
    assert "Precio de 2023: no hay un precio válido en 2024" in resultado["avisos"]


@pytest.mark.parametrize(
    "filas",
    [
        # Nunca se registró en ese lugar, pero el cultivo existe en otro.
        [
            fila(Anio=2024, Idmunicipio=5, Nommunicipio="Ajacuba"),
            fila(Idcultivo=2, Nomcultivo="Frijol"),
        ],
        # Se registró, pero nunca se cosechó.
        [sin_cosecha(Anio=2023), sin_cosecha(Anio=2024)],
    ],
)
def test_sin_dato_no_inventa_cifras(config, filas):
    resultado = predecir_filas(filas, config)
    for campo in ["rendimiento_esperado", "precio_esperado", "ingreso_por_ha"]:
        assert resultado[campo] is None
    assert any(aviso.startswith("Sin dato") for aviso in resultado["avisos"])


def test_sin_dato_llega_como_null_en_el_json(cliente):
    # La alfalfa verde solo tiene registros con riego.
    pedido = {
        "municipio": "Ixmiquilpan",
        "cultivo": "Alfalfa verde",
        "modalidad": "Temporal",
    }
    cuerpo = cliente.post("/predict", json=pedido).json()
    assert cuerpo["rendimiento_esperado"] is None and cuerpo["riesgo_historico"] is None
    assert cuerpo["riesgo_leyenda"] == "sin dato"
    assert cuerpo["anios_historial"] == 0
    assert cuerpo["avisos"][0].startswith("Sin dato")


# --- Riesgo, historial y perennes ---


def test_riesgo_es_siniestrada_entre_sembrada(config):
    filas = [fila(Anio=a) for a in [2021, 2022, 2023]]
    filas.append(fila(Anio=2024, Cosechada=6.0, Siniestrada=4.0))
    resultado = predecir_filas(filas, config)
    assert resultado["riesgo_historico"] == pytest.approx(4 / 40)
    assert "10.0 %" in resultado["riesgo_leyenda"]


def test_riesgo_cero_avisa_que_no_hay_perdidas_registradas(config):
    resultado = predecir_filas([fila(Anio=a) for a in range(2021, 2025)], config)
    assert resultado["riesgo_historico"] == 0
    assert resultado["riesgo_leyenda"] == "sin pérdidas registradas"
    assert any("sin pérdidas registradas" in aviso for aviso in resultado["avisos"])


def test_un_riesgo_muy_pequeno_no_se_muestra_como_cero(config):
    filas = [fila(Anio=2024, Sembrada=10_000.0, Cosechada=9_999.0, Siniestrada=1.0)]
    resultado = predecir_filas(filas, config)
    assert resultado["riesgo_historico"] == pytest.approx(0.0001)
    assert resultado["riesgo_leyenda"] == (
        "se perdió menos de 0.1 % de la superficie sembrada"
    )


def test_rendimiento_y_precio_pueden_venir_de_anios_distintos(config):
    # 2022: precio válido. 2023: precio imposible. 2024: sin registro.
    filas = [fila(Anio=2022), fila(Anio=2023, Valorproduccion=100.0)]
    resultado = predecir_filas(filas, config)
    assert (resultado["anio_rendimiento"], resultado["anio_precio"]) == (2023, 2022)
    assert resultado["avisos"][:2] == [
        "Rendimiento de 2023: no hay cosecha registrada en 2024",
        "Precio de 2022: no hay un precio válido en 2023",
    ]


def test_poco_historial_avisa(config):
    minimo = config["minimo_anios_historial"]
    for cuantos in [minimo - 1, minimo]:
        anios = range(2025 - cuantos, 2025)
        resultado = predecir_filas([fila(Anio=a) for a in anios], config)
        assert resultado["anios_historial"] == cuantos
        assert ("Poco historial" in resultado["avisos"]) == (cuantos < minimo)


def test_la_alfalfa_no_necesita_ciclo_y_avisa_que_es_perenne(config):
    filas = [fila(Anio=a, **ALFALFA) for a in range(2021, 2025)]
    sin_ciclo = predecir_filas(filas, config, cultivo="Alfalfa verde")
    assert sin_ciclo["ciclo"] == "Perennes"
    assert any("perenne" in aviso for aviso in sin_ciclo["avisos"])
    con_ciclo = predecir_filas(
        filas, config, cultivo="Alfalfa verde", ciclo="Primavera-Verano"
    )
    assert con_ciclo["rendimiento_esperado"] == sin_ciclo["rendimiento_esperado"]
    assert any("ciclo no se usó" in aviso for aviso in con_ciclo["avisos"])


def test_ranking_sin_cultivos_de_ciclo_avisa(config):
    # Con riego solo hay alfalfa; de temporal no hay nada.
    datos = preparar_filas([fila(Anio=2024, **ALFALFA)], config)
    for modalidad, perennes in [("Riego", ["Alfalfa verde"]), ("Temporal", [])]:
        resultado = servicio.rankear(datos, "Actopan", modalidad)
        assert resultado["cultivos"] == []
        assert [c["cultivo"] for c in resultado["perennes"]] == perennes
        assert resultado["avisos"][0].startswith("Sin dato: no hay cultivos de ciclo")


def test_ranking_deja_al_final_lo_que_no_tiene_ingreso(config):
    filas = [
        sin_cosecha(Anio=2024, Idcultivo=9, Nomcultivo="Acelga"),
        fila(Anio=2024),
        fila(Anio=2024, Idcultivo=2, Nomcultivo="Frijol", Valorproduccion=900_000.0),
    ]
    puestos = servicio.rankear(preparar_filas(filas, config), "Actopan", "Riego")
    assert [(p["cultivo"], p["posicion"]) for p in puestos["cultivos"]] == [
        ("Frijol", 1),
        ("Maíz grano", 2),
        ("Acelga", None),
    ]


# --- 2025 sigue cerrado ---


def todas_las_respuestas(cliente):
    """Catálogos y rankings completos: cubren todas las combinaciones con datos."""
    municipios = cliente.get("/municipios").json()
    respuestas = [cliente.get("/salud").json(), cliente.get("/cultivos").json()]
    respuestas.append(municipios)
    for municipio in municipios:
        for modalidad in ["Riego", "Temporal"]:
            lugar = {"municipio": municipio["clave"], "modalidad": modalidad}
            respuestas.append(cliente.get("/ranking", params=lugar).json())
    return respuestas


def test_ninguna_respuesta_usa_medidas_de_2025(cliente, limpio, config):
    originales = todas_las_respuestas(cliente)
    with abrir(adulterar(limpio, [2025]), config) as alterado:
        assert todas_las_respuestas(alterado) == originales
        assert alterado.post("/predict", json=MAIZ).json() == (
            cliente.post("/predict", json=MAIZ).json()
        )
    with abrir(limpio[limpio["Anio"] < 2025], config) as borrado:
        assert todas_las_respuestas(borrado) == originales
    # Control: alterar 2024 sí debe notarse.
    with abrir(adulterar(limpio, [2024]), config) as control:
        assert todas_las_respuestas(control) != originales


def test_no_se_puede_estimar_2026_mientras_2025_siga_cerrado(limpio, config):
    otra = copy.deepcopy(config)
    otra["anio_a_estimar"] = 2026
    with pytest.raises(ValueError, match="2025"):
        servicio.preparar(limpio, otra)


def test_coincide_con_la_tabla_de_modelado(datos, limpio, config):
    """Donde hay cosecha en 2024, la API da el valor anterior de la tabla."""
    tabla = construir_tabla(limpio, config)
    esperadas = tabla[tabla["anio_objetivo"] == config["anio_a_estimar"]]
    assert len(esperadas) > 800
    for fila_tabla in esperadas.itertuples():
        resultado = servicio.predecir(
            datos,
            fila_tabla.Idmunicipio,
            fila_tabla.Idcultivo,
            fila_tabla.modalidad,
            None if fila_tabla.es_perenne else fila_tabla.ciclo,
        )
        assert resultado["rendimiento_esperado"] == fila_tabla.rendimiento_anterior
        assert resultado["anio_rendimiento"] == 2024
        if pd.isna(fila_tabla.precio_anterior):
            assert resultado["anio_precio"] < 2024  # precio imposible en 2024
        else:
            assert resultado["precio_esperado"] == fila_tabla.precio_anterior
        assert resultado["anios_historial"] == fila_tabla.anios_historial


def test_la_respuesta_redondea_el_valor_de_la_tabla(cliente, limpio, config):
    tabla = construir_tabla(limpio, config)
    caso = tabla[
        (tabla["anio_objetivo"] == 2025)
        & (tabla["municipio"] == MAIZ["municipio"])
        & (tabla["cultivo"] == MAIZ["cultivo"])
        & (tabla["modalidad"] == MAIZ["modalidad"])
        & (tabla["ciclo"] == MAIZ["ciclo"])
    ].iloc[0]
    cuerpo = cliente.post("/predict", json=MAIZ).json()
    assert cuerpo["rendimiento_esperado"] == round(caso["rendimiento_anterior"], 2)
    assert cuerpo["precio_esperado"] == round(caso["precio_anterior"], 2)


# --- Arranque ---


def test_los_catalogos_no_traen_columnas_de_mas(datos):
    assert set(datos.municipios[0]) == {"clave", "nombre", "en_valle_mezquital"}
    assert set(datos.cultivos[0]) == {"clave", "nombre", "es_perenne"}


def test_lee_el_csv_de_la_limpieza(tmp_path, datos, limpio, config):
    ruta = tmp_path / "cierre_hidalgo.csv"
    limpio.to_csv(ruta, index=False, encoding="utf-8")
    leidos = servicio.cargar_datos(ruta, config)
    assert leidos.municipios == datos.municipios
    assert leidos.cultivos == datos.cultivos
    pd.testing.assert_frame_equal(leidos.estimaciones, datos.estimaciones)


def test_sin_el_csv_no_arranca_y_dice_como_crearlo(tmp_path, config):
    ruta = tmp_path / "cierre_hidalgo.csv"
    app = crear_app(lambda: servicio.cargar_datos(ruta, config))
    with pytest.raises(FileNotFoundError, match="python -m src.data.limpieza"):
        with TestClient(app):
            pass
