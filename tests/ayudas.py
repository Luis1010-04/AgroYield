"""Funciones de apoyo para las pruebas."""

MEDIDAS = [
    "Sembrada",
    "Cosechada",
    "Siniestrada",
    "Volumenproduccion",
    "Valorproduccion",
    "Rendimiento",
    "Preciomediorural",
]


def adulterar(limpio, anios):
    """Cambia por completo las medidas de los años indicados."""
    copia = limpio.copy()
    copia.loc[copia["Anio"].isin(anios), MEDIDAS] = 999_999.0
    return copia


def fila(**cambios):
    """Crea una fila de ejemplo; cada prueba cambia solo lo que le interesa."""
    base = {
        "Anio": 2022,
        "Idestado": 13,
        "Nomestado": "Hidalgo",
        "Idddr": 63,
        "Idmunicipio": 3,
        "Nommunicipio": "Actopan",
        "Idciclo": 2,
        "Nomcicloproductivo": "Primavera-Verano",
        "Idmodalidad": 1,
        "Nommodalidad": "Riego",
        "Idunidadmedida": 200201,
        "Nomunidad": "Tonelada",
        "Idcultivo": 1,
        "Nomcultivo": "Maíz grano",
        "Sembrada": 10.0,
        "Cosechada": 10.0,
        "Siniestrada": 0.0,
        "Volumenproduccion": 100.0,
        "Valorproduccion": 500_000.0,
    }
    return {**base, **cambios}
