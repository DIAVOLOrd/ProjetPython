from controllers import executer
from database.connexion import ErreurBaseDeDonnees
from models import alerte_model, mouvement_model, patient_model, sejour_model
from models.exceptions import ErreurConflitAffectation, ErreurIncoherenceSejour
from utils.dates import (
    convertir_date_heure,
    convertir_date_heure_facultative,
    formater_date_heure,
    maintenant,
)


def _signaler_refus(fonction, *args, **kwargs):
    try:
        return fonction(*args, **kwargs)
    except (ErreurIncoherenceSejour, ErreurConflitAffectation) as erreur:
        try:
            alerte_model.enregistrer_refus(erreur)
        except ErreurBaseDeDonnees:
            pass
        raise


def creer_patient(code_patient=None):
    return executer(patient_model.creer_patient, code_patient)


def obtenir_patient(id_patient):
    return executer(patient_model.obtenir_patient, id_patient)


def rechercher_patient(code_patient):
    return executer(patient_model.rechercher_patient, code_patient)


def lister_patients():
    return executer(patient_model.lister_patients)


def admettre_patient(id_patient, id_service, id_lit, date_admission=None):
    def action():
        admission = convertir_date_heure_facultative(date_admission, "date d'admission")
        return _signaler_refus(
            sejour_model.admettre_patient, id_patient, id_service, id_lit, admission
        )

    return executer(action)


def enregistrer_sortie(id_sejour, date_sortie):
    def action():
        sortie = convertir_date_heure(date_sortie, "date de sortie")
        _signaler_refus(sejour_model.enregistrer_sortie, id_sejour, sortie)

    return executer(action)


def obtenir_sejour(id_sejour):
    return executer(sejour_model.obtenir_sejour, id_sejour)


def lister_sejours(id_patient=None, id_service=None, statut=None):
    return executer(sejour_model.lister_sejours, id_patient, id_service, statut)


def transferer_patient(id_sejour, id_lit_destination, date_transfert=None):
    return executer(
        _signaler_refus,
        mouvement_model.transferer_patient,
        id_sejour,
        id_lit_destination,
        date_transfert,
    )


def lister_mouvements_sejour(id_sejour):
    return executer(mouvement_model.lister_mouvements_sejour, id_sejour)


def date_actuelle():
    return formater_date_heure(maintenant())