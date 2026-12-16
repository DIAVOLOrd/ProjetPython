from config.settings import (
    ALERTE_CONFLIT_AFFECTATION,
    ALERTE_INCOHERENCE_SEJOUR,
    ALERTE_INDISPONIBILITE,
    ALERTE_OCCUPATION_ELEVEE,
    ALERTE_SATURATION,
    ETAT_DISPONIBLE,
    ETAT_INDISPONIBLE,
    ETAT_OCCUPE,
    SEUIL_LITS_INDISPONIBLES,
)
from database.connexion import avec_reprise, lire, transaction
from models.exceptions import ErreurConflitAffectation, ErreurIncoherenceSejour
from models.indicateurs_model import taux_instantane
from models.lit_model import actualiser_etats_lits
from utils.dates import maintenant as instant_present

REGLES = {
    ALERTE_OCCUPATION_ELEVEE: "Le taux d'occupation dépasse le seuil du service.",
    ALERTE_SATURATION: "Aucun lit opérationnel n'est disponible dans le service.",
    ALERTE_INDISPONIBILITE: "Le nombre de lits indisponibles dépasse le seuil configuré.",
    ALERTE_INCOHERENCE_SEJOUR: "La date de sortie doit être postérieure à la date d'admission.",
    ALERTE_CONFLIT_AFFECTATION: "Un lit ne peut pas être affecté à plusieurs séjours simultanés.",
}

TYPES_PAR_ERREUR = {
    ErreurIncoherenceSejour: ALERTE_INCOHERENCE_SEJOUR,
    ErreurConflitAffectation: ALERTE_CONFLIT_AFFECTATION,
}


def _inserer(curseur, id_service, type_alerte, description, date_alerte, date_resolution):
    curseur.execute(
        "INSERT INTO alertes (id_service, type_alerte, description, regle_declenchee, "
        "date_alerte, date_resolution) VALUES (%s, %s, %s, %s, %s, %s)",
        (id_service, type_alerte, description, REGLES[type_alerte], date_alerte, date_resolution),
    )


def _situations(service, etats):
    if not service["actif"] or not etats:
        return {}
    nom = service["nom"]
    occupes = etats.get(ETAT_OCCUPE, 0)
    disponibles = etats.get(ETAT_DISPONIBLE, 0)
    indisponibles = etats.get(ETAT_INDISPONIBLE, 0)
    situations = {}
    taux = taux_instantane(occupes, disponibles)
    if taux is not None and taux > service["seuil_occupation"]:
        situations[ALERTE_OCCUPATION_ELEVEE] = (
            f"{nom} : taux d'occupation de {taux:.1f} % "
            f"pour un seuil de {service['seuil_occupation']:g} %."
        )
    if disponibles == 0:
        situations[ALERTE_SATURATION] = f"{nom} : aucun lit disponible."
    if indisponibles > SEUIL_LITS_INDISPONIBLES:
        situations[ALERTE_INDISPONIBILITE] = (
            f"{nom} : {indisponibles} lits indisponibles "
            f"pour un seuil de {SEUIL_LITS_INDISPONIBLES}."
        )
    return situations


@avec_reprise
def actualiser_alertes(maintenant=None):
    instant = maintenant or instant_present()
    actualiser_etats_lits(instant)
    with transaction() as curseur:
        curseur.execute("SELECT * FROM services ORDER BY id_service FOR UPDATE")
        services = curseur.fetchall()
        curseur.execute(
            "SELECT id_service, etat, COUNT(*) AS n FROM lits GROUP BY id_service, etat"
        )
        comptes = {}
        for ligne in curseur.fetchall():
            comptes.setdefault(ligne["id_service"], {})[ligne["etat"]] = ligne["n"]
        curseur.execute(
            "SELECT id_alerte, id_service, type_alerte FROM alertes "
            "WHERE date_resolution IS NULL FOR UPDATE"
        )
        actives = {(a["id_service"], a["type_alerte"]): a["id_alerte"] for a in curseur.fetchall()}
        for service in services:
            id_service = service["id_service"]
            for type_alerte, description in _situations(service, comptes.get(id_service)).items():
                id_alerte = actives.pop((id_service, type_alerte), None)
                if id_alerte is None:
                    _inserer(curseur, id_service, type_alerte, description, instant, None)
                else:
                    curseur.execute(
                        "UPDATE alertes SET description = %s WHERE id_alerte = %s",
                        (description, id_alerte),
                    )
        for id_alerte in actives.values():
            curseur.execute(
                "UPDATE alertes SET date_resolution = %s WHERE id_alerte = %s",
                (instant, id_alerte),
            )


def enregistrer_refus(erreur, maintenant=None):
    type_alerte = TYPES_PAR_ERREUR.get(type(erreur))
    if type_alerte is None:
        return
    instant = maintenant or instant_present()
    with transaction() as curseur:
        _inserer(curseur, erreur.id_service, type_alerte, str(erreur), instant, instant)


def lister_alertes(id_service=None, actives_seulement=False):
    conditions = []
    parametres = []
    if id_service is not None:
        conditions.append("a.id_service = %s")
        parametres.append(id_service)
    if actives_seulement:
        conditions.append("a.date_resolution IS NULL")
    sql = (
        "SELECT a.*, s.nom AS nom_service FROM alertes a "
        "LEFT JOIN services s ON s.id_service = a.id_service"
    )
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    return lire(sql + " ORDER BY a.date_alerte DESC, a.id_alerte DESC", tuple(parametres))