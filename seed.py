import sys
from datetime import timedelta

from controllers import lit_controller, sejour_controller, service_controller
from database import connexion
from models import (
    alerte_model,
    indisponibilite_model,
    lit_model,
    mouvement_model,
    patient_model,
    sejour_model,
    service_model,
)
from utils.dates import formater_date_heure
from utils.dates import maintenant as instant_present

SERVICES = (
    ("CH", "Chirurgie", "Chirurgie", 85.0, 12),
    ("MG", "Médecine générale", "Médecine", 85.0, 12),
    ("PED", "Pédiatrie", "Enfants", 80.0, 8),
    ("MAT", "Maternité", "Obstétrique", 80.0, 8),
)
NOMBRE_PATIENTS = 20

SEJOURS_TERMINES = (
    "CH-01", "CH-02", "CH-03", "MG-01", "MG-02", "MG-03", "PED-01",
    "PED-02", "PED-03", "MAT-01", "MAT-02", "CH-04", "MG-04",
)
TRANSFERTS_TERMINES = {"CH-01": "CH-12", "MG-01": "PED-04", "PED-01": "PED-05"}

SEJOURS_EN_COURS = (
    "CH-01", "CH-02", "CH-03", "CH-04", "CH-05", "CH-06", "CH-07", "CH-08",
    "CH-12", "MG-08",
    "MG-01", "MG-02", "MG-03", "MG-04",
    "PED-01",
    "MAT-01", "MAT-02",
)
TRANSFERTS_EN_COURS = {"CH-12": "CH-09", "MG-08": "CH-10"}


def _creer_structure():
    services, lits = {}, {}
    for prefixe, nom, categorie, seuil, nombre in SERVICES:
        services[prefixe] = service_model.creer_service(nom, categorie, seuil)
        for numero in range(1, nombre + 1):
            code = f"{prefixe}-{numero:02d}"
            lits[code] = lit_model.creer_lit(code, services[prefixe])
    return services, lits


def _service(services, code):
    return services[code.split("-")[0]]


def _creer_indisponibilites(lits, instant):
    periodes = (
        ("CH-05", -80, -78, "Désinfection"),
        ("PED-02", -75, -73, "Maintenance"),
        ("CH-11", -2, None, "Maintenance"),
        ("MAT-03", -3, None, "Travaux"),
        ("MAT-04", -3, None, "Travaux"),
        ("MAT-05", -1, 4, "Préparation"),
        ("MAT-06", -1, 4, "Préparation"),
        ("PED-07", 5, 7, "Maintenance programmée"),
    )
    for code, debut, fin, motif in periodes:
        indisponibilite_model.declarer_indisponibilite(
            lits[code],
            instant + timedelta(days=debut),
            None if fin is None else instant + timedelta(days=fin),
            motif,
            maintenant=instant,
        )


def _creer_sejours_termines(services, lits, patients, instant):
    for rang, code in enumerate(SEJOURS_TERMINES):
        admission = instant - timedelta(days=60 - 3 * rang)
        id_sejour = sejour_model.admettre_patient(
            patients[7 + rang], _service(services, code), lits[code], admission, maintenant=instant
        )
        if code in TRANSFERTS_TERMINES:
            mouvement_model.transferer_patient(
                id_sejour,
                lits[TRANSFERTS_TERMINES[code]],
                admission + timedelta(days=1),
                maintenant=instant,
            )
        sejour_model.enregistrer_sortie(
            id_sejour, admission + timedelta(days=2 + rang % 4), maintenant=instant
        )


def _creer_sejours_en_cours(services, lits, patients, instant):
    sejours = []
    for rang, code in enumerate(SEJOURS_EN_COURS):
        admission = instant - timedelta(days=8 - rang % 6, hours=rang)
        id_sejour = sejour_model.admettre_patient(
            patients[rang], _service(services, code), lits[code], admission, maintenant=instant
        )
        if code in TRANSFERTS_EN_COURS:
            mouvement_model.transferer_patient(
                id_sejour,
                lits[TRANSFERTS_EN_COURS[code]],
                admission + timedelta(days=1),
                maintenant=instant,
            )
        sejours.append(id_sejour)
    return sejours


def _tentatives_invalides(services, lits, patients, sejours, instant):
    hier = formater_date_heure(instant - timedelta(days=1))
    avant_admission = formater_date_heure(instant - timedelta(days=30))
    return (
        ("Service en double", service_controller.creer_service("chirurgie", "Bloc", "80")),
        ("Code de lit existant", lit_controller.creer_lit("ch-01", services["CH"])),
        (
            "Admission dans un lit occupé",
            sejour_controller.admettre_patient(patients[18], services["CH"], lits["CH-01"]),
        ),
        (
            "Admission dans un lit indisponible",
            sejour_controller.admettre_patient(patients[19], services["MAT"], lits["MAT-03"]),
        ),
        (
            "Deux séjours simultanés",
            sejour_controller.admettre_patient(patients[0], services["PED"], lits["PED-06"]),
        ),
        (
            "Sortie antérieure à l'admission",
            sejour_controller.enregistrer_sortie(sejours[0], avant_admission),
        ),
        (
            "Transfert vers un lit occupé",
            sejour_controller.transferer_patient(sejours[0], lits["CH-02"]),
        ),
        (
            "Indisponibilité d'un lit occupé",
            lit_controller.declarer_indisponibilite(lits["CH-01"], hier, None, "Maintenance"),
        ),
    )


def reinitialiser_donnees():
    connexion.initialiser_schema()
    connexion.supprimer_toutes_les_tables()
    connexion.initialiser_schema()
    instant = instant_present()
    services, lits = _creer_structure()
    patients = [
        patient_model.creer_patient(maintenant=instant - timedelta(days=90))
        for _ in range(NOMBRE_PATIENTS)
    ]
    _creer_indisponibilites(lits, instant)
    _creer_sejours_termines(services, lits, patients, instant)
    sejours = _creer_sejours_en_cours(services, lits, patients, instant)
    refus = []
    for libelle, (succes, message) in _tentatives_invalides(
        services, lits, patients, sejours, instant
    ):
        if succes:
            raise RuntimeError(f"Opération invalide acceptée : {libelle}")
        refus.append((libelle, message))
    alerte_model.actualiser_alertes()
    return refus


def main():
    if "--oui" not in sys.argv:
        reponse = input("Toutes les données de la base seront effacées. Continuer ? (oui/non) ")
        if reponse.strip().lower() != "oui":
            print("Aucune modification.")
            return 0
    try:
        refus = reinitialiser_donnees()
    except connexion.ErreurBaseDeDonnees as erreur:
        print(f"Erreur de base de données : {erreur}")
        return 1
    print("Données de démonstration créées.")
    print("Tentatives d'opérations invalides, toutes refusées :")
    for libelle, message in refus:
        print(f"- {libelle} : {message}")
    return 0


if __name__ == "__main__":
    sys.exit(main())