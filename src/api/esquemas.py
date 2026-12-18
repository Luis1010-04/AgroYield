"""Formato de lo que recibe y devuelve la API. Swagger muestra estos textos."""

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

# El SIAP publica el rendimiento y el precio con 2 decimales.
Redondeado = Annotated[float, AfterValidator(lambda valor: round(valor, 2))]
Proporcion = Annotated[float, AfterValidator(lambda valor: round(valor, 4))]

Modalidad = Literal["Riego", "Temporal"]
Ciclo = Literal["Otoño-Invierno", "Primavera-Verano"]
Clave = Annotated[int, Field(strict=True, ge=1)]
Nombre = Annotated[
    str, StringConstraints(strict=True, strip_whitespace=True, min_length=1)
]
ClaveONombre = Clave | Nombre


class Salud(BaseModel):
    estado: str = Field(description="`ok` si la API responde.", examples=["ok"])
    version: str = Field(description="Versión de la API.", examples=["v0"])
    anio_estimado: int = Field(description="Año que se estima.", examples=[2025])
    ultimo_anio_de_datos: int = Field(
        description="Último año cuyos datos se usan.", examples=[2024]
    )


class Cultivo(BaseModel):
    clave: int = Field(description="Clave del SIAP.", examples=[7490000])
    nombre: str = Field(examples=["Maíz grano"])
    es_perenne: bool = Field(
        description="Dura varios años en el terreno. Solo la alfalfa verde.",
        examples=[False],
    )


class Municipio(BaseModel):
    clave: int = Field(description="Clave del municipio.", examples=[30])
    nombre: str = Field(examples=["Ixmiquilpan"])
    en_valle_mezquital: bool = Field(
        description="Pertenece al Valle del Mezquital. La lista es provisional.",
        examples=[True],
    )


class Pedido(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "municipio": "Ixmiquilpan",
                    "cultivo": "Maíz grano",
                    "modalidad": "Riego",
                    "ciclo": "Primavera-Verano",
                }
            ]
        }
    )

    municipio: ClaveONombre = Field(
        description="Nombre o clave, según `GET /municipios`. No importan los acentos."
    )
    cultivo: ClaveONombre = Field(
        description="Nombre o clave, según `GET /cultivos`. No importan los acentos."
    )
    modalidad: Modalidad = Field(description="Riego y temporal nunca se mezclan.")
    ciclo: Ciclo | None = Field(
        default=None,
        description="Solo hace falta si el cultivo tiene datos en los dos ciclos. "
        "La alfalfa verde no lo necesita.",
    )


class Prediccion(BaseModel):
    municipio: str = Field(description="Municipio.", examples=["Ixmiquilpan"])
    cultivo: str = Field(description="Cultivo.", examples=["Maíz grano"])
    ciclo: str | None = Field(
        description="Ciclo del dato. `Perennes` para la alfalfa verde.",
        examples=["Primavera-Verano"],
    )
    modalidad: Modalidad = Field(description="Riego o temporal.", examples=["Riego"])
    anio_estimado: int = Field(description="Año que se estima.", examples=[2025])
    rendimiento_esperado: Redondeado | None = Field(
        description="Toneladas por hectárea cosechada. `null` si no hay dato.",
        examples=[8.5],
    )
    anio_rendimiento: int | None = Field(
        description="Año del que sale el rendimiento.", examples=[2024]
    )
    precio_esperado: Redondeado | None = Field(
        description="Pesos por tonelada, pagados al productor. `null` si no hay dato.",
        examples=[5290.0],
    )
    anio_precio: int | None = Field(
        description="Año del que sale el precio.", examples=[2024]
    )
    ingreso_por_ha: Redondeado | None = Field(
        description="Rendimiento por precio, en pesos por hectárea. No es ganancia.",
        examples=[44965.01],
    )
    ingreso_leyenda: str = Field(
        description="Debe mostrarse siempre junto al ingreso.",
        examples=["no es ganancia: no incluye costos"],
    )
    riesgo_historico: Proporcion | None = Field(
        description="Superficie siniestrada entre sembrada, de los años anteriores. "
        "Va de 0 a 1. Resume lo que ya pasó: no es una probabilidad.",
        examples=[0.0247],
    )
    riesgo_leyenda: str = Field(
        description="El riesgo en palabras. Con 0, dice `sin pérdidas registradas`.",
        examples=["se perdió 2.5 % de la superficie sembrada"],
    )
    anios_historial: int = Field(
        description="Años con registro que respaldan el resultado.", examples=[4]
    )
    avisos: list[str] = Field(
        description="Lo que hay que saber antes de usar el resultado.",
        examples=[["Falta 2021: no se publicó este cultivo"]],
    )
    fuente: str = Field(
        description="De dónde sale la estimación. No se usa ningún modelo entrenado.",
        examples=["línea base: repetir el último año"],
    )
    indice: float | None = Field(
        description="Índice de viabilidad. Siempre `null` en la v0.", examples=[None]
    )
    componentes: dict[str, float] | None = Field(
        description="Componentes del índice. Siempre `null` en la v0.", examples=[None]
    )
    indice_nota: str = Field(
        description="Por qué no hay índice.", examples=["no disponible en la v0"]
    )


class Puesto(Prediccion):
    posicion: int | None = Field(
        description="Lugar por ingreso por hectárea. `null` si no hay ingreso.",
        examples=[1],
    )


class Ranking(BaseModel):
    municipio: str = Field(examples=["Ixmiquilpan"])
    modalidad: Modalidad = Field(examples=["Riego"])
    anio_estimado: int = Field(examples=[2025])
    avisos: list[str] = Field(description="Avisos de todo el ranking.", examples=[[]])
    cultivos: list[Puesto] = Field(
        description="Cultivos de ciclo, de mayor a menor ingreso por hectárea. Un "
        "cultivo aparece una vez por cada ciclo con datos."
    )
    perennes: list[Prediccion] = Field(
        description="La alfalfa verde, si el municipio la tiene. No compite con los "
        "cultivos de ciclo, por eso no lleva posición."
    )


class Error(BaseModel):
    detail: str = Field(
        description="Qué no se encontró.",
        examples=["No existe el municipio 'Guadalajara' en el alcance del proyecto."],
    )
