from config.settings import LONGUEUR_MAX_CODE_PATIENT, PREFIXE_CODE_PATIENT
from database.connexion import ErreurBaseDeDonnees, lire, lire_un, transaction
from models.exceptions import ErreurDoublon, ErreurIntrouvable
from utils.dates import maintenant as instant_present
from utils.validators import nettoyer_texte_facultatif, nettoyer_texte_obligatoire, normaliser_nom

MESSAGE_CODE_EXISTANT = "Un patient portant ce code existe déjà."


def _generer_code(lignes):
    utilises = {normaliser_nom(ligne["code_patient"]) for ligne in lignes}
    numero = max((ligne["id_patient"] for ligne in lignes), default=0) + 1
    while normaliser_nom(f"{PREFIXE_CODE_PATIENT}{numero:04d}") in utilises:
        numero += 1
    return f"{PREFIXE_CODE_PATIENT}{numero:04d}"


def creer_patient(code_patient=None, maintenant=None):
    code = nettoyer_texte_facultatif(code_patient)
    if code is not None:
        code = nettoyer_texte_obligatoire(code, "code patient", LONGUEUR_MAX_CODE_PATIENT)
    instant = maintenant or instant_present()
    try:
        with transaction() as curseur:
            curseur.execute("SELECT id_patient, code_patient FROM patients FOR UPDATE")
            lignes = curseur.fetchall()
            if code is None:
                code = _generer_code(lignes)
            elif normaliser_nom(code) in {normaliser_nom(l["code_patient"]) for l in lignes}:
                raise ErreurDoublon(MESSAGE_CODE_EXISTANT)
            curseur.execute(
                "INSERT INTO patients (code_patient, date_creation) VALUES (%s, %s)",
                (code, instant),
            )
            return curseur.lastrowid
    except ErreurBaseDeDonnees as erreur:
        if erreur.code == 1062:
            raise ErreurDoublon(MESSAGE_CODE_EXISTANT) from erreur
        raise


def obtenir_patient(id_patient):
    patient = lire_un("SELECT * FROM patients WHERE id_patient = %s", (id_patient,))
    if patient is None:
        raise ErreurIntrouvable("Ce patient n'existe pas.")
    return patient


def rechercher_patient(code_patient):
    code = nettoyer_texte_obligatoire(code_patient, "code patient")
    patient = lire_un("SELECT * FROM patients WHERE code_patient = %s", (code,))
    if patient is None:
        raise ErreurIntrouvable("Aucun patient ne porte ce code.")
    return patient


def lister_patients():
    return lire("SELECT * FROM patients ORDER BY id_patient")