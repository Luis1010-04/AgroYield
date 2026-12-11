"""Resumen histórico de cada cultivo, usando solo años anteriores al que se estima."""

from src.data.limpieza import dividir

# Una fila del comparador = un cultivo en un municipio, ciclo y modalidad.
COMBINACION = ["Idmunicipio", "Idciclo", "Idmodalidad", "Idcultivo"]


def datos_anteriores(limpio, anio_objetivo, config):
    """Deja solo los años previos al objetivo y la unidad del ranking.

    Es la única puerta de entrada de datos al historial. Si este filtro es correcto,
    nada del año objetivo ni de los siguientes puede influir en la estimación.
    """
    es_anterior = limpio["Anio"] < anio_objetivo
    es_comparable = limpio["Nomunidad"] == config["unidad_ranking"]
    return limpio[es_anterior & es_comparable].sort_values([*COMBINACION, "Anio"])


def mediana_ultimos_precios(previo, cuantos):
    """Mediana de los últimos precios disponibles de cada combinación."""
    con_precio = previo.dropna(subset=["Preciomediorural"])
    ultimos = con_precio.groupby(COMBINACION).tail(cuantos)
    return ultimos.groupby(COMBINACION)["Preciomediorural"].median()


def enlistar(anios):
    """[2022, 2023] -> "Faltan 2022 y 2023"."""
    if len(anios) == 1:
        return f"Falta {anios[0]}"
    return f"Faltan {', '.join(map(str, anios[:-1]))} y {anios[-1]}"


def escribir_aviso(fila, publicados, config):
    """Explica en palabras qué le falta al historial de un cultivo."""
    avisos = []
    if fila["anios_historial"] < config["minimo_anios_historial"]:
        avisos.append("Poco historial")

    # Separamos los años en que se sabe por qué falta el cultivo de los que no.
    no_publicado = [
        anio
        for anio in fila["anios_faltantes"]
        if anio in config["anios_catalogo_reducido"]
        and fila["cultivo"] not in publicados[anio]
    ]
    sin_explicar = [a for a in fila["anios_faltantes"] if a not in no_publicado]
    if no_publicado:
        avisos.append(f"{enlistar(no_publicado)}: no se publicó este cultivo")
    if sin_explicar:
        avisos.append(f"{enlistar(sin_explicar)}: no se sabe si hubo pérdidas")

    sin_cosecha = fila["anios_historial"] - fila["anios_con_cosecha"]
    if sin_cosecha > 0:
        avisos.append(f"Años sin cosecha: {sin_cosecha}")
    return "; ".join(avisos)


def resumir_historial(limpio, anio_objetivo, config):
    """Devuelve una fila por combinación con su estimación para `anio_objetivo`.

    - rendimiento_esperado: promedio de los rendimientos anuales (t/ha cosechada).
    - precio_esperado: mediana de los últimos precios disponibles.
    - valor_por_ha: rendimiento x precio. No es ganancia: no hay datos de costos.
    - riesgo: superficie siniestrada / sembrada, sumando los años incluidos.
    """
    previo = datos_anteriores(limpio, anio_objetivo, config)
    resumen = previo.groupby(COMBINACION).agg(
        municipio=("Nommunicipio", "last"),
        ciclo=("Nomcicloproductivo", "last"),
        modalidad=("Nommodalidad", "last"),
        cultivo=("Nomcultivo", "last"),
        es_perenne=("es_perenne", "last"),
        en_mezquital=("en_mezquital", "last"),
        rendimiento_esperado=("Rendimiento", "mean"),
        sembrada=("Sembrada", "sum"),
        siniestrada=("Siniestrada", "sum"),
        anios_con_cosecha=("con_cosecha", "sum"),
        anios_incluidos=("Anio", list),
    )
    resumen["precio_esperado"] = mediana_ultimos_precios(
        previo, config["anios_para_precio"]
    )
    resumen["valor_por_ha"] = (
        resumen["rendimiento_esperado"] * resumen["precio_esperado"]
    )
    # Solo cuentan los años con registro. Si no hay superficie, queda vacío, no 0.
    resumen["riesgo"] = dividir(resumen["siniestrada"], resumen["sembrada"])
    resumen["anios_historial"] = resumen["anios_incluidos"].str.len()

    anios_previos = [a for a in config["anios"] if a < anio_objetivo]
    resumen["anios_faltantes"] = [
        [a for a in anios_previos if a not in incluidos]
        for incluidos in resumen["anios_incluidos"]
    ]
    publicados = {
        a: set(previo.loc[previo["Anio"] == a, "Nomcultivo"]) for a in anios_previos
    }
    resumen["aviso"] = [
        escribir_aviso(fila, publicados, config) for _, fila in resumen.iterrows()
    ]
    return resumen.reset_index()
