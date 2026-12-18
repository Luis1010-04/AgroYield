# AgroYield AI: registro de decisiones

Actualizado el 17 de diciembre de 2026, sobre la rama `limpieza-tecnica` (parte de `master` en el commit 3b00214), con el Documento del 17 de diciembre.

Este registro reúne lo que el proyecto ha decidido hasta hoy y dónde está escrito. No crea reglas nuevas: **si algo de aquí no coincide con `docs/DOCUMENTO_DE_VERDAD.md` (en adelante, "el Documento"), manda el Documento**.

**Fuentes.** Solo se usaron estas:

- El Documento.
- `configs/proyecto.yaml`, el código de `src/` y las pruebas de `tests/`.
- Los notebooks 02b, 02c, 03, 07a y 07b.
- Los mensajes de commit.

**Quién decidió.** En las tablas hay dos valores:

- **Equipo:** la decisión está escrita en el Documento, en sus reglas, sus criterios o la sección "Decisiones del equipo".
- **Agente (pendiente de revisión):** la tomó el agente de VS Code al implementar, o venía en la instrucción de una tarea, y no está en el Documento. Falta que el equipo la confirme.

---

## 1. Lectura rápida

**¿Cuáles son mis targets?** Lo que se quiere predecir:

- **Rendimiento:** cuánto cambia respecto al año anterior, en logaritmo: `log(rendimiento / rendimiento del año anterior)`. Un 0 significa "igual que el año pasado". *En uso.*
- **Precio:** lo mismo, con el precio por tonelada. *En uso.*
- **Pérdida:** vale 1 si se perdió 20 % o más de lo sembrado, solo en maíz grano de temporal. *Exploratorio:* falta decidir cómo validarlo.
- **No son targets:** el ingreso por hectárea (rendimiento × precio) y el índice de viabilidad (pendiente). Se calculan después.

**¿Cuáles son mis características?** Solo datos de años anteriores al que se predice:

- Las siete medidas del año previo: rendimiento, precio, superficie sembrada, cosechada y siniestrada, volumen y valor.
- El promedio histórico del rendimiento y la mediana de los últimos precios.
- Cultivo, modalidad y ciclo.

El municipio no entra como categoría, y `anios_historial` está retirada. Para la pérdida se agregan la proporción perdida el año anterior y la frecuencia de pérdidas.

**¿Cómo trato los datos?**

- Solo Hidalgo. Se entrena con los cultivos anuales (de ciclo) en tonelada más alfalfa verde; maíz grano y alfalfa verde son los cultivos del equipo, donde se juzga la aceptación.
- Se lee con `latin-1` y comas de miles. Se agrupa por clave y se recalculan el rendimiento y el precio.
- Sin cosecha, el rendimiento queda **vacío, nunca 0**. Un precio menor a 50 pesos por tonelada queda vacío.
- Riego y temporal nunca se mezclan. Los atípicos se conservan.
- Todo lo que se "aprende" (medianas, codificadores, escalas) sale solo del entrenamiento.

**¿Cómo debo actuar?**

- Se entrena con los años objetivo 2022 y 2023 y se valida con 2024. **2025 está cerrado** hasta la fase 4 y se abre una sola vez.
- Un modelo se acepta si su MAE en logaritmo es menor que el de las **dos** líneas base y, en maíz grano y alfalfa verde, no es más de **5 % peor** en t/ha o pesos. Se juzga por grupo.
- **Hoy no hay ningún modelo aceptado:** el sistema repite el último año, para rendimiento y para precio. La API v0 y el comparador sirven esa línea base.
- **2024 ya se usó:** cualquier cambio de diseño posterior ya no tiene una validación limpia, y hay que decirlo.
- Si algo no está en el Documento, se pregunta. Un agente no lo decide.

---

## 2. Targets

### 2.1 Rendimiento

| | |
|---|---|
| **Columna** | `objetivo_rendimiento` |
| **Definición** | `log(rendimiento_real / rendimiento_anterior)`. El rendimiento es volumen / superficie cosechada, en t/ha, recalculado después de agrupar (regla 5). 0 es "igual que el año anterior"; 0.10, alrededor de 10 % más (notebook 02c, sección 2.1) |
| **Qué filas entran** | Hidalgo, cultivos de ciclo en tonelada más alfalfa verde (regla 13). Una fila es un cultivo en un municipio, ciclo y modalidad, para un año objetivo. Entra si hubo cosecha ese año y si el año exactamente anterior tiene registro con cosecha. Las filas de 2025 tienen variables, pero no objetivo |
| **Cuántas** | 1,609 de entrenamiento, 872 de validación y 893 de prueba sin abrir. De 2,726 filas con cosecha entre 2022 y 2024, 245 (9.0 %) quedan fuera por no tener año anterior (notebook 02c, secciones 2.2, 4 y 7) |
| **Dónde se calcula** | `src/features/tabla_modelado.py` (`preparar_candidatas` y `construir_tabla`) |
| **Estado** | **En uso.** Con él se miden las líneas base (02c) y se compararon los modelos (03 y 07a). Ningún modelo se aceptó |

### 2.2 Precio

| | |
|---|---|
| **Columna** | `objetivo_precio` |
| **Definición** | `log(precio_real / precio_anterior)`. El precio es valor / volumen, en pesos por tonelada |
| **Qué filas entran** | Las mismas del rendimiento. Si el precio de alguno de los dos años es inválido, el objetivo queda vacío: la fila sirve para rendimiento, pero no para precio (`construir_tabla`). En 2024 hay dos filas así (02c, sección 2.2) |
| **Dónde se calcula** | `src/features/tabla_modelado.py` |
| **Estado** | **En uso**, igual que el rendimiento |

### 2.3 Pérdida

| | |
|---|---|
| **Columna** | `perdida` |
| **Definición** | 1 si superficie siniestrada / sembrada ≥ 0.20, y 0 si no. El umbral está en `configs/proyecto.yaml` (`experimentos.perdida.umbral`) |
| **Qué filas entran** | Maíz grano de temporal en tonelada, en Hidalgo, con superficie sembrada mayor que 0 y años anteriores a 2025. **Sí entran las filas sin cosecha**, que son las pérdidas totales: 3 en 2022 y 11 en 2023. Una fila es un municipio y un ciclo, y solo entra si tiene registro el año anterior |
| **Cuántas** | Pérdidas: 8 de 106 en 2021, 30 de 105 en 2022, 37 de 104 en 2023 y 0 de 105 en 2024 (Documento, contradicción 1; prueba `test_los_conteos_son_los_del_documento_de_verdad`). En la tabla: 105 filas en 2022, 103 en 2023 y 103 en 2024. Todas las pérdidas son de Primavera-Verano (notebook 07b, sección 1) |
| **Dónde se calcula** | `src/features/tabla_perdida.py` |
| **Estado** | **Exploratorio** (notebook 07b). El Documento lo pide como tercer modelo, pero falta decidir cómo validarlo (contradicción 1) |

### 2.4 Lo que se calcula después y no es target

| Qué | Cómo se calcula | Dónde | Estado |
|---|---|---|---|
| **Ingreso por hectárea** | Rendimiento esperado × precio esperado. **No es ganancia**, porque no hay costos | `valor_por_ha` en `src/features/historial.py`; Documento, "Índice de viabilidad" | Descriptivo |
| **Riesgo histórico** | Superficie siniestrada / sembrada, sumando los años anteriores con registro. Un 0 % significa "sin pérdidas registradas", no "sin riesgo" | `riesgo` en `src/features/historial.py` | Descriptivo |
| **Índice de viabilidad** | Índice de 0 a 100 con cuatro componentes: ingreso, riesgo, estabilidad e historial | Documento, "Índice de viabilidad"; no tiene código: la API v0 lo devuelve vacío, con una nota | Pendiente (T-13) |
| **`rendimiento_real` y `precio_real`** | El valor del año objetivo. Solo sirven para medir el error en t/ha y pesos | Notebook 02c, sección 3 | No son variables: usarlas sería fuga de información |

---

## 3. Características

### 3.1 Rendimiento y precio

Las variables numéricas de los modelos nuevos están en `VARIABLES` (`src/features/tabla_modelado.py`) y las categóricas en `CATEGORICAS` (`src/models/regresion.py`). El modelo recibe `COLUMNAS_X`, que son las dos listas juntas: 12 columnas. Todas salen de años anteriores al objetivo. La fase 2 usó además `anios_historial`, en la lista congelada `VARIABLES_FASE_2` (sección 3.3).

| Variable | Qué significa | Cómo se prepara |
|---|---|---|
| `rendimiento_anterior` | Rendimiento (t/ha) del año anterior | Se llena con la mediana de entrenamiento si falta. Los modelos lineales además la escalan |
| `precio_anterior` | Precio por tonelada del año anterior | Igual |
| `sembrada_anterior` | Hectáreas sembradas el año anterior | Igual |
| `cosechada_anterior` | Hectáreas cosechadas el año anterior | Igual |
| `siniestrada_anterior` | Hectáreas perdidas el año anterior | Igual |
| `volumen_anterior` | Toneladas producidas el año anterior | Igual |
| `valor_anterior` | Valor de la producción del año anterior, en pesos | Igual |
| `rendimiento_promedio` | Promedio del rendimiento en todos los años anteriores con cosecha | Igual |
| `precio_mediana` | Mediana de los últimos 3 precios válidos (`anios_para_precio: 3`) | Igual |
| `anios_historial` | Cuántos años con registro hay antes del objetivo | **Retirada** (sección 3.3). Ya no está en `VARIABLES`; queda en la tabla y en `VARIABLES_FASE_2` |
| `cultivo` | Qué cultivo es | *One-hot*: una columna por cultivo. Los que tienen menos de 10 filas de entrenamiento van a "otros" |
| `modalidad` | Riego o temporal | *One-hot* |
| `ciclo` | Primavera-Verano, Otoño-Invierno o perennes | *One-hot* |

La preparación está en `crear_preprocesador` (`src/models/regresion.py`). Los modelos lineales pueden pasar las variables a logaritmo y después las escalan con `StandardScaler`. Random Forest no necesita ni lo uno ni lo otro.

**Lo que no entra:**

- **El municipio.** Lo representa su historial (Documento, decisión 3).
- **`es_perenne` y `en_mezquital`.** Son marcas para reportar aparte.
- **Las medidas del año objetivo.** Sería fuga de información (regla 2).

### 3.2 Pérdida (notebook 07b)

La lista está en `VARIABLES_PERDIDA` (`src/features/tabla_perdida.py`), y el modelo recibe `COLUMNAS_PERDIDA_X` (`src/models/bosque.py`):

- Las nueve variables numéricas de la sección 3.1 (`VARIABLES`), **sin `anios_historial`**.
- `proporcion_siniestrada_anterior`: qué parte de lo sembrado se perdió el año anterior.
- `frecuencia_perdida`: en qué proporción de los años anteriores hubo pérdida, en ese municipio y ciclo. Por ejemplo, 0.5 es uno de cada dos años.
- `ciclo`, en *one-hot*.

Cultivo y modalidad no entran, porque son iguales en todas las filas (07b, tabla de decisiones).

### 3.3 Variables retiradas

**`anios_historial`** se retiró el 15 de diciembre de 2026 de cualquier modelo futuro (Documento, decisión 3 y "Decisiones añadidas el 15 de diciembre").

- **Por qué** (notebook 03, sección 10): en entrenamiento vale 1 en todas las filas de 2022 y 2 en 8 de cada 10 de 2023. El modelo puede usarla para distinguir un año de otro. En 8 de cada 10 filas de 2024 vale 3, un valor que nunca vio. No es fuga de información, pero sí un riesgo.
- **La comparación de 2024 no se repite** por este cambio (Documento).
- **Dónde sigue:** en la tabla de modelado, porque filtra las filas sin historial, y en `VARIABLES_FASE_2`, la lista congelada con que se evaluó la fase 2. Ya no está en `VARIABLES` ni en `COLUMNAS_X`, así que un entrenamiento nuevo no la usa.
- **Quién usa la lista congelada:** los notebooks 03 y 07a y `python -m src.evaluation.evaluar_modelos`, que repiten resultados ya reportados. Sus cifras no cambiaron con la limpieza técnica del 17 de diciembre. El 07b no la usa.

---

## 4. Tratamiento de datos

Las reglas vigentes, en el orden en que se aplican.

| Paso | Qué se hace | Dónde | Regla del Documento |
|---|---|---|---|
| Leer | `encoding="latin-1"` y `thousands=","` | `src/data/carga.py` | Regla 4 |
| No tocar los originales | `data/raw/` no se modifica. Una prueba compara sus huellas SHA-256 | `tests/test_datos.py` | Regla 4; "Integridad" |
| Filtrar el estado | Solo Hidalgo (`estado.id: 13`) | `src/data/limpieza.py`; `configs/proyecto.yaml` | "Pregunta y alcance" |
| Agrupar | Por año, estado, municipio, ciclo, modalidad, cultivo y unidad. Se suman superficies, volumen y valor; después se recalculan rendimiento = volumen / cosechada y precio = valor / volumen | `agrupar_cierre` en `src/data/limpieza.py` | Regla 5 |
| Sin cosecha | Rendimiento vacío, no 0. La fila se conserva y cuenta para el riesgo | `dividir` en `src/data/limpieza.py` | Regla 6 |
| Precio imposible | Menos de 50 pesos por tonelada: precio vacío y marca `precio_invalido` | `marcar_casos`; `precio_minimo_valido: 50` | Regla 7 |
| Marcas de apoyo | `es_perenne` (ciclo 3), `con_cosecha` y `en_mezquital` | `marcar_casos` | Reglas 13 y 14; alcance |
| Alcance de la tabla | Solo tonelada. Los perennes quedan fuera, salvo la alfalfa verde | `elegir_alcance` en `src/features/tabla_modelado.py` | Regla 13 |
| Solo el pasado | Las variables se calculan con años anteriores al objetivo. Las pruebas alteran el año objetivo y los siguientes, y comprueban que nada cambie | `datos_anteriores` en `src/features/historial.py`; `tests/test_tabla_modelado.py` | Regla 2 |
| Año anterior exacto | "Año anterior" es A−1. Un hueco no se llena con un año más viejo; la fila sale y se cuenta | `resumir_pasado` y `contar_filas` | Regla 12; decisión 4 |
| Cerrar 2025 | El código vacía las medidas de 2025 antes de calcular | `cerrar_prueba` | Regla 1 |
| Objetivo en logaritmo | Cambio respecto al año anterior | `preparar_candidatas` | Regla 8 |
| Atípicos | Se buscan con el rango intercuartílico, por cultivo y modalidad, con límites de entrenamiento: 48 candidatos por rendimiento y 63 por precio. Se conservan | Notebook 02c, sección 5 | Regla 9 |
| Preparar para el modelo | Dentro de un `Pipeline`: mediana para los vacíos, *one-hot* con `handle_unknown="ignore"`, y escala solo en los lineales. Todo se ajusta con entrenamiento | `crear_preprocesador` en `src/models/regresion.py` | Reglas 3, 10 y 11 |
| Medir por separado | Total, riego, temporal, maíz por modalidad y alfalfa verde | `elegir_grupos` en `src/evaluation/lineas_base.py` | Regla 14; decisión 2 |
| Reproducir | `random_state=42`; notebooks que corren completos y se guardan sin salidas | `modelos.random_state`; notebooks | Regla 15; decisión 6 |

---

## 5. Cómo actuar

### 5.1 La partición por años

| Parte | Años objetivo | Para qué |
|---|---|---|
| Entrenamiento | 2022 y 2023 | Ajustar los modelos |
| Validación | 2024 | Compararlos con las líneas base y decidir |
| Prueba | 2025 | Una sola vez, al final de la fase 4 |

Fuente: Documento, regla 1; `division_temporal` en `configs/proyecto.yaml`. No se divide al azar, porque el modelo podría entrenar con el futuro (02c, sección 4).

Para elegir hiperparámetros solo con entrenamiento, se ajusta con 2022 y se mide en 2023 (`particion_interna` en `src/models/regresion.py`). Es una decisión del agente.

### 5.2 2025 está cerrado

- Es la prueba final y se corre **una sola vez**, con el modelo ya elegido. El resultado se reporta aunque sea malo (Documento, "Reglas comunes a los tres").
- El código vacía sus medidas antes de calcular (`cerrar_prueba`). Las líneas base y los modelos se niegan a evaluarlo, y la auditoría solo cuenta sus filas, claves y vacíos (`src/evaluation/auditoria.py`).
- La API se niega a arrancar si la configuración le pide un año que la obligaría a usar 2025 (`preparar` en `src/api/servicio.py`).
- Las pruebas lo vigilan: `test_2025_no_influye_en_nada`, `test_las_lineas_base_se_niegan_a_evaluar_2025` y `test_la_prueba_2025_no_se_evalua`, entre otras.
- Se abre en la fase 4, del 18 al 25 de enero de 2027 (Documento, "Criterios de aceptación por fase").

### 5.3 Criterio de aceptación

**Rendimiento y precio** (Documento, "Los tres modelos" y "Decisiones del equipo"):

1. **Un solo candidato por medida:** el de menor MAE en logaritmo en el total de la validación de 2024. La regla se fijó antes de ver resultados de modelos.
2. **Se juzga por grupo:** total, riego, temporal, maíz por modalidad y alfalfa verde.
3. **Se acepta en un grupo si cumple las dos condiciones:**
   - Su MAE en logaritmo es **menor que el de las dos** líneas base.
   - En maíz grano y alfalfa verde, su MAE en t/ha o pesos **no es más de 5 % peor** que el de la mejor línea base en esa escala (`tolerancia_otra_escala: 0.05`).
4. Donde no cumple, el sistema usa la línea base.

Además:

- **Los empates no cuentan como ganar.** Es una regla del agente (notebook 03, sección 8.2; `juzgar` en `src/evaluation/evaluar_modelos.py`).
- **El R² global no es criterio** (Documento).

| Medida | Línea base 1 | Línea base 2 |
|---|---|---|
| Rendimiento | Repetir el último año | Promedio histórico |
| Precio | Repetir el último año | Mediana de los últimos 3 precios disponibles |
| Pérdida | Frecuencia histórica de pérdida | Predecir siempre la clase más frecuente |

**Pérdida:** se aceptaría si el recall de la clase "pérdida" es mayor que el de la línea base, sin una precisión cercana a cero (Documento). El Documento no da una cifra para "cercana a cero".

### 5.4 Qué usa el sistema hoy

**Rendimiento y precio: repetir el último año.** Ningún modelo se aceptó (Documento, decisiones del 15 de diciembre; notebook 03).

- Las líneas base en 2024, total, MAE en logaritmo: rendimiento, 0.098 al repetir el último año y 0.094 con el promedio histórico; precio, 0.154 al repetir y 0.175 con la mediana de 3 años (`test_las_lineas_base_no_cambiaron` en `tests/test_modelos.py`).
- El experimento 07a repitió Random Forest y tampoco cumplió el criterio en ningún grupo (notebook 07a, sección 4).

**Pérdida: no hay modelo.** Para el componente de riesgo del índice, el Documento prevé "Modelo 3 o frecuencia histórica".

**En el código:**

- La API v0 (`src/api/`) sirve esa línea base y estima 2025 con datos hasta 2024. Si falta el año exacto, usa el más reciente con cosecha y avisa de qué año es (Documento, "API v0, decisiones del 15 de diciembre").
- El comparador (`python -m src.models.comparador`) también repite el último año, con la misma función que la API (`repetir_ultimo_anio`), y dice de qué año sale cada dato.

### 5.5 Cuándo se puede cambiar

- **Alcance, métricas, división de datos o criterios:** solo el equipo, y se anota en el Documento. Un agente nunca los cambia (Documento, "Propósito" y reglas anti-desvío).
- **La línea base del sistema:** solo si un modelo cumple el criterio en validación.
- **Una comparación nueva en 2024:** ya no sería una validación limpia, porque ese año se usó en la fase 2, y hay que decirlo (notebook 07a, "Qué es y qué no es este notebook"). En el 07b también se usó 2023 como validación.
- **2025:** después de la prueba final, `anio_a_estimar` puede pasar a 2026 (Documento, "API v0, decisiones del 15 de diciembre"; comentario en `configs/proyecto.yaml`).
- **Los umbrales numéricos finos** se fijan con el equipo antes de comparar modelos y antes de abrir 2025 (Documento).
- **Un resultado malo** se reporta tal cual (Documento, "Propósito", regla 5).

---

## 6. Tabla de decisiones

Hay 71 decisiones: **53 del equipo** y **18 del agente**, pendientes de revisión.

### 6.1 Alcance y datos

| # | Tema | Decisión | Razón | Evidencia | Quién | Estado |
|---|---|---|---|---|---|---|
| 1 | Estado | Entrenar con Hidalgo | Es la pregunta del proyecto | Documento, "Pregunta y alcance"; `estado` en la configuración | Equipo | Vigente |
| 2 | Valle del Mezquital | Se reporta aparte. La lista son los 22 municipios del DDR Mixquiahuala | El Documento lo pide | Documento; `valle_mezquital` en la configuración | Equipo | Provisional |
| 3 | Cultivos | Se entrena con los cultivos anuales en tonelada más alfalfa verde. Maíz grano y alfalfa verde son los cultivos del equipo, donde se juzga la aceptación. La alfalfa es perenne y solo de riego | Alcance del proyecto | Documento, "Pregunta y alcance" (17 de diciembre); `cultivos_equipo` | Equipo | Vigente |
| 4 | Modalidades | Riego y temporal siempre por separado, nunca en un mismo promedio | Se comportan muy distinto | Documento, alcance y regla 14 | Equipo | Vigente |
| 5 | Unidad | Solo tonelada; los perennes fuera, salvo la alfalfa verde | 96.1 % de Hidalgo está en tonelada | Documento, regla 13 y tabla de datos | Equipo | Vigente |
| 6 | Lectura | `latin-1` y `thousands=","` | Los CSV no son UTF-8 y usan comas de miles | Documento, regla 4; `src/data/carga.py` | Equipo | Vigente |
| 7 | Datos originales | `data/raw/` no se modifica y se verifica con SHA-256 | Integridad | Documento, regla 4; `tests/test_datos.py` | Equipo | Vigente |
| 8 | Agrupar | Por clave, recalculando rendimiento y precio | En otros estados hay municipios repetidos por DDR o CADER; en Hidalgo no hay repeticiones | Documento, regla 5; `agrupar_cierre` | Equipo | Vigente |
| 9 | Sin cosecha | Rendimiento vacío, no 0. No entra al rendimiento, pero cuenta para el riesgo | Hasta 2023 venía como 0 y desde 2024 vacío | Documento, regla 6; `test_sin_cosecha_se_conserva_con_rendimiento_vacio` | Equipo | Vigente |
| 10 | Precio imposible | Menos de 50 pesos por tonelada: vacío y con marca | 2 casos en Hidalgo, de 2024 | Documento, regla 7; `precio_minimo_valido` | Equipo | Vigente |
| 11 | Atípicos | Se marcan con el rango intercuartílico y se conservan | Un atípico es un candidato, no un error | Documento, regla 9; notebook 02c, sección 5 | Equipo | Vigente |
| 12 | Lluvia | El archivo actual no se usa para entrenar. Solo entraría un histórico verificado | Solo cubre el 2 de junio de 2025 | Documento, alcance y "Precipitación" | Equipo | Vigente |
| 13 | Sensores IoT | Se muestran en vivo; no se entrena con ellos | No tienen historial | Documento, alcance | Equipo | Vigente |
| 14 | Insumos, suelo y fertilización | No se inventan ni se estiman | No existen en los datos | Documento, alcance | Equipo | Vigente |
| 15 | Medidas de 2025 | El código las vacía antes de calcular; la auditoría solo cuenta filas, claves y vacíos | Que nadie las abra por accidente | `cerrar_prueba`; `src/evaluation/auditoria.py`; notebook 02c; commit 925401b | Agente (pendiente de revisión) | Vigente |

### 6.2 Targets y características

| # | Tema | Decisión | Razón | Evidencia | Quién | Estado |
|---|---|---|---|---|---|---|
| 16 | Objetivos | Rendimiento y precio como log(valor / valor del año anterior) | Permite comparar cultivos de escalas muy distintas | Documento, regla 8; notebook 02c, sección 2.1 | Equipo | Vigente |
| 17 | Objetivo de pérdida | Superficie siniestrada de al menos 20 % de la sembrada; solo maíz de temporal | Definición del tercer modelo | Documento, "Los tres modelos" | Equipo | Vigente |
| 18 | Pérdida en alfalfa | No se modela | 0 siniestros de 2021 a 2024 (172 de sus 215 filas) | Documento, tabla de datos (17 de diciembre); prueba `test_cifras_del_documento_de_verdad` | Equipo | Vigente |
| 19 | Variables | Las siete medidas del año previo, dos resúmenes del historial, y cultivo, modalidad y ciclo | Se conocen antes del año objetivo | Documento, decisión 3 | Equipo | Vigente |
| 20 | `anios_historial` | Se retira de cualquier modelo futuro; la comparación de 2024 no se repite | Funciona como un disfraz del año | Documento, decisiones del 15 de diciembre; notebook 03, sección 10 | Equipo | Vigente |
| 21 | Variables congeladas de la fase 2 | `VARIABLES_FASE_2` conserva la lista con `anios_historial`, en el mismo orden. Solo la usan los notebooks 03 y 07a y `python -m src.evaluation.evaluar_modelos`. Los entrenamientos nuevos usan `VARIABLES`, sin ella | Así las cifras ya reportadas no cambian, y la comparación de 2024 no se repite | `src/features/tabla_modelado.py`; `tests/test_tabla_modelado.py`; notebooks 03 y 07a | Agente (pendiente de revisión) | Vigente |
| 22 | Municipio | No entra en *one-hot*; lo representa su historial | El Documento pide representarlo con su historial | Documento, regla 10 y decisión 3 | Equipo | Vigente |
| 23 | Categóricas | *One-hot* con `handle_unknown="ignore"`; el cultivo, con una categoría "otros" | Un cultivo nuevo no debe romper el modelo | Documento, regla 10; `crear_preprocesador`; `test_un_cultivo_desconocido_no_rompe_la_estimacion` | Equipo | Vigente |
| 24 | Escalado | `StandardScaler` en los modelos lineales; Random Forest no lo usa | Los lineales penalizan coeficientes | Documento, regla 11; notebook 03, sección 3 | Equipo | Vigente |
| 25 | Filas sin año anterior | Quedan fuera y se cuentan. Usar un rendimiento más viejo sería un experimento futuro | No hay con qué calcular el cambio | Documento, regla 12 y decisión 4; notebook 02c, sección 2.2 | Equipo | Vigente |
| 26 | Promedio histórico | Media de todos los años anteriores con cosecha | Es lo que ya hacía el comparador | Notebook 02c, tabla de decisiones | Agente (pendiente de revisión) | Vigente |
| 27 | Mediana de precio | Mediana de los últimos 3 precios válidos disponibles | Así la define el Documento desde el 17 de diciembre | Documento, "Los tres modelos"; `mediana_ultimos_precios` en `src/features/historial.py`; `anios_para_precio` | Equipo | Vigente |
| 28 | Sin cosecha el año anterior | La fila sale, aunque haya registro ese año (37 filas entre 2022 y 2024) | No hay rendimiento anterior para calcular el cambio | `marcar_descartes` en `src/features/tabla_modelado.py`; notebook 02c, sección 2.2 | Agente (pendiente de revisión) | Vigente |
| 29 | Precio inválido en uno de los dos años | La fila sirve para rendimiento y no para precio | No se pierde el dato de rendimiento | `construir_tabla`; `test_precio_invalido_sale_del_precio_pero_no_del_rendimiento` | Agente (pendiente de revisión) | Vigente |
| 30 | Cultivos con pocas filas | Con menos de 10 filas de entrenamiento van a "otros" | Con tan pocos casos el modelo memorizaría | `minimo_filas_cultivo`; notebook 03, sección 3 | Agente (pendiente de revisión) | Vigente |
| 31 | Valores vacíos | Se llenan con la mediana de entrenamiento, dentro del `Pipeline` | Hay dos precios imposibles de 2024 que dejarán vacío el precio anterior de 2025 | `crear_preprocesador`; notebook 03, sección 3 | Agente (pendiente de revisión) | Vigente |

### 6.3 Evaluación y aceptación

| # | Tema | Decisión | Razón | Evidencia | Quién | Estado |
|---|---|---|---|---|---|---|
| 32 | División temporal | Entrenamiento 2022 y 2023, validación 2024, prueba 2025 | No se puede entrenar con el futuro | Documento, regla 1; `division_temporal` | Equipo | Vigente |
| 33 | Fuga de información | Ninguna variable del año objetivo ni posterior | Para estimar un año solo se usa lo que se sabía antes | Documento, regla 2; pruebas de fuga en `tests/` | Equipo | Vigente |
| 34 | Ajustar solo con entrenamiento | Escaladores, codificadores y medianas dentro de `Pipeline` y `ColumnTransformer` | Que nada aprenda de validación ni de prueba | Documento, regla 3; `test_el_escalador_y_el_codificador_salen_solo_del_entrenamiento` | Equipo | Vigente |
| 35 | Escala del error | La principal es el MAE en logaritmo; t/ha y pesos, solo para maíz grano y alfalfa verde | Permite comparar cultivos distintos | Documento, decisión 1 | Equipo | Vigente |
| 36 | Modelos de rendimiento y precio | Uno por medida, con la modalidad como variable; métricas por separado; el maíz se juzga por modalidad; la alfalfa va aparte | Un total esconde diferencias grandes | Documento, decisión 2 | Equipo | Vigente |
| 37 | Líneas base | Rendimiento: repetir el último año y promedio histórico. Precio: repetir y mediana de los últimos 3 precios disponibles. Pérdida: frecuencia histórica y clase más frecuente | Lo mínimo que un modelo debe superar | Documento, "Los tres modelos"; `LINEAS_BASE` en `src/evaluation/lineas_base.py` | Equipo | Vigente |
| 38 | Criterio de rendimiento y precio | MAE en logaritmo menor que el de las dos líneas base y, en maíz y alfalfa, no más de 5 % peor en la otra escala | La escala principal es la logarítmica, y en la otra el modelo no debe ser claramente peor (decisión 1) | Documento, "Los tres modelos" y decisiones del 15 de diciembre; `tolerancia_otra_escala` | Equipo | Vigente |
| 39 | Aceptación por grupo | Cada grupo se acepta o se rechaza por separado | El modelo se usa solo donde ayuda | Documento, decisiones del 15 de diciembre | Equipo | Vigente |
| 40 | Un candidato por medida | El de menor MAE en logaritmo en el total de la validación de 2024. La regla se fijó antes de ver resultados de modelos | Elegir uno por grupo premiaría la suerte | Documento, decisiones del 15 de diciembre, aclarada el 17; notebook 03, sección 13 | Equipo | Vigente |
| 41 | Criterio de pérdida | Recall de "pérdida" mayor que el de la línea base, sin una precisión cercana a cero. El Documento no da una cifra para "cercana a cero" | Una pérdida sin aviso es el error más caro | Documento, "Los tres modelos"; notebook 07b, sección 4 | Equipo | Vigente |
| 42 | R² global | No se usa como criterio | Separar cultivos basta para que salga alto | Documento, "Reglas comunes a los tres" | Equipo | Vigente |
| 43 | Prueba 2025 | Se corre una vez, con el modelo ya elegido, y se reporta aunque sea mala | Ninguna decisión se ajusta mirando 2025 | Documento, "Reglas comunes a los tres" | Equipo | Vigente |
| 44 | Prototipo previo | El prototipo de Ridge y Random Forest sin código no cuenta como evidencia | No se puede reproducir | Documento, "Reglas comunes a los tres" | Equipo | Vigente |
| 45 | Partición para hiperparámetros | Ajustar con 2022 y medir en 2023 | Es la única que no usa el futuro | `particion_interna`; notebook 03, sección 13 | Agente (pendiente de revisión) | Vigente |
| 46 | Empates | No cuentan como ganar | El Documento pide un MAE menor, no igual | Notebook 03, sección 8.2; `juzgar` | Agente (pendiente de revisión) | Vigente |
| 47 | Grupos pequeños | Con menos de 100 filas se marcan como poco confiables | Pocos casos mueven mucho el error | `pocas_filas`; notebook 03, sección 8.1 | Agente (pendiente de revisión) | Vigente |
| 48 | Intervalo de la diferencia | Remuestreo por municipio, solo informativo | Ayuda a distinguir una mejora de la casualidad | `agregar_intervalos`; notebook 03, sección 8.3 | Agente (pendiente de revisión) | Vigente |
| 49 | Opciones de los lineales | Probar con y sin intercepto, y con y sin logaritmo en las variables | Con intercepto se repite el cambio promedio de 2022 | `crear_candidatos`; notebook 03, sección 7 | Agente (pendiente de revisión) | Vigente |
| 50 | Validación del modelo de pérdida | Por decidir | 2024 tiene 0 pérdidas, y validar con 2023 contradice la regla 1 | Documento, contradicción 1 | Equipo | Pendiente |

### 6.4 Sistema y salida

| # | Tema | Decisión | Razón | Evidencia | Quién | Estado |
|---|---|---|---|---|---|---|
| 51 | Resultado de la fase 2 | No se acepta ningún modelo de rendimiento ni de precio; el sistema usa las líneas base | Ninguno cumple el criterio en 2024 | Documento, decisiones del 15 de diciembre; notebook 03, sección 8.2; commit 0bcbeb2 | Equipo | Vigente |
| 52 | Línea base del sistema | Repetir el último año, para rendimiento y para precio | Una sola regla, fácil de explicar | Documento, decisiones del 15 de diciembre; notebook 03, sección 13 | Equipo | Vigente |
| 53 | Costos | Sin costos con fuente, el ingreso por hectárea no es ganancia, y la salida lo dice | No hay costos en los datos | Documento, alcance e índice | Equipo | Vigente |
| 54 | Riesgo 0 % | Se muestra como "sin pérdidas registradas" | No significa "sin riesgo" | Documento, tabla de datos e índice | Equipo | Vigente |
| 55 | Índice de viabilidad | De 0 a 100. Los pesos se fijarán en `configs/proyecto.yaml` cuando el equipo confirme el índice; hoy no existen | Propuesta pendiente de confirmar (T-13) | Documento, "Índice de viabilidad" (17 de diciembre) | Equipo | Pendiente |
| 56 | Comparador | Ordena por valor por hectárea; el riesgo va en su propia columna; con menos de 3 años de historial va aparte; los perennes van aparte. Un riesgo menor de 0.1 % se escribe "menos de 0.1%", para no confundirlo con 0 | Que el usuario valore el riesgo por su cuenta | `src/models/comparador.py`; `minimo_anios_historial`; commit cec1357 | Agente (pendiente de revisión) | Vigente |
| 57 | Comparador: estimación | Repite el último año con registro, con la misma función que la API (`repetir_ultimo_anio`), y muestra de qué año sale el rendimiento y el precio. Un riesgo de 0 % se muestra como "sin pérdidas registradas" | Son la línea base del sistema y la regla del riesgo 0 % del Documento | `src/models/comparador.py`; `tests/test_comparador.py` | Equipo | Vigente |
| 58 | API: falta el año anterior | Si falta el año exacto, la API usa el más reciente con cosecha y avisa de qué año es. Vale solo para la API: en el entrenamiento esas filas siguen fuera | El Documento no da la razón; la limita a la API por la decisión 4 | Documento, "API v0, decisiones del 15 de diciembre"; `src/api/servicio.py`; commit 1de5ab3 | Equipo | Vigente |
| 59 | API: alfalfa en `/ranking` | Va en un bloque "perennes" aparte, sin posición | Es perenne y no se decide cada ciclo | `rankear` en `src/api/servicio.py`; commit 7aae1d8 | Agente (pendiente de revisión) | Vigente |
| 60 | API v0: alcance | Cinco rutas: salud, cultivos, municipios, predicción y ranking, con Swagger en `/docs`. Sirve la línea base "repetir el último año" y no usa ningún modelo | No se aceptó ningún modelo | Documento, "API v0, decisiones del 15 de diciembre"; `src/api/main.py`; commit 1de5ab3 | Equipo | Vigente |
| 61 | API v0: año estimado | 2025, con datos hasta 2024. Pasa a 2026 solo después de la prueba final | 2025 es la prueba y sigue cerrada | Documento, "API v0, decisiones del 15 de diciembre"; `anio_a_estimar`; `preparar` en `src/api/servicio.py`, que se niega a arrancar si tendría que usar 2025 | Equipo | Vigente |
| 62 | API v0: índice e ingreso | El índice sale vacío, con una nota. El ingreso por hectárea lleva la leyenda "no es ganancia: no incluye costos" | El índice no está confirmado (T-13) y no hay costos | Documento, "API v0, decisiones del 15 de diciembre" e "Índice de viabilidad"; `src/api/servicio.py` | Equipo | Vigente |

### 6.5 Proceso

| # | Tema | Decisión | Razón | Evidencia | Quién | Estado |
|---|---|---|---|---|---|---|
| 63 | Numeración de fases | La del cronograma: 1 Datos y base, 2 Modelos, 3 Integración y 4 Cierre | Había dos numeraciones | Documento, decisión 5; commit 2e74e1d | Equipo | Vigente |
| 64 | Salidas de los notebooks | Se guardan limpias, con una copia HTML ejecutada de cada notebook de resultados | Reproducibilidad | Documento, decisión 6 y regla 15; ver discrepancia 2 | Equipo | Vigente |
| 65 | Reproducibilidad | `random_state=42`; *Restart & Run All*; se puede repetir desde un clon limpio | Que cualquiera obtenga lo mismo | Documento, regla 15 y "Criterios que valen en todas las fases" | Equipo | Vigente |
| 66 | Fuera de alcance | Agrupamiento de municipios | El Documento no da la razón | Documento, decisión 7 | Equipo | Vigente |
| 67 | Dependencias | `requirements.txt` fija la versión de todo lo que se instala. `httpx2`, `httpcore2` y `truststore` quedan marcadas "solo pruebas"; `opentelemetry-api` la exige FastAPI | En un entorno nuevo, sin `opentelemetry-api` la API no arranca, y sin `httpx2` las pruebas de la API pasan con un aviso de obsolescencia de Starlette | `requirements.txt`; README, paso 2 | Agente (pendiente de revisión) | Vigente |

### 6.6 Experimentos exploratorios 07a y 07b

No cambian el sistema, el criterio ni la línea base (notebooks 07a y 07b; commit af095fb). El Documento los registra como exploratorios desde el 17 de diciembre. Los detalles de su diseño venían en la instrucción de la tarea o los tomó el agente, y no están en el Documento.

| # | Tema | Decisión | Razón | Evidencia | Quién | Estado |
|---|---|---|---|---|---|---|
| 68 | Experimentos con Random Forest | 07a y 07b son exploratorios y no cambian el sistema ni el criterio de aceptación. En 07a el bosque no se acepta en ningún grupo: MAE en logaritmo total de 0.101, contra 0.094 del promedio histórico | El bosque no cumplió el criterio en 2024; el 07b usa un esquema provisional | Documento, "Decisiones añadidas el 17 de diciembre"; notebooks 07a y 07b | Equipo | Vigente |
| 69 | Diseño del 07a | Las mismas variables de la fase 2, con `anios_historial` (`VARIABLES_FASE_2`). El árbol y el bosque se comparan en 2022 y 2023. La búsqueda usa el MAE en logaritmo. 2024 se evalúa una sola vez | Es una repetición explicativa; 2024 ya se había usado | Notebook 07a, tabla de decisiones | Agente (pendiente de revisión) | Vigente |
| 70 | Esquema de años del 07b | Entrenar con 2022, validar con 2023 y contar falsas alarmas con 2024 | 2024 no tiene pérdidas | `experimentos.perdida.esquema`; notebook 07b, sección 2 | Agente (pendiente de revisión) | Provisional |
| 71 | Reglas del 07b | La frecuencia histórica avisa si hubo pérdida en al menos la mitad de los años, por municipio y ciclo. Tras una pérdida total, la fila se queda. La búsqueda usa el F1 de "pérdida". No entran `anios_historial`, cultivo ni modalidad | Las del 07b, en su tabla de decisiones; la regla de aviso se fijó antes de ver resultados | `frecuencia_para_avisar`; `src/evaluation/evaluar_perdida.py`; `src/features/tabla_perdida.py`; notebook 07b, tabla de decisiones | Agente (pendiente de revisión) | Provisional |

---

## 7. Decisiones pendientes y propuestas

### 7.1 Pendientes del Documento

| Decisión | Quién | Estado en el Documento |
|---|---|---|
| Cómo validar el modelo de pérdida (contradicción 1) | Equipo | Pendiente |
| Quién entrena los modelos: Diego (T-06) o el trabajo ya hecho en el repositorio | Equipo | Pendiente |
| Confirmar el índice de viabilidad y sus pesos | Equipo | Pendiente |
| Confirmar los municipios del Valle del Mezquital | Equipo | Pendiente |
| Fuente de costos de producción (T-03) | Eduardo García | Pendiente |
| Fuente de lluvia histórica: estaciones diarias del SMN o CHIRPS | Equipo | Pendiente |
| Evaluación sin jitomate y comparación con costos | Equipo | Aplazada |
| Texto original de los criterios del cronograma | Luis Angel | Pendiente |
| Propuesta: tratar la pérdida como dato descriptivo (historial de pérdidas por municipio y cultivo) y no como modelo predictivo, hasta contar con una fuente de lluvia | Equipo | Propuesta pendiente |

### 7.2 Pendientes que surgieron del trabajo

Las detectó el agente; ninguna está decidida.

1. **¿Cuánto es "una precisión cercana a cero"** en el criterio de pérdida?
2. **La regresión logística para pérdida no se ha corrido.** El Documento la pide junto con Random Forest; solo existe el bosque del 07b.
3. **¿Qué regla usa la frecuencia histórica de pérdida?** La del 07b es provisional (fila 71).
4. **¿La pérdida se juzga solo en Primavera-Verano?** Todas las pérdidas son de ese ciclo, y las 21 filas de Otoño-Invierno de cada año no tienen ninguna (notebook 07b, sección 1).
5. **¿Se actualiza el texto del notebook 02b?** Describe la primera versión del comparador: sus secciones 0 y 2 hablan de promedio, mediana y "Años incluidos". Al volver a ejecutarlo, los ejemplos de su sección 3 ya salen con "repetir el último año". La evaluación de su sección 4 no cambia, porque mide el método anterior.

### 7.3 PROPUESTA pendiente del equipo (no es una decisión)

**Tratar la pérdida como dato descriptivo, y no como modelo predictivo, hasta contar con una fuente de lluvia.** Se mostraría el historial de pérdidas por municipio y cultivo. El Documento la registra desde el 17 de diciembre como propuesta pendiente del equipo ("Decisiones añadidas el 17 de diciembre" y "Decisiones pendientes").

**Razón:** en el notebook 07b, ni el bosque ni la frecuencia histórica se mantienen estables entre años. 2022, 2023 y 2024 se comportan distinto (07b, secciones 3 a 6):

- **Se repiten unos años y otros no.** De los casos que ya habían tenido pérdida, volvieron a perder 0 de 8 en 2022, 28 de 36 en 2023 y 0 de 28 en 2024.
- **El bosque se ve bien dentro de un mismo año y falla al siguiente:** su F1 es de 0.80 en la validación cruzada dentro de 2022 y de 0.32 en 2023. En 2023 encontró 8 de 37 pérdidas.
- **La frecuencia histórica funcionó en 2023, pero no habría funcionado en 2022:** en 2023 encontró 28 de 37 pérdidas (recall 0.757); en 2022 no habría encontrado ninguna de las 30; y en 2024 dio 28 falsas alarmas.

Esta propuesta no cambia nada hasta que el equipo decida, y la decisión de cómo validar el modelo de pérdida sigue pendiente.

---

## 8. Discrepancias

Son puntos donde el código, la configuración o los notebooks no coinciden con el Documento. Aquí solo se listan; ninguna se resolvió en el código.

Ya no están en la lista:

- **Cuatro las resolvió el Documento del 17 de diciembre:** el alcance de cultivos, la mediana de precio, los pesos del índice y la regla del año anterior en la API.
- **Otras cuatro las resolvió la limpieza técnica del 17 de diciembre:**
  - El comparador ya repite el último año.
  - `anios_historial` salió de `VARIABLES` y de `COLUMNAS_X`.
  - El comparador muestra el riesgo 0 % como "sin pérdidas registradas".
  - El notebook 02c ya cita −3.07.

1. **El esquema del 07b valida con 2023, que la regla 1 pone en entrenamiento.** El notebook lo declara provisional, a la espera de la contradicción 1.
2. **Las copias HTML de los notebooks no se versionan.** La decisión 6 conserva una copia HTML ejecutada de cada notebook de resultados. `.gitignore` excluye `reports/results/*`, así que un clon del repositorio no las trae.
