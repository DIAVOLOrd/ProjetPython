from config.settings import (
    ETAT_DISPONIBLE,
    ETAT_INDISPONIBLE,
    ETAT_OCCUPE,
    ETATS_LIT,
    LONGUEUR_MAX_CODE_LIT,
    MVT_SORTIE,
    STATUT_EN_COURS,
)
from database.connexion import ErreurBaseDeDonnees, lire, lire_un, transaction
from models.exceptions import (
    ErreurConflitAffectation,
    ErreurDoublon,
    ErreurIntrouvable,
    ErreurRegleMetier,
    ErreurValidation,
)
from utils.dates import maintenant as instant_present
from utils.dates import periodes_se_chevauchent
from utils.validators import (
    nettoyer_texte_facultatif,
    nettoyer_texte_obligatoire,
    normaliser_nom,
)

MESSAGE_CODE_EXISTANT = "Un lit portant ce code existe déjà."


def _verifier_code_libre(curseur, code, sauf_id=None):
    curseur.execute("SELECT id_lit, code_lit FROM lits FOR UPDATE")
    cible = normaliser_nom(code)
    for ligne in curseur.fetchall():
        if ligne["id_lit"] != sauf_id and normaliser_nom(ligne["code_lit"]) == cible:
            raise ErreurDoublon(MESSAGE_CODE_EXISTANT)


def _verrouiller_service_actif(curseur, id_service):
    curseur.execute("SELECT actif FROM services WHERE id_service = %s FOR UPDATE", (id_service,))
    ligne = curseur.fetchone()
    if ligne is None:
        raise ErreurIntrouvable("Ce service n'existe pas.")
    if ligne["actif"] == 0:
        raise ErreurRegleMetier(
            "Ce service est désactivé : il ne peut plus recevoir de nouveaux lits."
        )


def verrouiller_lit(curseur, id_lit):
    curseur.execute("SELECT * FROM lits WHERE id_lit = %s FOR UPDATE", (id_lit,))
    ligne = curseur.fetchone()
    if ligne is None:
        raise ErreurIntrouvable("Ce lit n'existe pas.")
    return ligne


def affectation_en_cours(curseur, id_lit):
    curseur.execute(
        "SELECT 1 FROM mouvements m "
        "JOIN sejours s ON s.id_sejour = m.id_sejour "
        "WHERE m.id_lit = %s AND m.date_fin IS NULL "
        "AND m.type_mouvement <> %s AND s.statut = %s LIMIT 1",
        (id_lit, MVT_SORTIE, STATUT_EN_COURS),
    )
    return curseur.fetchone() is not None


def _conflit(curseur, id_lit, message):
    curseur.execute("SELECT id_service FROM lits WHERE id_lit = %s", (id_lit,))
    return ErreurConflitAffectation(message, curseur.fetchone()["id_service"])


def verifier_lit_disponible(curseur, id_lit, date_debut, maintenant=None):
    instant = maintenant or instant_present()
    curseur.execute(
        "SELECT date_debut, date_fin FROM mouvements "
        "WHERE id_lit = %s AND type_mouvement <> %s FOR UPDATE",
        (id_lit, MVT_SORTIE),
    )
    for ligne in curseur.fetchall():
        if ligne["date_fin"] is None:
            raise _conflit(curseur, id_lit, "Ce lit est déjà occupé.")
        if periodes_se_chevauchent(date_debut, None, ligne["date_debut"], ligne["date_fin"]):
            raise _conflit(curseur, id_lit, "Ce lit était affecté à un autre séjour à cette date.")
    curseur.execute(
        "SELECT date_debut, date_fin FROM indisponibilites WHERE id_lit = %s FOR UPDATE",
        (id_lit,),
    )
    for ligne in curseur.fetchall():
        if ligne["date_debut"] <= instant and periodes_se_chevauchent(
            date_debut, None, ligne["date_debut"], ligne["date_fin"]
        ):
            raise ErreurRegleMetier(
                "Ce lit est indisponible : il ne peut pas recevoir de nouvelle admission."
            )


def synchroniser_etat_lit(curseur, id_lit, maintenant=None):
    instant = maintenant or instant_present()
    motif = None
    if affectation_en_cours(curseur, id_lit):
        etat = ETAT_OCCUPE
    else:
        curseur.execute(
            "SELECT motif FROM indisponibilites "
            "WHERE id_lit = %s AND date_debut <= %s AND (date_fin IS NULL OR date_fin > %s) "
            "ORDER BY date_debut DESC, id_indisponibilite DESC LIMIT 1",
            (id_lit, instant, instant),
        )
        ligne = curseur.fetchone()
        if ligne is None:
            etat = ETAT_DISPONIBLE
        else:
            etat = ETAT_INDISPONIBLE
            motif = ligne["motif"]
    curseur.execute(
        "UPDATE lits SET etat = %s, motif_indisponibilite = %s WHERE id_lit = %s",
        (etat, motif, id_lit),
    )
    return etat


def actualiser_etats_lits(maintenant=None):
    with transaction() as curseur:
        curseur.execute("SELECT id_lit FROM lits ORDER BY id_lit FOR UPDATE")
        for ligne in curseur.fetchall():
            synchroniser_etat_lit(curseur, ligne["id_lit"], maintenant)


def creer_lit(code_lit, id_service, description=None):
    code = nettoyer_texte_obligatoire(code_lit, "code du lit", LONGUEUR_MAX_CODE_LIT)
    description = nettoyer_texte_facultatif(description)
    try:
        with transaction() as curseur:
            _verrouiller_service_actif(curseur, id_service)
            _verifier_code_libre(curseur, code)
            curseur.execute(
                "INSERT INTO lits (code_lit, id_service, etat, motif_indisponibilite, description) "
                "VALUES (%s, %s, %s, NULL, %s)",
                (code, id_service, ETAT_DISPONIBLE, description),
            )
            return curseur.lastrowid
    except ErreurBaseDeDonnees as erreur:
        if erreur.code == 1062:
            raise ErreurDoublon(MESSAGE_CODE_EXISTANT) from erreur
        raise


def modifier_lit(id_lit, code_lit, id_service, description=None):
    code = nettoyer_texte_obligatoire(code_lit, "code du lit", LONGUEUR_MAX_CODE_LIT)
    description = nettoyer_texte_facultatif(description)
    try:
        with transaction() as curseur:
            lit = verrouiller_lit(curseur, id_lit)
            if id_service != lit["id_service"]:
                _verrouiller_service_actif(curseur, id_service)
                if affectation_en_cours(curseur, id_lit):
                    raise ErreurRegleMetier(
                        "Un lit occupé ne peut pas changer de service "
                        "tant que le séjour n'est pas clôturé ou transféré."
                    )
            _verifier_code_libre(curseur, code, id_lit)
            curseur.execute(
                "UPDATE lits SET code_lit = %s, id_service = %s, description = %s "
                "WHERE id_lit = %s",
                (code, id_service, description, id_lit),
            )
    except ErreurBaseDeDonnees as erreur:
        if erreur.code == 1062:
            raise ErreurDoublon(MESSAGE_CODE_EXISTANT) from erreur
        raise


def obtenir_lit(id_lit):
    lit = lire_un(
        "SELECT l.*, s.nom AS nom_service FROM lits l "
        "JOIN services s ON s.id_service = l.id_service WHERE l.id_lit = %s",
        (id_lit,),
    )
    if lit is None:
        raise ErreurIntrouvable("Ce lit n'existe pas.")
    return lit


def rechercher_lit(code_lit):
    code = nettoyer_texte_obligatoire(code_lit, "code du lit")
    lit = lire_un(
        "SELECT l.*, s.nom AS nom_service FROM lits l "
        "JOIN services s ON s.id_service = l.id_service WHERE l.code_lit = %s",
        (code,),
    )
    if lit is None:
        raise ErreurIntrouvable("Aucun lit ne porte ce code.")
    return lit


def lister_lits(id_service=None, etat=None):
    if etat is not None and etat not in ETATS_LIT:
        raise ErreurValidation("État de lit invalide : " + ", ".join(ETATS_LIT) + ".")
    conditions = []
    parametres = []
    if id_service is not None:
        conditions.append("l.id_service = %s")
        parametres.append(id_service)
    if etat is not None:
        conditions.append("l.etat = %s")
        parametres.append(etat)
    sql = (
        "SELECT l.*, s.nom AS nom_service FROM lits l "
        "JOIN services s ON s.id_service = l.id_service"
    )
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    return lire(sql + " ORDER BY s.nom, l.code_lit", tuple(parametres))


def compter_lits(id_service=None):
    if id_service is not None:
        if lire_un("SELECT 1 AS present FROM services WHERE id_service = %s", (id_service,)) is None:
            raise ErreurIntrouvable("Ce service n'existe pas.")
        lignes = lire(
            "SELECT etat, COUNT(*) AS n FROM lits WHERE id_service = %s GROUP BY etat",
            (id_service,),
        )
    else:
        lignes = lire("SELECT etat, COUNT(*) AS n FROM lits GROUP BY etat")
    par_etat = {ligne["etat"]: ligne["n"] for ligne in lignes}
    resultat = {
        "disponibles": par_etat.get(ETAT_DISPONIBLE, 0),
        "occupes": par_etat.get(ETAT_OCCUPE, 0),
        "indisponibles": par_etat.get(ETAT_INDISPONIBLE, 0),
    }
    resultat["total"] = sum(resultat.values())
    return resultat


def historique_affectations(id_lit=None):
    if id_lit is not None:
        obtenir_lit(id_lit)
        filtre = " WHERE m.id_lit = %s"
        parametres = (id_lit,)
    else:
        filtre = ""
        parametres = ()
    return lire(
        "SELECT m.id_mouvement, m.id_lit, l.code_lit, m.id_sejour, p.code_patient, "
        "m.date_debut, m.date_fin, m.type_mouvement, s.statut "
        "FROM mouvements m "
        "JOIN lits l ON l.id_lit = m.id_lit "
        "JOIN sejours s ON s.id_sejour = m.id_sejour "
        "JOIN patients p ON p.id_patient = s.id_patient"
        + filtre
        + " ORDER BY m.date_debut, m.id_mouvement",
        parametres,
    )