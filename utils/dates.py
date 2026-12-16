from datetime import datetime

from config.settings import FORMAT_DATE_HEURE
from models.exceptions import ErreurValidation


def maintenant():
    return datetime.now().replace(microsecond=0)


def convertir_date_heure(valeur, champ):
    if isinstance(valeur, datetime):
        return valeur.replace(microsecond=0)
    if valeur is None or not str(valeur).strip():
        raise ErreurValidation(f"Le champ « {champ} » est obligatoire.")
    try:
        return datetime.strptime(str(valeur).strip(), FORMAT_DATE_HEURE)
    except ValueError:
        raise ErreurValidation(
            f"Le champ « {champ} » doit respecter le format AAAA-MM-JJ HH:MM:SS."
        ) from None


def convertir_date_heure_facultative(valeur, champ):
    if valeur is None or (isinstance(valeur, str) and not valeur.strip()):
        return None
    return convertir_date_heure(valeur, champ)


def formater_date_heure(valeur):
    return valeur.strftime(FORMAT_DATE_HEURE)


def verifier_fin_apres_debut(debut, fin, champ_fin):
    if fin <= debut:
        raise ErreurValidation(
            f"Le champ « {champ_fin} » doit être postérieur à la date de début."
        )


def periodes_se_chevauchent(debut_a, fin_a, debut_b, fin_b):
    a_finit_apres_debut_b = fin_a is None or fin_a > debut_b
    b_finit_apres_debut_a = fin_b is None or fin_b > debut_a
    return a_finit_apres_debut_b and b_finit_apres_debut_a