# AgroYield — ¿Qué cultivo me conviene considerar?

Proyecto de Machine Learning para comparar cultivos en Hidalgo. El usuario elige
municipio, ciclo y modalidad, y el sistema muestra para cada cultivo su rendimiento
esperado, su riesgo histórico, su valor estimado por hectárea y cuántos años de
historial lo respaldan. Es apoyo para decidir, no una orden de qué sembrar.
**Estado actual: fase 2 (Modelos). Ridge, Lasso y Random Forest no superaron a las líneas
base en 2024 y no se acepta ninguno. La línea base del sistema, para rendimiento y para
precio, es repetir el último año. Falta el modelo de pérdida.**

## Fuentes de datos

| Archivo | Tipo | Granularidad | Columnas esperadas |
|---|---|---|---|
| `data/raw/Cierre_agricola_mun_2021.csv` … `2025.csv` | Agrícola | Municipal / anual | `Anio, Idestado, Nomestado, Idddr, Nomddr, Idcader, Nomcader, Idmunicipio, Nommunicipio, Idciclo, Nomcicloproductivo, Idmodalidad, Nommodalidad, Idunidadmedida, Nomunidad, Idcultivo, Nomcultivo, Sembrada, Cosechada, Siniestrada, Volumenproduccion, Rendimiento, Preciomediorural, Valorproduccion` |
| `data/raw/PRECIPITACION_HORA.csv` | Meteorológico | Cada 10 minutos (nominal) / estación | `estacionID, fecha, Precipitacion` |

Los encabezados reales fueron verificados y **coinciden** con los esperados.
Los archivos originales están en `data/raw/` y no deben modificarse; sus huellas
SHA-256 figuran en `docs/FASE_1_PREPARACION_ENTORNO.md`. `.gitattributes` impide
que git convierta sus finales de línea. Las carpetas `data/interim/` y
`data/processed/` quedan disponibles para uso futuro.

**Codificación.** Los CSV agrícolas no son UTF-8: son compatibles con ISO-8859-1
(Latin-1), por lo que al leerlos con pandas hay que indicar `encoding="latin-1"`.
El de precipitación es ASCII.

**Cobertura de la precipitación.** Pese a su nombre, `PRECIPITACION_HORA.csv` no
es horario ni histórico: contiene 8,160 registros de 133 estaciones, del
2025-06-02 00:00 al 2025-06-02 18:20, con una lectura cada 10 minutos en el
97.8 % de los casos.

## Tecnologías

- Python 3.13 + `venv`
- pandas, NumPy
- Matplotlib, Seaborn
- scikit-learn
- FastAPI, Uvicorn
- Jupyter / ipykernel
- Pytest, Ruff

## Estructura del proyecto

```text
AgroYield/
│
├── data/
│   ├── raw/            (CSV originales; no modificar)
│   ├── interim/        (datos en proceso)
│   └── processed/      (datos listos para modelado)
├── notebooks/          (01, 02, 02b, 02c, 03, 07a y 07b; 04–06 son plantillas)
├── src/
│   ├── data/           (carga, lectura, validación)
│   ├── features/       (ingeniería de características)
│   ├── models/         (definición y entrenamiento)
│   ├── evaluation/     (métricas y evaluación)
│   └── api/            (API v0: rutas, formato de las respuestas y lógica)
├── tests/              (pytest)
├── models/             (artefactos de modelos guardados)
├── reports/
│   ├── figures/
│   └── results/
├── configs/
│   └── proyecto.yaml   (estado, municipios del Valle del Mezquital, límites)
├── docs/               (informes de cada fase)
├── .venv/              (no se versiona)
├── .gitattributes      (protege los CSV originales)
├── pyproject.toml      (configuración de Ruff y Pytest)
├── requirements.txt    (versiones fijas de todo lo instalado)
└── README.md
```

## Requisitos previos

- Windows con PowerShell
- Python 3.13 o superior (comprobar con `python --version`; si se abre Microsoft
  Store, es un alias y no una instalación real)
- Git

## Instrucciones (Windows PowerShell)

Todos los comandos se ejecutan desde la raíz del proyecto.

### 1. Crear y activar el entorno virtual

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Para salir del entorno:

```powershell
deactivate
```

Si PowerShell bloquea la activación, no es necesario activar el entorno: los
comandos siguientes llaman directamente a `.\.venv\Scripts\python.exe`. También se
puede permitir solo en la sesión actual con
`Set-ExecutionPolicy -Scope Process RemoteSigned`.

### 2. Instalar dependencias

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

`requirements.txt` fija la versión de todo lo que se instala. `httpx2`, `httpcore2` y
`truststore` solo los usan las pruebas de la API; `opentelemetry-api` la exige FastAPI.

### 3. Ejecutar Jupyter

Registrar el kernel (una sola vez por equipo) y abrir Jupyter:

```powershell
.\.venv\Scripts\python.exe -m ipykernel install --user --name agro-ml --display-name "Python (agro-ml)"
.\.venv\Scripts\python.exe -m jupyter notebook
```

Los notebooks usan el kernel **`Python (agro-ml)`**.

### 4. Generar los datos limpios

```powershell
.\.venv\Scripts\python.exe -m src.data.limpieza
```

Crea `data/interim/cierre_hidalgo.csv`, que usan los pasos siguientes. Los notebooks 01 y
02 explican cada decisión con datos de 2021 a 2024: no abren 2025 ni guardan este archivo.

### 5. Comparar cultivos

```powershell
.\.venv\Scripts\python.exe -m src.models.comparador "Ixmiquilpan" "Otoño-Invierno" "Riego"
```

Muestra el ranking, los cultivos con poco historial y los perennes. Estima con la línea
base del sistema, "repetir el último año", con la misma función que la API v0; si el
último año no tiene dato, la tabla dice de qué año sale. Solo usa años anteriores al que
se estima (`anio_a_estimar` en `configs/proyecto.yaml`). El notebook 02b explica la
primera versión, que usaba promedios, y su evaluación con 2024.

### 6. Crear la tabla de modelado y medir las líneas base

```powershell
.\.venv\Scripts\python.exe -m src.features.tabla_modelado
.\.venv\Scripts\python.exe -m src.evaluation.lineas_base
```

Necesitan el paso 4. El primero crea `data/processed/tabla_modelado.csv` (objetivos 2022
a 2024) y `data/processed/prueba_2025_sin_resultados.csv`; el segundo guarda las métricas
en `reports/results/lineas_base.csv`. Ninguno usa las medidas de 2025: el código las vacía
antes de calcular. La explicación está en el notebook 02c, que corre por su cuenta.

### 7. Comparar los modelos con las líneas base

```powershell
.\.venv\Scripts\python.exe -m src.evaluation.evaluar_modelos
```

Necesita el paso 4 y tarda cerca de un minuto. Ajusta Ridge, Lasso y Random Forest con los
objetivos 2022 y 2023, los evalúa en 2024 y guarda `metricas_modelos_2024.csv` y
`veredictos_modelos_2024.csv` en `reports/results/`. La explicación está en el notebook
`03_modelos_rendimiento_precio`.

**Experimentos con Random Forest.** Los notebooks `07a_random_forest_rendimiento` y
`07b_random_forest_perdida` explican el método paso a paso y corren por su cuenta. Son
exploratorios: no cambian el sistema ni el criterio de aceptación, y el esquema de años
del 07b es provisional. En 2024 el primero no superó a las líneas base; en 2023 el segundo
encontró menos pérdidas que la frecuencia histórica. La tabla del 07b se guarda en
`data/processed/tabla_perdida.csv` con `python -m src.features.tabla_perdida`.

### 8. Ejecutar las pruebas y el control de calidad

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
```

### 9. Arrancar la API (v0)

```powershell
.\.venv\Scripts\python.exe -m uvicorn src.api.main:app --reload
```

Necesita el paso 4: si falta `data/interim/cierre_hidalgo.csv`, no arranca y dice cómo
crearlo. Con la API encendida, abre <http://127.0.0.1:8000/docs> para verla y probarla en
Swagger (esa página necesita internet). Para detenerla, `Ctrl+C`.

| Ruta | Qué hace |
|---|---|
| `GET /salud` | Confirma que responde y qué años usa |
| `GET /cultivos`, `GET /municipios` | Catálogos con clave y nombre |
| `POST /predict` | Estima un cultivo en un municipio y una modalidad |
| `GET /ranking` | Ordena los cultivos de ciclo de un municipio por ingreso por hectárea; la alfalfa verde va aparte |

Estima 2025 con datos de 2021 a 2024: repite el último año con cosecha, tanto para el
rendimiento como para el precio, y avisa si el dato es más viejo. No usa modelos entrenados
ni las medidas de 2025. Todavía no incluye el índice de viabilidad. El ingreso por hectárea
**no es ganancia**, porque no incluye costos.

## Estado actual y fases pendientes

Fases del cronograma: **1** Datos y base, **2** Modelos, **3** Integración, **4** Cierre.

**Completado:**
- Estructura de directorios
- Entorno virtual con dependencias instaladas
- Notebooks 04–06 (plantillas con descripción)
- Configuración de Ruff y Pytest + prueba de estructura
- Kernel de Jupyter registrado
- CSV originales en `data/raw/`, con huellas SHA-256 registradas
- Informe de la preparación del entorno (fase 1) en `docs/FASE_1_PREPARACION_ENTORNO.md`
- Exploración y limpieza de los datos agrícolas (notebooks 01 y 02)
- Comparador de cultivos con promedios históricos, evaluado con 2024 (notebook 02b)
- Tabla de modelado, división temporal, pruebas contra fuga de información y líneas base
  de rendimiento y precio (notebook 02c)
- Modelos de rendimiento y precio comparados con las líneas base en 2024 (notebook
  `03_modelos_rendimiento_precio`); ninguno se aceptó
- API v0 con la línea base "repetir el último año" (sin índice de viabilidad)

**Pendiente:**
1. Modelo de pérdida: falta decidir cómo validarlo
2. Índice de viabilidad
3. Lluvia histórica de otra fuente, comparando con y sin lluvia

## Limitaciones conocidas

- Los datos agrícolas tienen granularidad **municipal y anual**.
- Los datos meteorológicos tienen granularidad nominal de **10 minutos** y están
  asociados a estaciones, identificadas solo por nombre (sin coordenadas ni
  municipio).
- La precipitación disponible cubre **menos de un día** (2025-06-02). No permite
  estudiar su relación con la producción anual 2021–2025.
- **No se ha verificado** que exista un histórico de precipitación 2021–2025 ni un
  catálogo geográfico de estaciones.
- Todavía **no se ha definido la relación geográfica** entre estaciones y
  municipios.
- El archivo de **2021 publica solo 82 cultivos** (más de 310 los demás años): que un
  cultivo falte en 2021 no significa que no se sembrara.
- No hay datos de costos: el valor por hectárea **no es ganancia**.
- Los precios son pesos de cada año, sin ajustar por inflación.
- Con promedios, el comparador **no superaba a repetir el último año** (aciertan el primer
  cultivo en 42 y 43 de 47 grupos en 2024, evaluado con un solo año). Por eso ahora
  repite el último año, la línea base del sistema.
- Uno de cada cuatro rendimientos de 2021–2023 es idéntico al de otro municipio, así
  que algunos valores podrían asignarse por zona y no medirse en cada municipio.
- La definición del Valle del Mezquital es **provisional** (DDR Mixquiahuala).
