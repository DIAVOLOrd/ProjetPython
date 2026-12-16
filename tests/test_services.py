import pytest

from controllers import service_controller
from database.connexion import lire
from models import service_model
from models.exceptions import (
    ErreurDoublon,
    ErreurIntrouvable,
    ErreurRegleMetier,
    ErreurValidation,
)


def creer(nom="Pédiatrie", categorie="Enfants", seuil=80.0):
    return service_model.creer_service(nom, categorie, seuil)


def test_t1_creation_service_valide():
    id_service = service_model.creer_service("Médecine générale", "Médecine", 85.0, "Service A")
    service = service_model.obtenir_service(id_service)
    assert service["nom"] == "Médecine générale"
    assert service["categorie"] == "Médecine"
    assert service["description"] == "Service A"
    assert service["seuil_occupation"] == 85.0
    assert service["actif"] == 1


@pytest.mark.parametrize("variante", ["Pédiatrie", "pédiatrie", "PEDIATRIE", "  pediatrie  ", "PÉDIATRIE"])
def test_t2_deux_services_meme_nom_normalise_refuses(variante):
    creer("Pédiatrie")
    with pytest.raises(ErreurDoublon):
        service_model.creer_service(variante, "Autre", 80.0)
    assert len(service_model.lister_services()) == 1


def test_nom_different_accepte():
    creer("Pédiatrie")
    creer("Chirurgie", "Chirurgie")
    assert len(service_model.lister_services()) == 2


@pytest.mark.parametrize("seuil", [0, 0.99, 100.01, 101, -5])
def test_seuil_hors_limites_refuse(seuil):
    with pytest.raises(ErreurValidation):
        service_model.creer_service("A", "B", seuil)
    assert lire("SELECT COUNT(*) AS n FROM services")[0]["n"] == 0


@pytest.mark.parametrize("seuil", [1, 100, 50.5])
def test_seuil_aux_limites_accepte(seuil):
    id_service = service_model.creer_service("A", "B", seuil)
    assert service_model.obtenir_service(id_service)["seuil_occupation"] == seuil


@pytest.mark.parametrize("nom,categorie", [("", "B"), ("   ", "B"), ("A", ""), (None, "B"), ("A", None)])
def test_champs_obligatoires(nom, categorie):
    with pytest.raises(ErreurValidation):
        service_model.creer_service(nom, categorie, 80.0)


def test_nom_trop_long_refuse():
    with pytest.raises(ErreurValidation):
        service_model.creer_service("x" * 101, "B", 80.0)


def test_description_facultative():
    id_service = service_model.creer_service("A", "B", 80.0, "   ")
    assert service_model.obtenir_service(id_service)["description"] is None


def test_consulter_service_inexistant():
    with pytest.raises(ErreurIntrouvable):
        service_model.obtenir_service(999)


def test_modifier_service():
    id_service = creer("Pédiatrie")
    service_model.modifier_service(id_service, "Pédiatrie générale", "Enfants", 70.0, "Nouvelle description")
    service = service_model.obtenir_service(id_service)
    assert service["nom"] == "Pédiatrie générale"
    assert service["seuil_occupation"] == 70.0
    assert service["description"] == "Nouvelle description"


def test_modifier_en_gardant_son_propre_nom_autorise():
    id_service = creer("Pédiatrie")
    service_model.modifier_service(id_service, "PÉDIATRIE", "Enfants", 75.0)
    assert service_model.obtenir_service(id_service)["nom"] == "PÉDIATRIE"


def test_modifier_vers_le_nom_d_un_autre_refuse():
    creer("Pédiatrie")
    id_chirurgie = creer("Chirurgie")
    with pytest.raises(ErreurDoublon):
        service_model.modifier_service(id_chirurgie, "pediatrie", "X", 80.0)
    assert service_model.obtenir_service(id_chirurgie)["nom"] == "Chirurgie"


def test_modifier_service_inexistant():
    with pytest.raises(ErreurIntrouvable):
        service_model.modifier_service(999, "A", "B", 80.0)


def test_modifier_avec_seuil_invalide_ne_change_rien():
    id_service = creer("Pédiatrie", seuil=80.0)
    with pytest.raises(ErreurValidation):
        service_model.modifier_service(id_service, "Pédiatrie", "Enfants", 150.0)
    assert service_model.obtenir_service(id_service)["seuil_occupation"] == 80.0


def test_desactiver_service_conserve_la_ligne():
    id_service = creer()
    service_model.desactiver_service(id_service)
    assert service_model.obtenir_service(id_service)["actif"] == 0
    assert len(service_model.lister_services(inclure_inactifs=True)) == 1
    assert service_model.lister_services(inclure_inactifs=False) == []


def test_desactiver_deux_fois_refuse():
    id_service = creer()
    service_model.desactiver_service(id_service)
    with pytest.raises(ErreurRegleMetier):
        service_model.desactiver_service(id_service)


def test_desactiver_service_inexistant():
    with pytest.raises(ErreurIntrouvable):
        service_model.desactiver_service(999)


def test_service_desactive_garde_son_nom_reserve():
    id_service = creer("Pédiatrie")
    service_model.desactiver_service(id_service)
    with pytest.raises(ErreurDoublon):
        creer("pediatrie")


def test_controleur_creation_ok_avec_virgule_decimale():
    succes, valeur = service_controller.creer_service("Maternité", "Obstétrique", "85,5")
    assert succes is True
    assert service_model.obtenir_service(valeur)["seuil_occupation"] == 85.5


@pytest.mark.parametrize("seuil", ["abc", "", None, "nan", "inf"])
def test_controleur_seuil_non_numerique(seuil):
    succes, message = service_controller.creer_service("A", "B", seuil)
    assert succes is False
    assert isinstance(message, str) and message


def test_controleur_doublon_renvoie_un_message():
    service_controller.creer_service("Pédiatrie", "Enfants", "80")
    succes, message = service_controller.creer_service("pediatrie", "Enfants", "80")
    assert succes is False
    assert "existe déjà" in message


def test_controleur_seuil_hors_limites():
    succes, message = service_controller.creer_service("A", "B", "150")
    assert succes is False
    assert "entre 1 % et 100 %" in message


def test_controleur_cycle_complet():
    succes, id_service = service_controller.creer_service("A", "B", "80")
    assert succes
    assert service_controller.modifier_service(id_service, "A2", "B", "60", None) == (True, None)
    assert service_controller.obtenir_service(id_service)[1]["nom"] == "A2"
    assert service_controller.desactiver_service(id_service) == (True, None)
    succes, message = service_controller.desactiver_service(id_service)
    assert succes is False and "déjà désactivé" in message
    succes, message = service_controller.obtenir_service(999)
    assert succes is False and "n'existe pas" in message