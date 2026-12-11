"""Funciones de apoyo para las pruebas."""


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
