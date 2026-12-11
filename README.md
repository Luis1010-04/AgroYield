# AgroYield — Análisis agrícola-meteorológico con Machine Learning

Proyecto de Machine Learning para estudiar la relación entre variables agrícolas
y precipitaciones, sentando las bases para modelos predictivos futuros.
**Estado actual: solo infraestructura; no hay modelos ni transformaciones de datos.**

## Fuentes de datos

| Archivo | Tipo | Granularidad | Columnas esperadas |
|---|---|---|---|
| `data/Cierre_agricola_mun_2021.csv` … `2025.csv` | Agrícola | Municipal / anual | `Anio, Idestado, Nomestado, Idddr, Nomddr, Idcader, Nomcader, Idmunicipio, Nommunicipio, Idciclo, Nomcicloproductivo, Idmodalidad, Nommodalidad, Idunidadmedida, Nomunidad, Idcultivo, Nomcultivo, Sembrada, Cosechada, Siniestrada, Volumenproduccion, Rendimiento, Preciomediorural, Valorproduccion` |
| `data/PRECIPITACION_HORA.csv` | Meteorológico | Horario / estación | `estacionID, fecha, Precipitacion` |

Los encabezados reales fueron verificados y **coinciden** con los esperados.
Los archivos originales viven directamente en `data/` (no en `data/raw/`); se
conservan intactos en esa ubicación. Las carpetas `data/raw/`, `data/interim/`
y `data/processed/` quedan disponibles para uso futuro.

## Tecnologías

- Python 3.13 + `venv`
- pandas, NumPy
- Matplotlib, Seaborn
- scikit-learn
- Jupyter / ipykernel
- Pytest, Ruff

## Estructura del proyecto

```text
AgroYield/
│
├── data/
│   ├── raw/            (destino futuro de originales; vacío)
│   ├── interim/        (datos en proceso)
│   ├── processed/      (datos listos para modelado)
│   └── *.csv           (originales, en su ubicación actual)
├── notebooks/          (01–05)
├── src/
│   ├── data/           (carga, lectura, validación)
│   ├── features/       (ingeniería de características)
│   ├── models/         (definición y entrenamiento)
│   └── evaluation/     (métricas y evaluación)
├── tests/              (pytest)
├── models/             (artefactos de modelos guardados)
├── reports/
│   ├── figures/
│   └── results/
├── configs/
├── .venv/
├── pyproject.toml      (configuración de Ruff y Pytest)
├── requirements.txt    (versiones instaladas)
└── README.md
```

## Instrucciones (Windows PowerShell)

### 1. Crear y activar el entorno virtual

```powershell
cd C:\Users\LOQ\Documents\repos\AgroYield
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Si PowerShell bloquea la activación:
`Set-ExecutionPolicy -Scope Process RemoteSigned`

### 2. Instalar dependencias

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. Ejecutar Jupyter

```powershell
.\.venv\Scripts\python.exe -m jupyter notebook
```

El kernel **`Python (agro-ml)`** ya está registrado y puede seleccionarse en
cada notebook.

### 4. Ejecutar las pruebas

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
```

## Estado actual y fases pendientes

**Completado:**
- Estructura de directorios
- Entorno virtual con dependencias instaladas
- Notebooks 01–05 (plantillas con descripción)
- Configuración de Ruff y Pytest + prueba de estructura
- Kernel de Jupyter registrado

**Pendiente (fases futuras):**
1. Exploración y calidad de datos
2. Análisis meteorológico
3. Investigación de la relación geográfica estación–municipio
4. Integración temporal y geográfica de ambas fuentes
5. Definición de la variable objetivo
6. Ingeniería de características y modelado

## Limitaciones conocidas

- Los datos agrícolas tienen granularidad **municipal y anual**.
- Los datos meteorológicos tienen granularidad **horaria** y están asociados a
  estaciones.
- Todavía **no se ha definido la relación geográfica** entre estaciones y
  municipios.
- Todavía **no se ha definido la variable objetivo** del modelo.
- La **integración temporal y geográfica** está pendiente de investigación.
- Los CSV originales no se han movido a `data/raw/`; permanecen en `data/`.
