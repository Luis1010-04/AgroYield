# AgroYield AI: documento de verdad y criterios de aceptación

Dec 14, 2026 @Luis Angel Gonzalez Yudho

## Propósito y reglas de uso

Este documento fija qué es AgroYield AI, qué entrega y cuándo se considera terminado. Todo trabajo, de una persona o de un agente, se mide contra él.

1. Antes de empezar cualquier tarea, el agente lee este documento completo y el README del repositorio.
2. Si una tarea no está aquí, o contradice algo de aquí, el agente se detiene y pregunta. No decide por su cuenta.
3. Los cambios de alcance los aprueba el equipo y se anotan en este documento. Un agente nunca los hace.
4. Si los datos contradicen lo escrito, se reporta la diferencia. No se ajusta el código ni el documento para que el resultado "salga bien".
5. Un resultado malo, como un modelo que no supera su línea base, es un resultado válido y se reporta tal cual.

Origen: lo acordado en la conversación del proyecto del 14/12/2026, el análisis de la fase 1 del repositorio y el cronograma actualizado.

## Pregunta y alcance

AgroYield AI responde, para un municipio de Hidalgo, qué cultivo conviene considerar y qué tan viable es, con los datos del SIAP de 2021 a 2025. Es un apoyo para decidir, no una orden de qué sembrar.

| Entra en el proyecto | No entra, salvo aprobación del equipo |
| --- | --- |
| Cultivos: se entrena con los cultivos anuales en tonelada más alfalfa verde; maíz grano y alfalfa verde son los cultivos del equipo, donde se juzga la aceptación (la alfalfa verde es perenne y solo de riego) | Otros cultivos |
| Entrenar con Hidalgo; reportar aparte el Valle del Mezquital (lista provisional: los 22 municipios del distrito Mixquiahuala) | Otros estados, salvo como experimento aprobado |
| Riego y temporal, siempre por separado | Mezclar modalidades en un solo promedio |
| Tres modelos: rendimiento, precio y pérdida, cada uno contra su línea base | Predicción por parcela |
| Índice de viabilidad, API, interfaz y reportes redactados a partir del JSON | Recomendar cuándo sembrar, regar o fertilizar |
| Sensores IoT para mostrar datos en vivo | Entrenar con sensores: no tienen historial |
| Margen por hectárea cuando haya costos con fuente (T-03) | Presentar el valor por hectárea sin costos como ganancia |
| Lluvia como variable, solo si se consigue un histórico verificado | Afirmar que la lluvia causa el rendimiento |
| Insumos, suelo y fertilización: ninguno existe en los datos | Inventar o estimar esas variables |

## Datos y auditoría de calidad de la fase 1

Los datos agrícolas son consistentes y se pueden modelar. Los de lluvia no sirven para entrenar. Cifras verificadas contra los CSV y el notebook 02 del repositorio.

| Hallazgo | Dato | Qué se hace |
| --- | --- | --- |
| Volumen agrícola | 177,886 registros de 2021 a 2025; Hidalgo tiene 6,062 filas y 84 municipios | Entrenar con Hidalgo |
| 2021 incompleto | 28,741 filas y 82 cultivos, contra 324 cultivos en 2022 | No comparar totales entre años sin filtrar; la ausencia en 2021 no significa que no se sembrara |
| Lectura de archivos | Codificación latin-1; hay valores con coma de miles, como 10,271 | Leer con `encoding="latin-1"` y `thousands=","` |
| Nulos | 873 en el total nacional y 7 en Hidalgo (2024 y 2025), todos sin superficie cosechada | Rendimiento vacío cuando no hay cosecha |
| Sin cosecha | Rendimiento 0 hasta 2023 y vacío desde 2024; en las 50 filas sin cosecha de Hidalgo hasta 2023, el precio también es 0 | Siempre vacío; la fila no se borra y cuenta para el riesgo |
| Duplicados | 0 filas exactas; no hay municipios repetidos por cultivo en Hidalgo; en otros estados la revisión del agente encontró repeticiones por DDR o CADER | Agrupar por clave y recalcular rendimiento y precio |
| Precios imposibles | 2 en Hidalgo, ambos de 2024: frijol a 0.55 y avena grano a 1.90 pesos por tonelada | Precio vacío; límite de 50 pesos en `configs/proyecto.yaml` |
| Unidades | Total nacional: 6 unidades y 98 % en tonelada. Hidalgo: 4 unidades y 96.1 % en tonelada | El ranking usa solo tonelada |
| Perennes | La superficie no cuadra: sembrada distinta de cosechada más siniestrada | Tratarlos aparte; la alfalfa es perenne |
| Rendimientos repetidos | Uno de cada cuatro rendimientos es idéntico al de otro municipio (notebook 02) | Declararlo como limitación: pueden estar asignados por zona |
| Cambio anual del rendimiento | Con riego, cambio mediano anual de 0.7 % a 1.5 %; en temporal, 15 % en 2022 y 5 % en 2023 (notebook 02; solo 2021 a 2023, en tonelada y sin perennes) | La línea base "repetir el último año" será difícil de superar, sobre todo con riego |
| Siniestros | 87 % de los registros de cultivos de ciclo en tonelada de 2021 a 2023 no tiene ninguno (89.3 % con 2024; 92.6 % con todos los registros de Hidalgo de 2021 a 2024); en Hidalgo el temporal de cultivos de ciclo perdió 12 % de la superficie en 2023 (10.0 % con perennes), unas cuatro veces lo de 2021 o 2022 | Un riesgo de 0 % significa "sin pérdidas registradas", no "sin riesgo" |
| Alfalfa verde | 43 municipios, 215 filas (172 de 2021 a 2024), 0 siniestros en 2021 a 2024; cambio mediano de 0.98 % con 2022 y 2023, y 0.76 % con 2022 a 2024 | No se modela pérdida para alfalfa |
| Historial disponible | Para los objetivos 2022 a 2024, 2,352 de 2,597 filas con cosecha (cultivos de ciclo, en tonelada, sin alfalfa) tienen año anterior con cosecha (91 %; cifra de la revisión del agente). El 77 % anterior (3,199 de 4,162) incluía 2021 y 2025 | Las demás quedan fuera del entrenamiento y se cuentan |
| Precipitación | 8,160 registros de 133 estaciones, solo el 2 de junio de 2025 hasta las 18:20; sin coordenadas ni municipio | No usar para entrenar; buscar un histórico |
| Integridad | Los seis CSV originales tienen huellas SHA-256 registradas en `docs/` | `data/raw/` no se modifica nunca |

## Reglas de datos y transformaciones

Las transformaciones se deciden con los años de entrenamiento y se aplican igual a validación y prueba. Ninguna se ajusta mirando 2024 o 2025.

1. **División temporal, no aleatoria.** Entrenamiento: objetivos 2022 y 2023. Validación: 2024. Prueba: 2025, que se abre una sola vez al final.
2. **Sin fuga de información.** Para estimar el año A solo se usan variables de años anteriores a A. Quedan prohibidas, del mismo año, Sembrada, Cosechada, Siniestrada, Volumen, Valor, Precio y Rendimiento.
3. **Ajuste solo con entrenamiento.** Escaladores, codificadores, límites de atípicos y medianas se calculan con entrenamiento (`Pipeline` y `ColumnTransformer`, como en el curso).
4. **Lectura.** `encoding="latin-1"` y `thousands=","`. Los CSV de `data/raw/` no se modifican; el cuidado se verifica con las huellas SHA-256.
5. **Agrupar por clave.** Anio, Idestado, Idmunicipio, Idciclo, Idmodalidad, Idcultivo e Idunidadmedida. Rendimiento = Volumen / Cosechada; Precio = Valor / Volumen.
6. **Filas sin cosecha.** Rendimiento vacío, no 0. No entran al modelo de rendimiento; sí cuentan para el riesgo.
7. **Precio inválido.** Menos de 50 pesos por tonelada: precio vacío y marca `precio_invalido`.
8. **Objetivos en logaritmo.** Rendimiento y precio se modelan como log(valor / valor del año anterior). Con `log1p` el sesgo del rendimiento baja de 4.0 a 0.55, pero esa cifra es la del rendimiento mismo; el sesgo del objetivo de esta regla, con el alcance de la regla 13 y objetivos 2022 y 2023, es −3.07 (riego −0.58; temporal −2.28; cifra de la revisión del agente). La escala de aceptación es el MAE en logaritmo (ver Decisiones del equipo).
9. **Atípicos.** Se marcan por el criterio del rango intercuartílico dentro de cada cultivo y modalidad, y se conservan. Un atípico es un candidato, no un error.
10. **Categóricas.** Cultivo (con "otros") y modalidad en one-hot con `handle_unknown="ignore"`. El municipio no va en one-hot: se usa su historial.
11. **Escalado.** `StandardScaler` para modelos lineales, Ridge y Lasso. Random Forest no lo necesita.
12. **Filas sin año anterior.** Quedan fuera del entrenamiento y se reporta cuántas son.
13. **Unidad y tipo de cultivo.** Solo tonelada. Perennes fuera, excepto la alfalfa verde, que es cultivo del equipo.
14. **Modalidades por separado.** Nunca un promedio de riego y temporal.
15. **Reproducibilidad.** `random_state=42`; notebooks que corren completos con *Restart & Run All*; salidas limpias.

## Los tres modelos y sus criterios de aceptación

Un modelo se acepta solo si supera a su línea base en validación (2024). Si no la supera, el sistema usa la línea base y el reporte lo dice.

|  | Rendimiento | Precio | Pérdida |
| --- | --- | --- | --- |
| Tipo | Regresión | Regresión | Clasificación |
| Objetivo | log(rendimiento / rendimiento del año anterior) | log(precio / precio del año anterior) | Superficie siniestrada de al menos 20 % de la sembrada |
| Alcance | Cultivos anuales en tonelada, más alfalfa verde | Mismo alcance | Solo maíz de temporal |
| Línea base 1 | Repetir el último año | Repetir el último año | Frecuencia histórica de pérdida |
| Línea base 2 | Promedio histórico | Mediana de los últimos 3 precios disponibles | Predecir siempre la clase más frecuente |
| Modelos a comparar | Ridge, Lasso, Random Forest | Ridge, Lasso, Random Forest | Regresión logística y Random Forest, con `class_weight="balanced"` |
| Métricas | MAE y RMSE, en total y por cultivo | MAE y RMSE, en total y por cultivo | Recall, precisión, F1 y matriz de confusión |
| Se acepta si | MAE en log menor que el de las dos líneas base, y no más de 5 % peor en t/ha que la mejor línea base de esa escala (solo maíz grano y alfalfa verde). Se evalúa por grupo | Igual | Recall de la clase "pérdida" mayor que el de la línea base, sin precisión cercana a cero |

Reglas comunes a los tres:

- El R² global no se usa como criterio: separar cultivos basta para que salga alto.
- La prueba de 2025 se corre una vez, con el modelo ya elegido, y su resultado se reporta aunque sea malo.
- En pérdida, 2024 tiene 0 casos positivos de 105 en maíz de temporal de Hidalgo, así que el recall no se puede calcular con ese año. Cómo validar este modelo es una decisión pendiente.
- Un prototipo preliminar de Ridge y Random Forest no tiene código en el repositorio y su resultado no se usa como evidencia. La comparación contra las líneas base se hace en la fase de Modelos, con código versionado.
- Los umbrales numéricos finos se fijan en la fase de Modelos con el equipo, antes de comparar modelos y antes de abrir 2025.

## Índice de viabilidad y salida de la API

La viabilidad es un índice de 0 a 100 por cultivo, modalidad y municipio. Es una propuesta pendiente de confirmación del equipo (T-13) y no se presenta como definitiva.

| Componente | Qué mide | Fuente |
| --- | --- | --- |
| Ingreso esperado | Rendimiento esperado × precio esperado, por hectárea | Modelos 1 y 2, o su línea base |
| Riesgo de pérdida | Probabilidad de siniestro de al menos 20 % | Modelo 3 o frecuencia histórica |
| Estabilidad | Variabilidad del rendimiento entre años | Historial |
| Historial | Años de registro que respaldan el cálculo | Conteo de años |

- Los pesos se fijarán en `configs/proyecto.yaml` cuando el equipo confirme el índice (T-13) y se publicarán con el resultado. Hoy no existen en ese archivo.
- Sin datos de costos, el ingreso por hectárea no es ganancia. Mientras T-03 no entregue costos con fuente, la salida lo dice así.
- Un riesgo de 0 % se muestra como "sin pérdidas registradas".
- Cada resultado incluye el número de años de historial y un aviso cuando son pocos.
- La salida de `/predict` es un JSON con: cultivo, modalidad, municipio, rendimiento esperado, precio esperado, riesgo, índice, componentes, años de historial, avisos y si se usó el modelo o la línea base. El texto en lenguaje natural se redacta solo a partir de ese JSON y no agrega cifras.

## Criterios de aceptación por fase

Las fechas y tareas vienen del cronograma actualizado (T-01 a T-23). Una fase se cierra cuando se cumplen sus criterios, no cuando llega su fecha. Los criterios por tarea se afinan en el cronograma; aquí se fija lo que no puede faltar.

| Fase | Fechas | Tareas | Se cierra cuando |
| --- | --- | --- | --- |
| 1. Datos y base | 2 al 17 de diciembre de 2026 | T-01 a T-08 | Datos limpios y auditados con las reglas de este documento; división temporal y líneas base calculadas; pruebas de fuga de información pasando; `pytest` y `ruff` sin errores en un clon limpio |
| 2. Modelos | 21 de diciembre al 3 de enero de 2027 | T-09 a T-13 | Los tres modelos comparados con su línea base en validación con tabla de decisión; índice de viabilidad definido; punto de control del 3 de enero |
| 3. Integración | 4 al 15 de enero | T-14 a T-18 | Endpoint `/predict` con la salida JSON de este documento; la interfaz y los sensores muestran datos sin entrenar con ellos; costos incorporados si T-03 los entregó |
| 4. Cierre | 18 al 25 de enero | T-19 a T-23 | Prueba 2025 corrida una sola vez; congelamiento de código el 24 de enero a las 18:00; presentación el 25 de enero con limitaciones declaradas |

Criterios que valen en todas las fases:

- Cada entrega se puede reproducir desde un clon limpio siguiendo el README.
- Cada cifra de un reporte indica de qué datos y años sale.
- Una tarea no cuenta como terminada si su prueba automática no existe o no pasa.

## Prácticas de código y del curso

El método es el del curso `ml-course` (actividad de regresión de mpg) y las reglas del repositorio ml-course en su `AGENTS.md`.

1. **Orden de trabajo en cada notebook:** exploración, decidir columnas, dividir datos, atípicos, `ColumnTransformer` y `Pipeline`, modelos, validación cruzada, prueba una sola vez, conclusiones.
2. **Tabla de decisiones** al final de cada notebook: situación, decisión y por qué.
3. **Ajustar solo con entrenamiento.** Nada se calcula con validación o prueba.
4. **Notebooks reproducibles:** *Restart & Run All*, `random_state=42`, salidas limpias.
5. **Lógica en `src/`, notebooks para explicar.** Lo que se reutiliza va en módulos con pruebas en `tests/`.
6. **Pruebas primero** para lo crítico: sin fuga de información, mismos resultados con la misma semilla, columnas esperadas, datos originales intactos.
7. **Datos:** `data/raw/` no se toca; `data/interim/` y `data/processed/` no se versionan.
8. **Calidad:** `pytest`, `ruff check .` y `ruff format --check .` pasan antes de dar algo por terminado.
9. **Git:** no hacer commit ni push sin que se pida; nada de credenciales ni claves en el repositorio.
10. **Idioma:** explicaciones y reportes en español, claros para quien no es especialista.

## Roles de los agentes y reglas anti-desvío

Hay dos roles separados. Quien construye no se califica a sí mismo: el revisor verifica y el ingeniero implementa.

|  | Agente de VS Code | Claude en el chat |
| --- | --- | --- |
| Rol | Ingeniero de ML júnior que implementa esta especificación | Revisor independiente y auditor de requisitos |
| Hace | Código, notebooks, pruebas y reportes de una fase a la vez | Revisa lo entregado contra este documento, recalcula cifras y señala desvíos |
| No hace | Cambiar alcance, métricas, división de datos o criterios; commit o push sin que se pida | Aprobar un trabajo sin verificarlo; escribir el código que luego revisa |
| Empieza por | Leer este documento, `AGENTS.md` y el README | Leer este documento y el reporte del agente |
| Entrega | Reporte en el formato de abajo | Veredicto: aprobado, aprobado con cambios o rechazado, con la causa |

Reglas anti-desvío para el agente de VS Code:

1. Trabaja una fase y una tarea a la vez, y se detiene al terminar para pedir revisión.
2. Si algo no está en este documento, pregunta. No lo agrega por su cuenta.
3. No agrega cultivos, estados, variables, modelos ni fuentes de datos que no estén aquí.
4. No cambia un criterio de aceptación para que el resultado pase.
5. No mira 2025 antes de la prueba final.
6. No inventa datos, costos ni lluvia, y no rellena un faltante con un supuesto sin avisar.
7. Reporta el resultado real, aunque sea que el modelo no supera su línea base.
8. Reescribe en el reporte cualquier desviación que tuvo, aunque la haya corregido.

Formato del reporte de cada tarea:

- Qué se hizo y en qué archivos.
- Qué criterios de este documento se cumplen y cuáles no, con la evidencia.
- Cifras clave y de qué datos y años salen.
- Decisiones que tomó y por qué.
- Dudas que necesitan respuesta del equipo.
- Comandos para repetir las pruebas.

## Límites a declarar y decisiones pendientes

Lo que el proyecto no puede afirmar debe decirse en la presentación y en la salida de la API.

**Límites**

- No hay costos de producción en los datos: el ingreso por hectárea no es ganancia.
- No hay lluvia histórica utilizable: el archivo solo cubre el 2 de junio de 2025.
- Los rendimientos de riego parecen asignados por zona y cambian poco de un año a otro, así que un modelo difícilmente supera a "repetir el último año".
- 2021 publica solo 82 cultivos, contra 324 en 2022, y el historial es corto: cinco años.
- Los datos son de cierre agrícola por municipio, no por parcela.
- La lista de municipios del Valle del Mezquital es provisional.

**Decisiones pendientes**

| Decisión | Quién | Estado |
| --- | --- | --- |
| Quién entrena los modelos: Diego (T-06) o el trabajo ya hecho en el repositorio | Equipo | Pendiente |
| Confirmar el índice de viabilidad y sus pesos | Equipo | Pendiente |
| Confirmar los municipios del Valle del Mezquital | Equipo | Pendiente |
| Fuente de costos de producción (T-03) | Eduardo García | Pendiente |
| Fuente de lluvia histórica: estaciones diarias del SMN o CHIRPS | Equipo | Pendiente |
| Evaluación sin jitomate y comparación con costos | Equipo | Aplazada |
| Texto original de los criterios del cronograma | Luis Angel | Pendiente |
| Propuesta: tratar la pérdida como dato descriptivo (historial de pérdidas por municipio y cultivo) y no como modelo predictivo, hasta contar con una fuente de lluvia | Equipo | Propuesta pendiente |

**Contradicciones de este documento, detectadas en la revisión del 14 de diciembre.** El agente se detiene en ellas hasta que el equipo decida. Las contradicciones 2 a 6 se resolvieron el 14 de diciembre de 2026 (ver Decisiones del equipo); la 1, validación del modelo de pérdida, sigue pendiente.

1. **Validación del modelo de pérdida.** En maíz de temporal de Hidalgo, los casos con pérdida de 20 % o más fueron 8 de 106 en 2021, 30 de 105 en 2022, 37 de 104 en 2023 y 0 de 105 en 2024. Con 0 positivos en 2024 no hay recall. Validar con 2023 contradice la división de la sección Reglas de datos y transformaciones, que lo pone en entrenamiento. Todos los casos son de Primavera-Verano.
2. **Variable objetivo.** El sesgo citado corresponde al rendimiento con `log1p`, no al cambio logarítmico respecto al año anterior. Falta decidir la escala del MAE y de las líneas base.
3. **Alcance de cultivos.** La sección Pregunta y alcance dice maíz grano y alfalfa; la sección Los tres modelos dice cultivos anuales en tonelada más alfalfa. Tampoco está decidido si riego y temporal van en modelos distintos o en uno con la modalidad como variable.
4. **Numeración de fases.** Este documento usa las fases 1 a 4 del cronograma; el commit cec1357 habla de "fases 0 a 2", el código usa "fase 2" y "fase 3", y docs/FASE\_1\_PREPARACION\_ENTORNO.md usa la numeración anterior. Hay que fijar una sola.
5. **Salidas de los notebooks.** Los notebooks 02 y 02b están guardados con salidas; falta decidir si deben quedar sin ellas.
6. **Ubicación del documento.** Está en docs/ pero sin versionar en git y con el nombre "(1)". Falta versionarlo y darle un nombre estable. Ubicación: `docs/`.

## Decisiones del equipo

Aprobadas por Luis Angel Gonzalez el 14 de diciembre de 2026, tras el cierre de la fase 1. Valen hasta que el equipo las cambie y se anota aquí.

1. **Escala de aceptación.** La métrica principal es el MAE en logaritmo. t/ha y pesos por tonelada se reportan solo para maíz grano y alfalfa verde. Un modelo se acepta si gana en log y no es claramente peor en la otra escala.
2. **Alcance de modelos.** Un solo modelo con la modalidad como variable, con métricas por separado para riego y temporal y por cultivo del equipo. El maíz se juzga por modalidad. La alfalfa verde va marcada aparte por ser perenne.
3. **Variables.** Las siete medidas del año previo, dos resúmenes del historial (sin los años de historial, retirados el 15 de diciembre), más cultivo, modalidad y ciclo. El municipio no entra en one-hot.
4. **Filas sin año anterior.** Quedan fuera. Usar un rendimiento más antiguo es un experimento futuro que debe aprobar el equipo.
5. **Numeración de fases.** Se usa la del cronograma, 1 a 4.
6. **Salidas de notebooks.** Se limpian las de 01, 02 y 02b, y se conserva una copia HTML ejecutada de cada notebook de resultados.
7. **Fuera de alcance.** Agrupamiento de municipios.

**Decisiones añadidas el 15 de diciembre de 2026.**

- **Umbral de "claramente peor".** Más de 5 % de MAE por encima de la mejor línea base en la otra escala (t/ha o pesos por tonelada). Se fijó antes de ver resultados de modelos.
- **Aceptación por grupo.** Cada grupo (total, riego, temporal, maíz por modalidad y alfalfa verde) se acepta o se rechaza por separado, con el criterio completo. El sistema usa el modelo donde se aceptó y la línea base en el resto.
- **Resultado de la fase 2 con datos hasta 2024.** Ningún modelo de rendimiento ni de precio se acepta; el sistema usa las líneas base.

* **Un candidato por medida.** Se elige un solo candidato por medida, el de menor MAE en log total en la validación de 2024. La regla se fijó antes de ver resultados de modelos. La aceptación por grupo aplica a ese candidato y no permite escoger otro modelo por grupo.
* **Línea base del sistema.** Repetir el último año, tanto para rendimiento como para precio.
* **Años de historial.** Se retira como variable. No se vuelve a correr la comparación en 2024 por este cambio.

**Decisiones añadidas el 17 de diciembre de 2026.**

- **Experimentos con Random Forest.** Los notebooks 07a (rendimiento) y 07b (pérdida) son exploratorios y no cambian el sistema ni el criterio de aceptación. En 07a el bosque no se acepta en ningún grupo en la validación de 2024: su MAE en log total es 0.101 y el del promedio histórico, 0.094.
- **Propuesta pendiente del equipo: pérdida como dato descriptivo.** Hasta contar con una fuente de lluvia, mostrar el historial de pérdidas por municipio y cultivo en lugar de un modelo predictivo. Razón, según 07b: entre los municipios con pérdida en al menos la mitad de los años anteriores, volvieron a perder 0 de 8 en 2022, 28 de 36 en 2023 y 0 de 28 en 2024; ni el bosque ni la frecuencia histórica son estables entre años. No es una decisión hasta que el equipo la apruebe.

**API v0, decisiones del 15 de diciembre de 2026.**

- **Alcance de la v0.** Cinco rutas: salud, cultivos, municipios, predicción y ranking, con Swagger en `/docs`. Sirve la línea base "repetir el último año"; no usa ningún modelo.
- **Año estimado.** 2025, con datos hasta 2024. Pasa a 2026 solo después de la prueba final.
- **Índice de viabilidad.** Fuera de la v0: la salida lo trae vacío con una nota. El ingreso por hectárea lleva la leyenda "no es ganancia: no incluye costos".
- **Dato del año anterior en el sistema.** Si falta el año exacto, la API usa el más reciente con cosecha y avisa de qué año es. Esto vale solo para la API: en el entrenamiento esas filas siguen fuera (decisión 4).

## Registro de revisiones

| Fecha | Cambio |
| --- | --- |
| 14 de diciembre de 2026 | Primera versión completa. |
| 14 de diciembre de 2026 | Revisión del agente de VS Code: nueve cifras corregidas o acotadas con sus datos de origen, tres reglas ajustadas y seis contradicciones registradas como decisiones del equipo. Alcance, modelos, criterios y fechas no cambiaron. |
| 14 de diciembre de 2026 | La cifra de 0.7 % de cambio mediano de la alfalfa de la versión inicial no se pudo reproducir con 2021 a 2024 y pudo haber usado 2025, el año de prueba. Se sustituyó por 0.98 % y 0.76 %. También se retiró el prototipo de Ridge y Random Forest, que no tenía código que lo respaldara. |
| 15 de diciembre de 2026 | Resultado de la fase 2 con datos hasta 2024 (ningún modelo de rendimiento ni de precio se acepta). Decisiones registradas: escala log, umbral de 5 %, aceptación por grupo, un candidato por medida, línea base "repetir el último año" y retiro de los años de historial como variable. Criterio de aceptación de los modelos actualizado. |
| 17 de diciembre de 2026 | Se registran los experimentos con Random Forest (07a y 07b), la propuesta pendiente sobre la pérdida y cuatro aclaraciones para que el documento coincida con el código: alcance de cultivos, mediana de precio, pesos del índice y regla del candidato por medida. |
