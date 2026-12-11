"""Datos compartidos por las pruebas. Se leen una sola vez por sesión."""

import pytest

from src.data.carga import leer_cierres, leer_config
from src.data.limpieza import limpiar_cierre


@pytest.fixture(scope="session")
def config():
    return leer_config()


@pytest.fixture(scope="session")
def crudo(config):
    return leer_cierres(config["anios"])


@pytest.fixture(scope="session")
def limpio(crudo, config):
    return limpiar_cierre(crudo, config)
