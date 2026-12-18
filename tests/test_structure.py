from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_DIRS = [
    "data",
    "data/raw",
    "data/interim",
    "data/processed",
    "notebooks",
    "src",
    "src/data",
    "src/features",
    "src/models",
    "src/evaluation",
    "src/api",
    "tests",
    "models",
    "reports/figures",
    "reports/results",
    "configs",
    "docs",
]

REQUIRED_FILES = [
    "pyproject.toml",
    "requirements.txt",
    "README.md",
    ".gitattributes",
    "docs/DOCUMENTO_DE_VERDAD.md",
    "docs/FASE_1_PREPARACION_ENTORNO.md",
    "src/__init__.py",
    "src/data/__init__.py",
    "src/features/__init__.py",
    "src/models/__init__.py",
    "src/evaluation/__init__.py",
    "src/api/__init__.py",
]

NOTEBOOKS = [
    "notebooks/01_exploracion_inicial.ipynb",
    "notebooks/02_calidad_y_limpieza.ipynb",
    "notebooks/02b_comparador_historico.ipynb",
    "notebooks/02c_lineas_base.ipynb",
    "notebooks/03_modelos_rendimiento_precio.ipynb",
    "notebooks/04_analisis_meteorologico.ipynb",
    "notebooks/05_integracion_agricola_meteorologica.ipynb",
    "notebooks/06_modelado.ipynb",
    "notebooks/07a_random_forest_rendimiento.ipynb",
    "notebooks/07b_random_forest_perdida.ipynb",
]

RAW_CSVS = [
    "data/raw/Cierre_agricola_mun_2021.csv",
    "data/raw/Cierre_agricola_mun_2022.csv",
    "data/raw/Cierre_agricola_mun_2023.csv",
    "data/raw/Cierre_agricola_mun_2024.csv",
    "data/raw/Cierre_agricola_mun_2025.csv",
    "data/raw/PRECIPITACION_HORA.csv",
]


def test_directories_exist():
    missing = [d for d in REQUIRED_DIRS if not (ROOT / d).is_dir()]
    assert not missing, f"Directorios faltantes: {missing}"


def test_required_files_exist():
    missing = [f for f in REQUIRED_FILES if not (ROOT / f).is_file()]
    assert not missing, f"Archivos faltantes: {missing}"


def test_notebooks_exist():
    missing = [n for n in NOTEBOOKS if not (ROOT / n).is_file()]
    assert not missing, f"Notebooks faltantes: {missing}"


def test_raw_csvs_exist():
    missing = [c for c in RAW_CSVS if not (ROOT / c).is_file()]
    assert not missing, f"CSV originales no encontrados: {missing}"
