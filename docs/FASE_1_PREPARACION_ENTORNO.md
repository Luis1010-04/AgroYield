# Fase 1 — Preparación del entorno

> **Numeración de fases.** Desde el 2026-12-14 se usa la del cronograma: 1 Datos y
> base, 2 Modelos, 3 Integración y 4 Cierre. Este informe cubre solo la preparación
> del entorno, que es una parte de la fase 1; no significa que toda la fase 1 esté
> cerrada.

Fecha de cierre: 2026-12-10. Estado: **completada, pendiente de revisión**.
Los cambios del cierre están preparados en el índice de git, sin commit ni push.

**Advertencia principal:** la precipitación disponible cubre menos de un día
(2025-06-02). No impide cerrar esta fase, pero con ese archivo no se puede
estudiar la relación con la producción agrícola anual 2021–2025.

## A. Entorno

| Elemento | Resultado |
|---|---|
| Python | 3.13.17 (64 bits) |
| Intérprete base | `%LOCALAPPDATA%\Programs\Python\Python313\python.exe` |
| Entorno virtual | `.venv`, funcional y aislado de los paquetes globales |
| Método de instalación | Python ya estaba instalado; no se instaló nada en este cierre |

El alias de Microsoft Store también existe en el equipo, pero `.venv` usa la
instalación real.

## B. Dependencias

| Paquete | Versión | Paquete | Versión |
|---|---|---|---|
| pandas | 3.1.2 | jupyter | 1.1.1 |
| numpy | 2.5.5 | ipykernel | 7.4.0 |
| matplotlib | 3.11.2 | pytest | 9.2.0 |
| seaborn | 0.13.2 | ruff | 0.17.7 |
| scikit-learn | 1.10.0 | | |

- Las bibliotecas se importan sin errores y `pip check` no encuentra conflictos.
- `requirements.txt` coincide con lo instalado, incluidas las dependencias
  indirectas.

## C. Estructura

**Creado en este cierre**

- `.gitattributes`: evita que git convierta los finales de línea de los CSV.
- `.gitkeep` en `configs/`, `data/interim/`, `data/processed/`, `models/`,
  `reports/figures/` y `reports/results/`, porque git no guarda carpetas vacías.
- `docs/` y este informe.

**Modificado**

- `README.md`: ubicación, frecuencia, cobertura y codificación de los datos;
  requisitos previos, `deactivate`, registro del kernel y limitaciones.
- `tests/test_structure.py`: nuevas rutas de los CSV; ahora exige también `docs/`,
  este informe y `.gitattributes`. `test_raw_csvs_untouched_in_place` pasó a
  llamarse `test_raw_csvs_exist`, porque solo comprueba que los archivos existan.

**Movido:** los seis CSV, de `data/` a `data/raw/`.

**Conservado sin cambios:** `src/`, los cinco notebooks, `pyproject.toml`,
`requirements.txt`, `.gitignore` y `openspec/`. No se eliminó ningún archivo.

## D. Jupyter

- Kernel registrado: `agro-ml`, visible como «Python (agro-ml)». Se inició y
  ejecutó código con el intérprete de `.venv`.
- Notebooks: `01_exploracion_inicial`, `02_calidad_y_limpieza`,
  `03_analisis_meteorologico`, `04_integracion_agricola_meteorologica` y
  `05_modelado`. Cada uno contiene solo la celda Markdown de propósito.
  Desde el 2026-12-15 los tres últimos llevan los números 04, 05 y 06, porque el 03
  es el notebook de modelos.

## E. Calidad

| Comprobación | Proyecto | Clon limpio |
|---|---|---|
| `pytest` | 4 pruebas superadas | 4 pruebas superadas |
| `ruff check .` | Sin problemas | Sin problemas |
| `ruff format --check .` | Sin cambios pendientes | Sin cambios pendientes |
| SHA-256 de los seis CSV | Coinciden | Coinciden |

Antes del cierre, la prueba de estructura fallaba en un clon limpio por siete
carpetas faltantes.

**Alcance de la validación.** Como no se hizo commit, el clon se construyó con el
contenido del índice de git. Se ejecutó con el `.venv` del proyecto: no se probó
una instalación desde cero a partir de `requirements.txt`.

Los comandos para repetir las comprobaciones están en `README.md`.

## F. Datos

Están los seis archivos esperados, sin faltantes ni adicionales, todos en
`data/raw/`. Sus encabezados coinciden con las columnas previstas.

| Archivo | Fuente | Tamaño (bytes) | Líneas, con encabezado | Codificación | Fin de línea |
|---|---|---|---|---|---|
| `Cierre_agricola_mun_2021.csv` | Agrícola | 4,649,328 | 28,742 | ISO-8859-1 | CRLF |
| `Cierre_agricola_mun_2022.csv` | Agrícola | 6,032,570 | 37,556 | ISO-8859-1 | CRLF |
| `Cierre_agricola_mun_2023.csv` | Agrícola | 6,678,816 | 38,697 | ISO-8859-1 | CRLF |
| `Cierre_agricola_mun_2024.csv` | Agrícola | 5,959,152 | 36,993 | ISO-8859-1 | CRLF |
| `Cierre_agricola_mun_2025.csv` | Agrícola | 5,771,963 | 35,903 | ISO-8859-1 | CRLF |
| `PRECIPITACION_HORA.csv` | Meteorológica | 274,001 | 8,161 | ASCII | LF |

### Integridad

Huellas SHA-256 calculadas en `data/`, antes de mover los archivos, y de nuevo en
`data/raw/`, después de moverlos. **Las seis coinciden.**

| Archivo | SHA-256 (antes y después) |
|---|---|
| `Cierre_agricola_mun_2021.csv` | `1f03b2f405c18ea00b63766f9732c7ed2f944b589e815ba6492c723e9b2cb65b` |
| `Cierre_agricola_mun_2022.csv` | `745f5189592446aa4348ffeba2780fd858f7071aef8dfd338414abbf2bc46162` |
| `Cierre_agricola_mun_2023.csv` | `30b3e90714d646821a6320645681b18e8e8fdbba8b88f59d4b5904b23acf4bf6` |
| `Cierre_agricola_mun_2024.csv` | `cffa7d638d74b4fc18966154c411ff207530d8be962abc9e311d2b08f3ffbb11` |
| `Cierre_agricola_mun_2025.csv` | `1f72e2b0cde3aeb1cac40c205054ce662d65c5f4655831b997bf66c626650243` |
| `PRECIPITACION_HORA.csv` | `747b9793e7bdfec871e986e3292b05b75b6c06096c924e55d73c298ea0d3b542` |

Para volver a comprobarlas en PowerShell:

```powershell
Get-FileHash data\raw\*.csv -Algorithm SHA256
```

No hay una huella de la descarga original, así que estas son la referencia a
partir del 2026-12-10.

### Copias guardadas en git

El commit inicial (`19b896c`) guardó los cinco CSV agrícolas con finales de línea
LF en lugar de CRLF. Era la única diferencia, y los archivos en disco no se vieron
afectados. El índice ya contiene copias idénticas al disco. El repositorio remoto
conservará las versiones anteriores hasta que se haga commit y push.

### Cobertura de la precipitación

- 8,160 registros de 133 estaciones, del 2025-06-02 00:00 al 2025-06-02 18:20.
- Frecuencia nominal de 10 minutos: es el intervalo del 97.8 % de las lecturas
  consecutivas de cada estación. El resto presenta huecos u horarios irregulares.
- Las estaciones tienen entre 1 y 75 registros.

## Limitaciones conocidas

- Los datos agrícolas tienen granularidad municipal y anual.
- Los datos meteorológicos tienen granularidad nominal de 10 minutos, no horaria,
  y están asociados a estaciones identificadas solo por nombre.
- No se ha verificado que exista un histórico de precipitación 2021–2025 ni un
  catálogo geográfico de estaciones.
- No está definida la relación geográfica entre estaciones y municipios.
- No está definida la variable objetivo.
- La integración temporal y geográfica está pendiente.
- La estrategia de evaluación temporal deberá definirse antes de entrenar modelos.

## G. Criterios de aceptación

- [x] El directorio raíz fue identificado y respetado.
- [x] Python está instalado y el intérprete fue verificado.
- [x] Existe un entorno virtual `.venv` funcional.
- [x] Las dependencias aprobadas están instaladas dentro del entorno.
- [x] `requirements.txt` registra las versiones instaladas.
- [x] `pyproject.toml` contiene configuración básica.
- [x] Jupyter reconoce el kernel del proyecto.
- [x] Los cinco notebooks iniciales existen.
- [x] La estructura modular de `src/` está preparada.
- [x] Pytest se ejecuta correctamente.
- [x] Ruff se ejecuta correctamente.
- [x] El inventario de CSV está documentado.
- [x] `README.md` contiene instrucciones reproducibles (instalación desde cero sin
  probar; ver sección E).
- [x] El informe de Fase 1 está documentado.
- [x] Los CSV originales permanecen intactos.
- [x] No se realizaron tareas de fases posteriores.

## H. Siguientes pasos de la fase 1

Actividades recomendadas al cerrar este informe (2026-12-10). En ese momento ninguna
se había iniciado y ambas requerían autorización.

1. **Auditar los datos agrícolas:** tipos, nulos, duplicados, claves, unidades de
   medida y consistencia entre años. Puede empezar con los archivos actuales.
2. **Verificar la fuente meteorológica:** comprobar si existen un histórico de
   precipitación 2021–2025 y un catálogo de estaciones con coordenadas o municipio.
   De ello depende que la integración con los datos agrícolas sea viable.
