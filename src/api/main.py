"""API v0 de AgroYield: la aplicación y sus rutas.

Uso, desde la raíz del proyecto:  python -m uvicorn src.api.main:app --reload
Después, abrir http://127.0.0.1:8000/docs
"""

from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Query, Request
from fastapi.responses import JSONResponse

from src.api import esquemas, servicio

DESCRIPCION = """
Ayuda a responder **qué cultivo conviene considerar** en un municipio de Hidalgo. Es un
apoyo para decidir, no una orden de qué sembrar.

**Cómo estima:** repite el último año con cosecha, para el rendimiento y para el precio.
Es la línea base del sistema: al compararlos en 2024, no se aceptó ningún modelo.

**Límites**
- El ingreso por hectárea **no es ganancia**: no hay datos de costos.
- Los precios son pesos del año del dato, sin ajustar por inflación.
- Los datos son del cierre agrícola del SIAP, por municipio y no por parcela.
- El historial es corto, y 2021 solo publicó una parte de los cultivos.
- Algunos rendimientos parecen asignados por zona y no medidos en cada municipio.
- No se usa lluvia: no hay un histórico disponible.
- La lista de municipios del Valle del Mezquital es provisional.
"""

NO_ENCONTRADO = {
    404: {"model": esquemas.Error, "description": "Fuera del alcance del proyecto"}
}

rutas = APIRouter()


def obtener_datos(request: Request):
    return request.app.state.datos


DatosListos = Annotated[servicio.Datos, Depends(obtener_datos)]


@rutas.get(
    "/salud", response_model=esquemas.Salud, summary="¿La API está viva?", tags=["API"]
)
def salud(datos: DatosListos):
    """Confirma que la API responde y qué años usa."""
    return {
        "estado": "ok",
        "version": "v0",
        "anio_estimado": datos.anio_estimado,
        "ultimo_anio_de_datos": datos.ultimo_anio,
    }


@rutas.get(
    "/cultivos",
    response_model=list[esquemas.Cultivo],
    summary="Cultivos disponibles",
    tags=["Catálogos"],
)
def cultivos(datos: DatosListos):
    """Cultivos de ciclo medidos en toneladas, más la alfalfa verde."""
    return datos.cultivos


@rutas.get(
    "/municipios",
    response_model=list[esquemas.Municipio],
    summary="Municipios de Hidalgo",
    tags=["Catálogos"],
)
def municipios(datos: DatosListos):
    """Marca los del Valle del Mezquital. Esa lista es provisional."""
    return datos.municipios


@rutas.post(
    "/predict",
    response_model=esquemas.Prediccion,
    responses=NO_ENCONTRADO,
    summary="Estimar un cultivo en un municipio",
    tags=["Estimaciones"],
)
def predict(pedido: esquemas.Pedido, datos: DatosListos):
    """Rendimiento, precio, ingreso por hectárea y riesgo histórico, con sus avisos.

    Si falta el año anterior, usa el más reciente con cosecha y avisa de qué año es.
    """
    return servicio.predecir(
        datos, pedido.municipio, pedido.cultivo, pedido.modalidad, pedido.ciclo
    )


@rutas.get(
    "/ranking",
    response_model=esquemas.Ranking,
    responses=NO_ENCONTRADO,
    summary="Comparar los cultivos de un municipio",
    tags=["Estimaciones"],
)
def ranking(
    datos: DatosListos,
    municipio: Annotated[
        esquemas.Nombre,
        Query(description="Nombre o clave del municipio.", examples=["Ixmiquilpan"]),
    ],
    modalidad: Annotated[
        esquemas.Modalidad, Query(description="Riego y temporal nunca se mezclan.")
    ],
):
    """Ordena los cultivos de ciclo por ingreso por hectárea, que **no es ganancia**.

    La alfalfa verde va aparte, en `perennes`: dura varios años y no compite con ellos.
    """
    return servicio.rankear(datos, municipio, modalidad)


def responder_404(request: Request, error: servicio.FueraDeAlcance):
    return JSONResponse(status_code=404, content={"detail": str(error)})


def responder_falta_ciclo(request: Request, error: servicio.FaltaCiclo):
    # Mismo formato que los demás errores 422 de FastAPI.
    detalle = {"type": "falta_ciclo", "loc": ["body", "ciclo"], "msg": str(error)}
    return JSONResponse(status_code=422, content={"detail": [detalle]})


def crear_app(cargar=servicio.cargar_datos):
    """Crea la API. `cargar` se ejecuta una sola vez, al arrancar."""

    @asynccontextmanager
    async def al_arrancar(app):
        app.state.datos = cargar()
        yield

    app = FastAPI(
        title="AgroYield API",
        version="0.1.0",
        description=DESCRIPCION,
        lifespan=al_arrancar,
    )
    app.include_router(rutas)
    app.add_exception_handler(servicio.FueraDeAlcance, responder_404)
    app.add_exception_handler(servicio.FaltaCiclo, responder_falta_ciclo)
    return app


app = crear_app()
