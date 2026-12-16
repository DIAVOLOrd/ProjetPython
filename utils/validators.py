import math
import unicodedata

from config.settings import SEUIL_OCCUPATION_MAX, SEUIL_OCCUPATION_MIN
from models.exceptions import ErreurValidation


def normaliser_nom(nom):
    decompose = unicodedata.normalize("NFD", nom)
    sans_accents = "".join(c for c in decompose if unicodedata.category(c) != "Mn")
    return " ".join(sans_accents.casefold().split())


def nettoyer_texte_obligatoire(valeur, champ, longueur_max=None):
    if valeur is None:
        raise ErreurValidation(f"Le champ « {champ} » est obligatoire.")
    texte = str(valeur).strip()
    if not texte:
        raise ErreurValidation(f"Le champ « {champ} » est obligatoire.")
    if longueur_max is not None and len(texte) > longueur_max:
        raise ErreurValidation(
            f"Le champ « {champ} » ne doit pas dépasser {longueur_max} caractères."
        )
    return texte


def nettoyer_texte_facultatif(valeur):
    if valeur is None:
        return None
    texte = str(valeur).strip()
    return texte or None


def convertir_nombre(valeur, champ):
    if isinstance(valeur, bool):
        raise ErreurValidation(f"Le champ « {champ} » doit être un nombre.")
    if isinstance(valeur, (int, float)):
        nombre = float(valeur)
    else:
        texte = str(valeur).strip().replace(",", ".")
        try:
            nombre = float(texte)
        except ValueError:
            raise ErreurValidation(f"Le champ « {champ} » doit être un nombre.") from None
    if not math.isfinite(nombre):
        raise ErreurValidation(f"Le champ « {champ} » doit être un nombre fini.")
    return nombre


def verifier_seuil(seuil):
    if not SEUIL_OCCUPATION_MIN <= seuil <= SEUIL_OCCUPATION_MAX:
        raise ErreurValidation(
            f"Le seuil d'occupation doit être compris entre "
            f"{SEUIL_OCCUPATION_MIN:g} % et {SEUIL_OCCUPATION_MAX:g} %."
        )