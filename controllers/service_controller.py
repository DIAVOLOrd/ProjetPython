from config.settings import LONGUEUR_MAX_CATEGORIE, LONGUEUR_MAX_NOM
from controllers import executer
from models import service_model
from utils.validators import (
    convertir_nombre,
    nettoyer_texte_facultatif,
    nettoyer_texte_obligatoire,
)


def _preparer_saisie(nom, categorie, seuil, description):
    return (
        nettoyer_texte_obligatoire(nom, "nom", LONGUEUR_MAX_NOM),
        nettoyer_texte_obligatoire(categorie, "catégorie", LONGUEUR_MAX_CATEGORIE),
        convertir_nombre(seuil, "seuil d'occupation"),
        nettoyer_texte_facultatif(description),
    )


def creer_service(nom, categorie, seuil, description=None):
    def operation():
        nom_propre, categorie_propre, seuil_numerique, desc = _preparer_saisie(
            nom, categorie, seuil, description
        )
        return service_model.creer_service(nom_propre, categorie_propre, seuil_numerique, desc)

    return executer(operation)


def lister_services(inclure_inactifs=True):
    return executer(service_model.lister_services, inclure_inactifs)


def obtenir_service(id_service):
    return executer(service_model.obtenir_service, id_service)


def modifier_service(id_service, nom, categorie, seuil, description=None):
    def operation():
        nom_propre, categorie_propre, seuil_numerique, desc = _preparer_saisie(
            nom, categorie, seuil, description
        )
        service_model.modifier_service(
            id_service, nom_propre, categorie_propre, seuil_numerique, desc
        )

    return executer(operation)


def desactiver_service(id_service):
    return executer(service_model.desactiver_service, id_service)