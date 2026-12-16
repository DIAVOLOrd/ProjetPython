import os

os.environ["LITS_DB_NAME"] = "gestion_lits_test"

import pytest

from database import connexion


@pytest.fixture(autouse=True)
def base_propre():
    connexion.initialiser_schema()
    connexion.supprimer_toutes_les_tables()
    connexion.initialiser_schema()