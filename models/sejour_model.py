from config.settings import (
    MVT_ADMISSION,
    MVT_SORTIE,
    STATUT_EN_COURS,
    STATUT_TERMINE,
    STATUTS_SEJOUR,
)
from database.connexion import lire, lire_un, transaction
from models.exceptions import (
    ErreurIncoherenceSejour,
    ErreurIntrouvable,
    ErreurRegleMetier,
    ErreurValidation,
)
from models.lit_model import (
    synchroniser_etat_lit,
    verifier_lit_disponible,
    verrouiller_lit,
)
from utils.dates import (
    convertir_date_heure,
    convertir_date_heure_facultative,
    maintenant as instant_present,
    periodes_se_chevauchent,
)


def _verrouiller_patient(curseur, id_patient):
    curseur.execute("SELECT id_patient FROM patients WHERE id_patient = %s FOR UPDATE", (id_patient,))
    if curseur.fetchone() is None:
        raise ErreurIntrouvable("Ce patient n'existe pas.")


def _verrouiller_service_ouvert_aux_admissions(curseur, id_service):
    curseur.execute("SELECT actif FROM services WHERE id_service = %s FOR UPDATE", (id_service,))
    ligne = curseur.fetchone()
    if ligne is None:
        raise ErreurIntrouvable("Ce service n'existe pas.")
    if ligne["actif"] == 0:
        raise ErreurRegleMetier(
            "Ce service est désactivé : il ne peut plus recevoir de nouvelles admissions."
        )


def _verifier_aucun_sejour_simultane(curseur, id_patient, admission):
    curseur.execute(
        "SELECT date_admission, date_sortie FROM sejours WHERE id_patient = %s FOR UPDATE",
        (id_patient,),
    )
    for ligne in curseur.fetchall():
        if periodes_se_chevauchent(admission, None, ligne["date_admission"], ligne["date_sortie"]):
            if ligne["date_sortie"] is None:
                raise ErreurRegleMetier("Ce patient a déjà un séjour en cours.")
            raise ErreurRegleMetier("Ce patient a déjà un séjour sur cette période.")


def admettre_patient(id_patient, id_service, id_lit, date_admission=None, maintenant=None):
    instant = maintenant or instant_present()
    admission = convertir_date_heure_facultative(date_admission, "date d'admission") or instant
    if admission > instant:
        raise ErreurValidation("La date d'admission ne peut pas être dans le futur.")
    with transaction() as curseur:
        _verrouiller_patient(curseur, id_patient)
        _verrouiller_service_ouvert_aux_admissions(curseur, id_service)
        lit = verrouiller_lit(curseur, id_lit)
        if lit["id_service"] != id_service:
            raise ErreurRegleMetier("Ce lit n'appartient pas au service sélectionné.")
        _verifier_aucun_sejour_simultane(curseur, id_patient, admission)
        verifier_lit_disponible(curseur, id_lit, admission, instant)
        curseur.execute(
            "INSERT INTO sejours (id_patient, id_service, date_admission, date_sortie, statut) "
            "VALUES (%s, %s, %s, NULL, %s)",
            (id_patient, id_service, admission, STATUT_EN_COURS),
        )
        id_sejour = curseur.lastrowid
        curseur.execute(
            "INSERT INTO mouvements (id_sejour, id_lit, date_debut, date_fin, type_mouvement) "
            "VALUES (%s, %s, %s, NULL, %s)",
            (id_sejour, id_lit, admission, MVT_ADMISSION),
        )
        synchroniser_etat_lit(curseur, id_lit, instant)
        return id_sejour


def enregistrer_sortie(id_sejour, date_sortie, maintenant=None):
    sortie = convertir_date_heure(date_sortie, "date de sortie")
    instant = maintenant or instant_present()
    if sortie > instant:
        raise ErreurValidation("La date de sortie ne peut pas être dans le futur.")
    with transaction() as curseur:
        curseur.execute("SELECT * FROM sejours WHERE id_sejour = %s FOR UPDATE", (id_sejour,))
        sejour = curseur.fetchone()
        if sejour is None:
            raise ErreurIntrouvable("Ce séjour n'existe pas.")
        if sejour["statut"] == STATUT_TERMINE:
            raise ErreurRegleMetier("Ce séjour est déjà terminé : aucune sortie ne peut être enregistrée.")
        if sortie <= sejour["date_admission"]:
            raise ErreurIncoherenceSejour(
                "La date de sortie doit être postérieure à la date d'admission.",
                sejour["id_service"],
            )
        curseur.execute(
            "SELECT id_mouvement, id_lit, date_debut FROM mouvements "
            "WHERE id_sejour = %s AND date_fin IS NULL AND type_mouvement <> %s FOR UPDATE",
            (id_sejour, MVT_SORTIE),
        )
        mouvement = curseur.fetchone()
        if mouvement is None:
            raise ErreurRegleMetier("Ce séjour n'a aucune affectation en cours.")
        if sortie <= mouvement["date_debut"]:
            raise ErreurValidation(
                "La date de sortie doit être postérieure au début de l'affectation actuelle du lit."
            )
        verrouiller_lit(curseur, mouvement["id_lit"])
        curseur.execute(
            "UPDATE sejours SET date_sortie = %s, statut = %s WHERE id_sejour = %s",
            (sortie, STATUT_TERMINE, id_sejour),
        )
        curseur.execute(
            "UPDATE mouvements SET date_fin = %s WHERE id_mouvement = %s",
            (sortie, mouvement["id_mouvement"]),
        )
        curseur.execute(
            "INSERT INTO mouvements (id_sejour, id_lit, date_debut, date_fin, type_mouvement) "
            "VALUES (%s, %s, %s, %s, %s)",
            (id_sejour, mouvement["id_lit"], sortie, sortie, MVT_SORTIE),
        )
        synchroniser_etat_lit(curseur, mouvement["id_lit"], instant)


REQUETE_SEJOUR = (
    "SELECT s.id_sejour, s.id_patient, p.code_patient, s.id_service, sv.nom AS nom_service, "
    "m.id_lit, l.code_lit, s.date_admission, s.date_sortie, s.statut "
    "FROM sejours s "
    "JOIN patients p ON p.id_patient = s.id_patient "
    "JOIN services sv ON sv.id_service = s.id_service "
    "LEFT JOIN mouvements m ON m.id_mouvement = ("
    "SELECT MAX(m2.id_mouvement) FROM mouvements m2 "
    "WHERE m2.id_sejour = s.id_sejour AND m2.type_mouvement <> %s) "
    "LEFT JOIN lits l ON l.id_lit = m.id_lit"
)


def obtenir_sejour(id_sejour):
    sejour = lire_un(REQUETE_SEJOUR + " WHERE s.id_sejour = %s", (MVT_SORTIE, id_sejour))
    if sejour is None:
        raise ErreurIntrouvable("Ce séjour n'existe pas.")
    return sejour


def lister_sejours(id_patient=None, id_service=None, statut=None):
    if statut is not None and statut not in STATUTS_SEJOUR:
        raise ErreurValidation("Statut de séjour invalide : " + ", ".join(STATUTS_SEJOUR) + ".")
    conditions = []
    parametres = [MVT_SORTIE]
    if id_patient is not None:
        conditions.append("s.id_patient = %s")
        parametres.append(id_patient)
    if id_service is not None:
        conditions.append("s.id_service = %s")
        parametres.append(id_service)
    if statut is not None:
        conditions.append("s.statut = %s")
        parametres.append(statut)
    sql = REQUETE_SEJOUR
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    return lire(sql + " ORDER BY s.date_admission DESC, s.id_sejour DESC", tuple(parametres))