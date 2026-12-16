from datetime import datetime, timedelta

import pytest

from controllers import simulation_controller
from database.connexion import lire
from models import (
    indisponibilite_model,
    lit_model,
    patient_model,
    sejour_model,
    service_model,
)
from models.exceptions import ErreurIntrouvable, ErreurValidation
from models.simulation_model import (
    SCENARIO_ADMISSIONS,
    SCENARIO_INDISPONIBILITE,
    SCENARIO_REOUVERTURE,
    simuler,
)

NOW = datetime(2026, 6, 15, 12, 0, 0)
TABLES = (
    "services",
    "lits",
    "patients",
    "sejours",
    "mouvements",
    "indisponibilites",
    "alertes",
)


def j(jours=0):
    return NOW + timedelta(days=jours)


@pytest.fixture
def decor():
    id_service = service_model.creer_service("Chirurgie", "Bloc", 70.0)
    lits = [lit_model.creer_lit(f"A-{i}", id_service) for i in range(4)]
    for id_lit in lits[:2]:
        sejour_model.admettre_patient(
            patient_model.creer_patient(maintenant=NOW), id_service, id_lit, j(-1), maintenant=NOW
        )
    indisponibilite_model.declarer_indisponibilite(lits[3], j(-1), None, "Travaux", maintenant=NOW)
    return id_service


def lancer(scenario, id_service, nombre, duree=None):
    return simuler(scenario, id_service, j(0), j(10), nombre, duree)


def instantane():
    return [lire(f"SELECT * FROM {table} ORDER BY 1") for table in TABLES]


def test_t14_indisponibilite_sans_modifier_les_donnees(decor):
    avant = instantane()
    resultat = lancer(SCENARIO_INDISPONIBILITE, decor, 1)
    assert resultat["initiale"]["capacite"] == 3
    assert resultat["simulee"]["capacite"] == 2
    assert resultat["difference"]["capacite"] == -1
    assert resultat["simulee"]["taux"] == 100
    assert [a[0] for a in resultat["alertes"]] == ["Occupation élevée", "Saturation"]
    assert instantane() == avant


def test_admissions_sur_toute_la_periode(decor):
    resultat = lancer(SCENARIO_ADMISSIONS, decor, 1)
    assert resultat["initiale"]["taux"] == pytest.approx(200 / 3)
    assert resultat["simulee"]["taux"] == 100
    assert resultat["difference"]["lits_occupes"] == 1


def test_admissions_avec_duree_supposee(decor):
    resultat = lancer(SCENARIO_ADMISSIONS, decor, 2, "2,5")
    assert resultat["simulee"]["lits_occupes"] == pytest.approx(2.5)
    assert resultat["simulee"]["journees_non_accueillies"] == 0


def test_admissions_au_dela_de_la_capacite(decor):
    resultat = lancer(SCENARIO_ADMISSIONS, decor, 3)
    assert resultat["simulee"]["taux"] == 100
    assert resultat["simulee"]["journees_non_accueillies"] == 20
    assert "Saturation" in [a[0] for a in resultat["alertes"]]


def test_reouverture(decor):
    avant = instantane()
    resultat = lancer(SCENARIO_REOUVERTURE, decor, 1)
    assert resultat["simulee"]["capacite"] == 4
    assert resultat["simulee"]["taux"] == 50
    assert resultat["simulee"]["lits_indisponibles"] == 0
    assert resultat["alertes"] == []
    assert instantane() == avant


def test_aucune_capacite_apres_simulation(decor):
    lit_model.actualiser_etats_lits(NOW)
    id_service = service_model.creer_service("Pédiatrie", "Enfants", 80.0)
    lit_model.creer_lit("B-1", id_service)
    resultat = lancer(SCENARIO_INDISPONIBILITE, id_service, 1)
    assert resultat["simulee"]["taux"] is None
    assert resultat["difference"]["taux"] is None


@pytest.mark.parametrize(
    "scenario, nombre", [(SCENARIO_INDISPONIBILITE, 4), (SCENARIO_REOUVERTURE, 2)]
)
def test_nombre_de_lits_impossible(decor, scenario, nombre):
    with pytest.raises(ErreurValidation):
        lancer(scenario, decor, nombre)


@pytest.mark.parametrize("nombre", ["0", "-1", "1,5", "abc", ""])
def test_nombre_invalide(decor, nombre):
    with pytest.raises(ErreurValidation):
        lancer(SCENARIO_ADMISSIONS, decor, nombre)


@pytest.mark.parametrize("duree", ["0", "-2", "abc"])
def test_duree_invalide(decor, duree):
    with pytest.raises(ErreurValidation):
        lancer(SCENARIO_ADMISSIONS, decor, 1, duree)


def test_scenario_service_et_periode_invalides(decor):
    with pytest.raises(ErreurValidation):
        lancer("Autre", decor, 1)
    with pytest.raises(ErreurIntrouvable):
        lancer(SCENARIO_ADMISSIONS, 999, 1)
    with pytest.raises(ErreurValidation):
        simuler(SCENARIO_ADMISSIONS, decor, j(1), j(1), 1)


def test_controleur(decor):
    succes, resultat = simulation_controller.simuler(
        SCENARIO_ADMISSIONS, decor, "2026-06-15 12:00:00", "2026-06-25 12:00:00", "1"
    )
    assert succes and resultat["parametres"]["service"] == "Chirurgie"
    succes, message = simulation_controller.simuler(SCENARIO_ADMISSIONS, decor, "x", "y", "1")
    assert not succes and "AAAA-MM-JJ HH:MM:SS" in message