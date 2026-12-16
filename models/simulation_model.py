from datetime import timedelta

from config.settings import (
    ALERTE_INDISPONIBILITE,
    ALERTE_OCCUPATION_ELEVEE,
    ALERTE_SATURATION,
    HEURES_PAR_JOUR,
    SEUIL_LITS_INDISPONIBLES,
)
from models.exceptions import ErreurIntrouvable, ErreurValidation
from models.indicateurs_model import (
    charger_donnees,
    extraire_periodes,
    occupation_sur_periode,
)
from utils.dates import convertir_date_heure, verifier_fin_apres_debut
from utils.validators import convertir_nombre

PRECISION = 0.05

SCENARIO_ADMISSIONS = "Augmentation des admissions"
SCENARIO_INDISPONIBILITE = "Indisponibilité de lits"
SCENARIO_REOUVERTURE = "Réouverture de lits"
SCENARIOS = (SCENARIO_ADMISSIONS, SCENARIO_INDISPONIBILITE, SCENARIO_REOUVERTURE)


def _nombre_entier(valeur, champ):
    nombre = convertir_nombre(valeur, champ)
    if not nombre.is_integer() or nombre < 1:
        raise ErreurValidation(f"Le champ « {champ} » doit être un entier supérieur à zéro.")
    return int(nombre)


def _duree_sejour(valeur, duree_periode):
    if valeur is None or not str(valeur).strip():
        return duree_periode
    jours = convertir_nombre(valeur, "durée de séjour supposée")
    if jours <= 0:
        raise ErreurValidation("La durée de séjour supposée doit être supérieure à zéro.")
    return min(jours, duree_periode)


def _situation(capacite, demande, indisponibles, duree_periode):
    accueillie = min(demande, capacite)
    return {
        "capacite": capacite / duree_periode,
        "lits_occupes": accueillie / duree_periode,
        "lits_libres": (capacite - accueillie) / duree_periode,
        "taux": accueillie / capacite * 100 if capacite else None,
        "lits_indisponibles": indisponibles,
        "journees_non_accueillies": demande - accueillie,
    }


def _alertes(situation, seuil):
    alertes = []
    taux = situation["taux"]
    if taux is not None and taux > seuil:
        alertes.append(
            (ALERTE_OCCUPATION_ELEVEE, f"Taux estimé de {taux:.1f} % pour un seuil de {seuil:g} %.")
        )
    if situation["journees_non_accueillies"] >= PRECISION:
        alertes.append(
            (
                ALERTE_SATURATION,
                f"{situation['journees_non_accueillies']:.1f} journées-lits ne peuvent pas "
                "être accueillies.",
            )
        )
    elif situation["lits_libres"] < PRECISION:
        alertes.append((ALERTE_SATURATION, "Aucune capacité opérationnelle ne reste disponible."))
    if situation["lits_indisponibles"] > SEUIL_LITS_INDISPONIBLES:
        alertes.append(
            (
                ALERTE_INDISPONIBILITE,
                f"{situation['lits_indisponibles']} lits indisponibles pour un seuil "
                f"de {SEUIL_LITS_INDISPONIBLES}.",
            )
        )
    return alertes


def _difference(initiale, simulee):
    return {
        cle: None if valeur is None or simulee[cle] is None else round(simulee[cle] - valeur, 2) + 0
        for cle, valeur in initiale.items()
    }


def simuler(scenario, id_service, date_debut, date_fin, nombre, duree_sejour=None):
    if scenario not in SCENARIOS:
        raise ErreurValidation("Scénario inconnu.")
    debut = convertir_date_heure(date_debut, "date de début")
    fin = convertir_date_heure(date_fin, "date de fin")
    verifier_fin_apres_debut(debut, fin, "date de fin")
    nombre = _nombre_entier(nombre, "nombre")
    donnees = charger_donnees()
    service = next((s for s in donnees["services"] if s["id_service"] == id_service), None)
    if service is None:
        raise ErreurIntrouvable("Choisissez un service existant.")
    ids_lits = [l["id_lit"] for l in donnees["lits"] if l["id_service"] == id_service]
    affectations, arrets = extraire_periodes(donnees)
    duree_periode = (fin - debut) / timedelta(hours=HEURES_PAR_JOUR)
    reel = occupation_sur_periode(ids_lits, affectations, arrets, debut, fin)
    capacite = reel["journees_operationnelles"]
    demande = reel["journees_occupees"]
    indisponibles = reel["lits_indisponibles"]
    initiale = _situation(capacite, demande, indisponibles, duree_periode)
    parametres = {
        "scenario": scenario,
        "service": service["nom"],
        "debut": debut,
        "fin": fin,
        "nombre": nombre,
        "duree_sejour": None,
    }

    if scenario == SCENARIO_ADMISSIONS:
        duree = _duree_sejour(duree_sejour, duree_periode)
        parametres["duree_sejour"] = duree
        demande += nombre * duree
    else:
        arrets_par_lit = [
            occupation_sur_periode([id_lit], affectations, arrets, debut, fin)[
                "heures_indisponibles"
            ]
            / HEURES_PAR_JOUR
            for id_lit in ids_lits
        ]
        if scenario == SCENARIO_INDISPONIBILITE:
            disponibles = arrets_par_lit.count(0)
            if nombre > disponibles:
                raise ErreurValidation(
                    f"Ce service n'a que {disponibles} lit(s) sans indisponibilité "
                    "sur la période."
                )
            capacite -= nombre * duree_periode
            indisponibles += nombre
        else:
            if nombre > indisponibles:
                raise ErreurValidation(
                    f"Ce service n'a que {indisponibles} lit(s) indisponible(s) sur la période."
                )
            capacite += sum(sorted(arrets_par_lit, reverse=True)[:nombre])
            indisponibles -= nombre

    simulee = _situation(capacite, demande, indisponibles, duree_periode)
    return {
        "parametres": parametres,
        "initiale": initiale,
        "simulee": simulee,
        "difference": _difference(initiale, simulee),
        "alertes": _alertes(simulee, service["seuil_occupation"]),
    }