from config.settings import LONGUEUR_MAX_MOTIF, MVT_SORTIE
from database.connexion import lire, transaction
from models.exceptions import ErreurIntrouvable, ErreurRegleMetier
from models.lit_model import verrouiller_lit, obtenir_lit, synchroniser_etat_lit
from utils.dates import (
    convertir_date_heure,
    convertir_date_heure_facultative,
    maintenant as instant_present,
    periodes_se_chevauchent,
    verifier_fin_apres_debut,
)
from utils.validators import nettoyer_texte_obligatoire


def _verifier_aucun_chevauchement_indisponibilite(curseur, id_lit, debut, fin):
    curseur.execute(
        "SELECT date_debut, date_fin FROM indisponibilites WHERE id_lit = %s FOR UPDATE",
        (id_lit,),
    )
    for ligne in curseur.fetchall():
        if periodes_se_chevauchent(debut, fin, ligne["date_debut"], ligne["date_fin"]):
            raise ErreurRegleMetier(
                "Cette période chevauche une indisponibilité déjà enregistrée pour ce lit."
            )


def _verifier_aucune_affectation_sur_la_periode(curseur, id_lit, debut, fin, instant):
    curseur.execute(
        "SELECT date_debut, date_fin FROM mouvements "
        "WHERE id_lit = %s AND type_mouvement <> %s",
        (id_lit, MVT_SORTIE),
    )
    for ligne in curseur.fetchall():
        if ligne["date_fin"] is None:
            if debut <= instant and periodes_se_chevauchent(debut, fin, ligne["date_debut"], None):
                raise ErreurRegleMetier(
                    "Ce lit est occupé : il ne peut pas être déclaré indisponible "
                    "tant que le séjour n'est pas clôturé ou transféré."
                )
        elif periodes_se_chevauchent(debut, fin, ligne["date_debut"], ligne["date_fin"]):
            raise ErreurRegleMetier(
                "Ce lit était affecté à un séjour pendant cette période."
            )


def declarer_indisponibilite(id_lit, date_debut, date_fin, motif, maintenant=None):
    motif = nettoyer_texte_obligatoire(motif, "motif", LONGUEUR_MAX_MOTIF)
    debut = convertir_date_heure(date_debut, "date de début")
    fin = convertir_date_heure_facultative(date_fin, "date de fin")
    if fin is not None:
        verifier_fin_apres_debut(debut, fin, "date de fin")
    instant = maintenant or instant_present()
    with transaction() as curseur:
        verrouiller_lit(curseur, id_lit)
        _verifier_aucun_chevauchement_indisponibilite(curseur, id_lit, debut, fin)
        _verifier_aucune_affectation_sur_la_periode(curseur, id_lit, debut, fin, instant)
        curseur.execute(
            "INSERT INTO indisponibilites (id_lit, date_debut, date_fin, motif) "
            "VALUES (%s, %s, %s, %s)",
            (id_lit, debut, fin, motif),
        )
        id_indisponibilite = curseur.lastrowid
        synchroniser_etat_lit(curseur, id_lit, instant)
        return id_indisponibilite


def terminer_indisponibilite(id_indisponibilite, date_fin, maintenant=None):
    fin = convertir_date_heure(date_fin, "date de fin")
    instant = maintenant or instant_present()
    with transaction() as curseur:
        curseur.execute(
            "SELECT * FROM indisponibilites WHERE id_indisponibilite = %s FOR UPDATE",
            (id_indisponibilite,),
        )
        ligne = curseur.fetchone()
        if ligne is None:
            raise ErreurIntrouvable("Cette indisponibilité n'existe pas.")
        if ligne["date_fin"] is not None:
            raise ErreurRegleMetier("Cette indisponibilité est déjà terminée.")
        verifier_fin_apres_debut(ligne["date_debut"], fin, "date de fin")
        verrouiller_lit(curseur, ligne["id_lit"])
        curseur.execute(
            "UPDATE indisponibilites SET date_fin = %s WHERE id_indisponibilite = %s",
            (fin, id_indisponibilite),
        )
        synchroniser_etat_lit(curseur, ligne["id_lit"], instant)


def lister_indisponibilites(id_lit=None):
    if id_lit is not None:
        obtenir_lit(id_lit)
        return lire(
            "SELECT i.*, l.code_lit FROM indisponibilites i "
            "JOIN lits l ON l.id_lit = i.id_lit WHERE i.id_lit = %s "
            "ORDER BY i.date_debut, i.id_indisponibilite",
            (id_lit,),
        )
    return lire(
        "SELECT i.*, l.code_lit FROM indisponibilites i "
        "JOIN lits l ON l.id_lit = i.id_lit "
        "ORDER BY i.date_debut, i.id_indisponibilite"
    )