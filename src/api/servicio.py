"""Lógica de la API v0: estima con la línea base "repetir el último año".

No usa FastAPI ni ningún modelo entrenado. Los datos del año que se estima y de los
siguientes se descartan al leer, antes de calcular nada.
"""

import difflib
import unicodedata
from dataclasses import dataclass

import pandas as pd

from src.data.carga import CARPETA_INTERMEDIOS, leer_config
from src.features.historial import (
    COMBINACION,
    datos_anteriores,
    resumir_historial,
)
from src.features.tabla_modelado import elegir_alcance

RUTA_DATOS = CARPETA_INTERMEDIOS / "cierre_hidalgo.csv"

FUENTE = "línea base: repetir el último año"
INGRESO_LEYENDA = "no es ganancia: no incluye costos"
INDICE_NOTA = "no disponible en la v0"
SIN_PERDIDAS = "sin pérdidas registradas"


class FueraDeAlcance(LookupError):
    """El municipio o el cultivo no está en los datos del proyecto."""


class FaltaCiclo(ValueError):
    """El cultivo tiene datos en los dos ciclos y no se dijo cuál."""


@dataclass(frozen=True)
class Datos:
    """Lo que la API necesita, ya calculado. Se prepara una vez, al arrancar."""

    anio_estimado: int
    ultimo_anio: int
    cultivos: list
    municipios: list
    estimaciones: pd.DataFrame  # una fila por municipio, ciclo, modalidad y cultivo


# --- Preparar los datos ---


def cargar_datos(ruta=RUTA_DATOS, config=None):
    """Lee la tabla limpia. Si no existe, explica cómo crearla."""
    if not ruta.exists():
        raise FileNotFoundError(
            f"No existe {ruta}. Para crearlo, ejecuta desde la raíz del proyecto: "
            "python -m src.data.limpieza"
        )
    return preparar(pd.read_csv(ruta), config or leer_config())


def preparar(limpio, config):
    """Calcula los catálogos y las estimaciones, solo con años anteriores."""
    anio = config["anio_a_estimar"]
    cerrado = min(config["division_temporal"]["prueba"])
    if anio > cerrado:
        raise ValueError(
            f"No se puede estimar {anio}: usaría datos de {cerrado}, que es la prueba "
            "final y sigue cerrada. Revisa anio_a_estimar en configs/proyecto.yaml."
        )
    alcance = elegir_alcance(limpio[limpio["Anio"] < anio], config)
    return Datos(
        anio_estimado=anio,
        ultimo_anio=int(alcance["Anio"].max()),
        cultivos=crear_catalogo(
            alcance,
            {"Idcultivo": "clave", "Nomcultivo": "nombre", "es_perenne": "es_perenne"},
        ),
        municipios=crear_catalogo(
            alcance,
            {
                "Idmunicipio": "clave",
                "Nommunicipio": "nombre",
                "en_mezquital": "en_valle_mezquital",
            },
        ),
        estimaciones=repetir_ultimo_anio(alcance, anio, config),
    )


def crear_catalogo(alcance, columnas):
    """Elementos únicos, con las columnas pedidas y en orden alfabético."""
    unicos = alcance[list(columnas)].rename(columns=columnas).drop_duplicates("clave")
    return sorted(unicos.to_dict("records"), key=lambda e: normalizar(e["nombre"]))


def repetir_ultimo_anio(alcance, anio, config):
    """Una fila por combinación con su último rendimiento y su último precio.

    Cada valor viene con el año del que sale. El riesgo, los años de historial y los
    avisos de historial son los mismos que usa el comparador.
    """
    historial = resumir_historial(alcance, anio, config).set_index(COMBINACION)
    tabla = historial[
        ["municipio", "ciclo", "modalidad", "cultivo", "es_perenne"]
        + ["riesgo", "anios_historial", "aviso"]
    ]
    previo = datos_anteriores(alcance, anio, config)
    for medida, columna in {
        "rendimiento": "Rendimiento",
        "precio": "Preciomediorural",
    }.items():
        # `previo` está ordenado por año: el último con valor es el más reciente.
        ultimo = previo.dropna(subset=[columna]).groupby(COMBINACION).tail(1)
        ultimo = ultimo.set_index(COMBINACION)
        tabla = tabla.assign(
            **{medida: ultimo[columna], f"anio_{medida}": ultimo["Anio"]}
        )
    tabla["ingreso"] = tabla["rendimiento"] * tabla["precio"]
    return tabla.reset_index()


# --- Responder ---


def predecir(datos, municipio, cultivo, modalidad, ciclo=None):
    """Estimación de un cultivo en un municipio y una modalidad."""
    lugar = buscar(datos.municipios, municipio, "el municipio")
    planta = buscar(datos.cultivos, cultivo, "el cultivo")
    tabla = datos.estimaciones
    filas = tabla[
        (tabla["Idmunicipio"] == lugar["clave"])
        & (tabla["Idcultivo"] == planta["clave"])
        & (tabla["modalidad"] == modalidad)
    ]
    if ciclo and not planta["es_perenne"]:
        filas = filas[filas["ciclo"] == ciclo]
    if len(filas) > 1:
        raise FaltaCiclo(
            f"{planta['nombre']} tiene datos en {' y '.join(sorted(filas['ciclo']))}: "
            "indica el ciclo."
        )

    if filas.empty:
        respuesta = responder_sin_registros(datos, lugar, planta, modalidad, ciclo)
    else:
        respuesta = responder(filas.iloc[0], datos)
    if ciclo and planta["es_perenne"]:
        respuesta["avisos"].append("El ciclo no se usó: el cultivo es perenne")
    return respuesta


def rankear(datos, municipio, modalidad):
    """Cultivos de ciclo, de mayor a menor ingreso por hectárea, y perennes aparte.

    La alfalfa verde no compite: dura varios años y no se decide cada ciclo.
    """
    lugar = buscar(datos.municipios, municipio, "el municipio")
    tabla = datos.estimaciones
    filas = tabla[
        (tabla["Idmunicipio"] == lugar["clave"]) & (tabla["modalidad"] == modalidad)
    ].sort_values(["ingreso", "cultivo", "ciclo"], ascending=[False, True, True])

    de_ciclo = filas[~filas["es_perenne"]]
    perennes = filas[filas["es_perenne"]]

    cultivos = []
    for puesto, (_, fila) in enumerate(de_ciclo.iterrows(), start=1):
        respuesta = responder(fila, datos)
        # Sin ingreso no hay con qué ordenar: queda al final y sin posición.
        con_ingreso = respuesta["ingreso_por_ha"] is not None
        cultivos.append({"posicion": puesto if con_ingreso else None, **respuesta})
    avisos = []
    if not cultivos:
        avisos.append(
            f"Sin dato: no hay cultivos de ciclo registrados en {lugar['nombre']} "
            f"({modalidad}) hasta {datos.ultimo_anio}"
        )
    return {
        "municipio": lugar["nombre"],
        "modalidad": modalidad,
        "anio_estimado": datos.anio_estimado,
        "avisos": avisos,
        "cultivos": cultivos,
        "perennes": [responder(fila, datos) for _, fila in perennes.iterrows()],
    }


def responder(fila, datos, avisos=None):
    """Convierte una estimación en la respuesta de la API."""
    riesgo = vacio_a_none(fila["riesgo"])
    if avisos is None:
        avisos = escribir_avisos(fila, riesgo, datos.anio_estimado - 1)
    return {
        "municipio": fila["municipio"],
        "cultivo": fila["cultivo"],
        "ciclo": fila["ciclo"],
        "modalidad": fila["modalidad"],
        "anio_estimado": datos.anio_estimado,
        "rendimiento_esperado": vacio_a_none(fila["rendimiento"]),
        "anio_rendimiento": vacio_a_none(fila["anio_rendimiento"], int),
        "precio_esperado": vacio_a_none(fila["precio"]),
        "anio_precio": vacio_a_none(fila["anio_precio"], int),
        "ingreso_por_ha": vacio_a_none(fila["ingreso"]),
        "ingreso_leyenda": INGRESO_LEYENDA,
        "riesgo_historico": riesgo,
        "riesgo_leyenda": describir_riesgo(riesgo),
        "anios_historial": int(fila["anios_historial"]),
        "avisos": avisos,
        "fuente": FUENTE,
        "indice": None,
        "componentes": None,
        "indice_nota": INDICE_NOTA,
    }


def responder_sin_registros(datos, lugar, planta, modalidad, ciclo):
    """Respuesta de una combinación que nunca se registró: todo vacío y un aviso."""
    ciclo = "Perennes" if planta["es_perenne"] else ciclo
    vacias = ["rendimiento", "anio_rendimiento", "precio", "anio_precio"]
    fila = {
        **dict.fromkeys([*vacias, "ingreso", "riesgo"]),
        "municipio": lugar["nombre"],
        "cultivo": planta["nombre"],
        "ciclo": ciclo,
        "modalidad": modalidad,
        "anios_historial": 0,
    }
    detalle = f"{modalidad}, {ciclo}" if ciclo else modalidad
    aviso = (
        f"Sin dato: no hay registros de {planta['nombre']} en {lugar['nombre']} "
        f"({detalle}) hasta {datos.ultimo_anio}"
    )
    return responder(fila, datos, avisos=[aviso])


# --- Textos ---


def escribir_avisos(fila, riesgo, anio_anterior):
    """Lo que hay que saber antes de usar la estimación, del más al menos importante."""
    avisos = []
    del_rendimiento, del_precio = fila["anio_rendimiento"], fila["anio_precio"]
    if pd.isna(del_rendimiento):
        avisos.append("Sin dato: no hay ninguna cosecha registrada")
    elif del_rendimiento != anio_anterior:
        cuales = (
            "Rendimiento y precio" if del_precio == del_rendimiento else "Rendimiento"
        )
        avisos.append(
            f"{cuales} de {int(del_rendimiento)}: "
            f"no hay cosecha registrada en {anio_anterior}"
        )
    if pd.notna(del_rendimiento) and pd.isna(del_precio):
        avisos.append("Sin dato de precio: no hay ningún precio válido")
    elif pd.notna(del_precio) and del_precio != del_rendimiento:
        avisos.append(
            f"Precio de {int(del_precio)}: no hay un precio válido en "
            f"{int(del_rendimiento)}"
        )

    avisos += [texto for texto in fila["aviso"].split("; ") if texto]
    if riesgo == 0:
        avisos.append(
            f'Riesgo de 0 %: significa "{SIN_PERDIDAS}" en los años con registro, '
            "no que no haya riesgo"
        )
    if fila["es_perenne"]:
        avisos.append(
            "Es perenne: dura varios años en el terreno, no se decide cada ciclo"
        )
    return avisos


def describir_riesgo(riesgo):
    if riesgo is None:
        return "sin dato"
    if riesgo == 0:
        return SIN_PERDIDAS
    # "0.0 %" se confundiría con "sin pérdidas registradas".
    cuanto = f"{100 * riesgo:.1f} %" if riesgo >= 0.001 else "menos de 0.1 %"
    return f"se perdió {cuanto} de la superficie sembrada"


# --- Apoyo ---


def buscar(catalogo, valor, que_es):
    """Encuentra un municipio o cultivo por clave o por nombre, sin importar acentos."""
    texto = normalizar(str(valor))
    for elemento in catalogo:
        if texto in (str(elemento["clave"]), normalizar(elemento["nombre"])):
            return elemento
    nombres = {normalizar(e["nombre"]): e["nombre"] for e in catalogo}
    parecidos = [nombres[n] for n in difflib.get_close_matches(texto, nombres, n=3)]
    sugerencia = f" ¿Quisiste decir {' o '.join(parecidos)}?" if parecidos else ""
    raise FueraDeAlcance(
        f"No existe {que_es} '{valor}' en el alcance del proyecto.{sugerencia}"
    )


def normalizar(texto):
    """ " Maíz Grano " -> "maiz grano"."""
    sin_acentos = unicodedata.normalize("NFKD", texto.strip().casefold())
    return "".join(c for c in sin_acentos if not unicodedata.combining(c))


def vacio_a_none(valor, tipo=float):
    """Los vacíos de pandas no existen en JSON: pasan a null."""
    return None if pd.isna(valor) else tipo(valor)
