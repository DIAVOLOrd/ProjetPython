from datetime import datetime, timedelta

import pytest

from controllers import alerte_controller, sejour_controller
from models import (
    indisponibilite_model,
    lit_model,
    patient_model,
    sejour_model,
    service_model,
)
from models.alerte_model import actualiser_alertes, lister_alertes
from utils.dates import formater_date_heure

NOW = datetime(2026, 6, 15, 12, 0, 0)


def h(heures=0):
    return NOW + timedelta(hours=heures)


def nouveau_service(nom="Chirurgie", seuil=80.0):
    return service_model.creer_service(nom, "Spécialité", seuil)


def nouveaux_lits(id_service, nombre, prefixe="A"):
    return [lit_model.creer_lit(f"{prefixe}-{i}", id_service) for i in range(nombre)]


def admettre(id_service, id_lit, quand=None):
    id_patient = patient_model.creer_patient(maintenant=NOW)
    return sejour_model.admettre_patient(
        id_patient, id_service, id_lit, quand or h(-5), maintenant=NOW
    )


def arreter(id_lit):
    indisponibilite_model.declarer_indisponibilite(id_lit, h(-1), None, "Travaux", maintenant=NOW)


def types_actifs():
    actualiser_alertes(NOW)
    return sorted(a["type_alerte"] for a in lister_alertes(actives_seulement=True))


def test_t13_depassement_du_seuil():
    id_service = nouveau_service(seuil=50.0)
    lits = nouveaux_lits(id_service, 3)
    admettre(id_service, lits[0])
    admettre(id_service, lits[1])
    assert types_actifs() == ["Occupation élevée"]
    alerte = lister_alertes()[0]
    assert alerte["id_service"] == id_service and alerte["nom_service"] == "Chirurgie"
    assert alerte["date_alerte"] == NOW
    assert "66.7 %" in alerte["description"]
    assert alerte["regle_declenchee"]


def test_seuil_atteint_sans_alerte():
    id_service = nouveau_service(seuil=50.0)
    lits = nouveaux_lits(id_service, 2)
    admettre(id_service, lits[0])
    assert types_actifs() == []


def test_saturation():
    id_service = nouveau_service(seuil=100.0)
    admettre(id_service, nouveaux_lits(id_service, 1)[0])
    assert types_actifs() == ["Saturation"]


def test_service_sans_lit_sans_alerte():
    nouveau_service()
    assert types_actifs() == []


@pytest.mark.parametrize("arretes, attendu", [(3, []), (4, ["Indisponibilité importante"])])
def test_indisponibilite_importante(arretes, attendu):
    id_service = nouveau_service()
    for id_lit in nouveaux_lits(id_service, 5)[:arretes]:
        arreter(id_lit)
    assert types_actifs() == attendu


def test_alerte_non_dupliquee_puis_resolue_puis_recreee():
    id_service = nouveau_service(seuil=100.0)
    lit = nouveaux_lits(id_service, 1)[0]
    premier = admettre(id_service, lit, h(-10))
    actualiser_alertes(NOW)
    actualiser_alertes(h(1))
    assert len(lister_alertes()) == 1
    sejour_model.enregistrer_sortie(premier, h(-2), maintenant=NOW)
    actualiser_alertes(h(2))
    assert lister_alertes(actives_seulement=True) == []
    assert lister_alertes()[0]["date_resolution"] == h(2)
    admettre(id_service, lit, h(-1))
    actualiser_alertes(h(3))
    assert len(lister_alertes()) == 2


def test_service_desactive_sans_alerte_active():
    id_service = nouveau_service(seuil=100.0)
    admettre(id_service, nouveaux_lits(id_service, 1)[0])
    assert types_actifs() == ["Saturation"]
    service_model.desactiver_service(id_service)
    assert types_actifs() == []


def test_alerte_4_sortie_incoherente():
    id_service = nouveau_service()
    lit = nouveaux_lits(id_service, 2)[0]
    id_sejour = admettre(id_service, lit)
    succes, _ = sejour_controller.enregistrer_sortie(id_sejour, formater_date_heure(h(-6)))
    assert not succes
    alerte = lister_alertes(id_service)[0]
    assert alerte["type_alerte"] == "Incohérence de séjour"
    assert alerte["date_resolution"] is not None
    assert sejour_model.obtenir_sejour(id_sejour)["statut"] == "En cours"


def test_alerte_5_conflit_d_affectation():
    id_service = nouveau_service()
    lit = nouveaux_lits(id_service, 2)[0]
    admettre(id_service, lit)
    id_patient = patient_model.creer_patient(maintenant=NOW)
    succes, _ = sejour_controller.admettre_patient(id_patient, id_service, lit)
    assert not succes
    assert [a["type_alerte"] for a in lister_alertes()] == ["Conflit d'affectation"]
    assert len(sejour_model.lister_sejours()) == 1


def test_autre_refus_sans_alerte():
    succes, _ = sejour_controller.admettre_patient(999, 999, 999)
    assert not succes and lister_alertes() == []


def test_controleur():
    id_service = nouveau_service(seuil=100.0)
    lit = nouveaux_lits(id_service, 1)[0]
    admettre(id_service, lit)
    succes, actives = alerte_controller.alertes_actives(id_service)
    assert succes and [a["type_alerte"] for a in actives] == ["Saturation"]
    succes, historique = alerte_controller.historique_alertes()
    assert succes and len(historique) == 1