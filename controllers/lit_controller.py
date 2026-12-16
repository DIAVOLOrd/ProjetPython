from config.settings import LONGUEUR_MAX_CODE_LIT, LONGUEUR_MAX_MOTIF
from controllers import executer
from models import indisponibilite_model, lit_model
from utils.dates import convertir_date_heure, convertir_date_heure_facultative
from utils.validators import (
    nettoyer_texte_facultatif,
    nettoyer_texte_obligatoire,
)


def creer_lit(code_lit, id_service, description=None):
    def action():
        code = nettoyer_texte_obligatoire(code_lit, "code du lit", LONGUEUR_MAX_CODE_LIT)
        return lit_model.creer_lit(code, id_service, nettoyer_texte_facultatif(description))

    return executer(action)


def modifier_lit(id_lit, code_lit, id_service, description=None):
    def action():
        code = nettoyer_texte_obligatoire(code_lit, "code du lit", LONGUEUR_MAX_CODE_LIT)
        lit_model.modifier_lit(id_lit, code, id_service, nettoyer_texte_facultatif(description))

    return executer(action)


def obtenir_lit(id_lit):
    return executer(lit_model.obtenir_lit, id_lit)


def rechercher_lit(code_lit):
    def action():
        lit_model.actualiser_etats_lits()
        return lit_model.rechercher_lit(code_lit)

    return executer(action)


def lister_lits(id_service=None, etat=None):
    def action():
        lit_model.actualiser_etats_lits()
        return lit_model.lister_lits(id_service, etat)

    return executer(action)


def compter_lits(id_service=None):
    def action():
        lit_model.actualiser_etats_lits()
        return lit_model.compter_lits(id_service)

    return executer(action)


def historique_affectations(id_lit=None):
    return executer(lit_model.historique_affectations, id_lit)


def declarer_indisponibilite(id_lit, date_debut, date_fin, motif):
    def action():
        debut = convertir_date_heure(date_debut, "date de début")
        fin = convertir_date_heure_facultative(date_fin, "date de fin")
        texte = nettoyer_texte_obligatoire(motif, "motif", LONGUEUR_MAX_MOTIF)
        return indisponibilite_model.declarer_indisponibilite(id_lit, debut, fin, texte)

    return executer(action)


def terminer_indisponibilite(id_indisponibilite, date_fin):
    def action():
        fin = convertir_date_heure(date_fin, "date de fin")
        indisponibilite_model.terminer_indisponibilite(id_indisponibilite, fin)

    return executer(action)


def lister_indisponibilites(id_lit=None):
    return executer(indisponibilite_model.lister_indisponibilites, id_lit)


def actualiser_etats_lits():
    return executer(lit_model.actualiser_etats_lits)