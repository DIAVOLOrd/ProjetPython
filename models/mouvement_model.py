from config.settings import MVT_SORTIE, MVT_TRANSFERT, STATUT_TERMINE
from database.connexion import avec_reprise, lire, transaction
from models.exceptions import (
    ErreurIntrouvable,
    ErreurRegleMetier,
    ErreurValidation,
)
from models.lit_model import (
    synchroniser_etat_lit,
    verifier_lit_disponible,
    verrouiller_lit,
)
from models.sejour_model import obtenir_sejour
from utils.dates import convertir_date_heure_facultative, maintenant as instant_present


@avec_reprise
def transferer_patient(id_sejour, id_lit_destination, date_transfert=None, maintenant=None):
    instant = maintenant or instant_present()
    transfert = convertir_date_heure_facultative(date_transfert, "date du transfert") or instant
    if transfert > instant:
        raise ErreurValidation("La date du transfert ne peut pas être dans le futur.")
    with transaction() as curseur:
        curseur.execute("SELECT * FROM sejours WHERE id_sejour = %s FOR UPDATE", (id_sejour,))
        sejour = curseur.fetchone()
        if sejour is None:
            raise ErreurIntrouvable("Ce séjour n'existe pas.")
        if sejour["statut"] == STATUT_TERMINE:
            raise ErreurRegleMetier("Ce séjour est terminé : le patient ne peut plus être transféré.")
        curseur.execute(
            "SELECT id_mouvement, id_lit, date_debut FROM mouvements "
            "WHERE id_sejour = %s AND date_fin IS NULL AND type_mouvement <> %s FOR UPDATE",
            (id_sejour, MVT_SORTIE),
        )
        depart = curseur.fetchone()
        if depart is None:
            raise ErreurRegleMetier("Ce séjour n'a aucune affectation en cours.")
        if id_lit_destination == depart["id_lit"]:
            raise ErreurRegleMetier("Le lit de destination est déjà le lit actuel du patient.")
        if transfert <= depart["date_debut"]:
            raise ErreurValidation(
                "La date du transfert doit être postérieure au début de l'affectation actuelle du lit."
            )
        curseur.execute("SELECT id_service FROM lits WHERE id_lit = %s", (id_lit_destination,))
        apercu = curseur.fetchone()
        if apercu is None:
            raise ErreurIntrouvable("Ce lit n'existe pas.")
        service_destination = apercu["id_service"]
        if service_destination != sejour["id_service"]:
            curseur.execute(
                "SELECT actif FROM services WHERE id_service = %s FOR UPDATE",
                (service_destination,),
            )
            if curseur.fetchone()["actif"] == 0:
                raise ErreurRegleMetier(
                    "Ce service est désactivé : il ne peut plus recevoir de nouvelles admissions."
                )
        lits = {
            id_lit: verrouiller_lit(curseur, id_lit)
            for id_lit in sorted({depart["id_lit"], id_lit_destination})
        }
        if lits[id_lit_destination]["id_service"] != service_destination:
            raise ErreurRegleMetier("Le lit de destination vient d'être modifié : réessayez.")
        verifier_lit_disponible(curseur, id_lit_destination, transfert, instant)
        curseur.execute(
            "UPDATE mouvements SET date_fin = %s WHERE id_mouvement = %s",
            (transfert, depart["id_mouvement"]),
        )
        curseur.execute(
            "INSERT INTO mouvements (id_sejour, id_lit, date_debut, date_fin, type_mouvement) "
            "VALUES (%s, %s, %s, NULL, %s)",
            (id_sejour, id_lit_destination, transfert, MVT_TRANSFERT),
        )
        id_mouvement = curseur.lastrowid
        if service_destination != sejour["id_service"]:
            curseur.execute(
                "UPDATE sejours SET id_service = %s WHERE id_sejour = %s",
                (service_destination, id_sejour),
            )
        synchroniser_etat_lit(curseur, depart["id_lit"], instant)
        synchroniser_etat_lit(curseur, id_lit_destination, instant)
        return id_mouvement


def lister_mouvements_sejour(id_sejour):
    obtenir_sejour(id_sejour)
    return lire(
        "SELECT m.id_mouvement, m.id_sejour, m.id_lit, l.code_lit, l.id_service, "
        "m.date_debut, m.date_fin, m.type_mouvement "
        "FROM mouvements m JOIN lits l ON l.id_lit = m.id_lit "
        "WHERE m.id_sejour = %s ORDER BY m.date_debut, m.id_mouvement",
        (id_sejour,),
    )