from config.settings import LONGUEUR_MAX_CATEGORIE, LONGUEUR_MAX_NOM
from database.connexion import ErreurBaseDeDonnees, lire, lire_un, transaction
from models.exceptions import ErreurDoublon, ErreurIntrouvable, ErreurRegleMetier
from utils.validators import (
    nettoyer_texte_facultatif,
    nettoyer_texte_obligatoire,
    normaliser_nom,
    verifier_seuil,
)

CODE_MYSQL_DOUBLON = 1062

COLONNES = "id_service, nom, categorie, description, seuil_occupation, actif"


def _verifier_nom_disponible(curseur, nom, id_a_ignorer=None):
    curseur.execute("SELECT id_service, nom FROM services FOR UPDATE")
    nom_normalise = normaliser_nom(nom)
    for ligne in curseur.fetchall():
        if ligne["id_service"] == id_a_ignorer:
            continue
        if normaliser_nom(ligne["nom"]) == nom_normalise:
            raise ErreurDoublon(f"Un service nommé « {ligne['nom']} » existe déjà.")


def _traduire_erreur_base(erreur):
    if erreur.code == CODE_MYSQL_DOUBLON:
        return ErreurDoublon("Un service portant ce nom existe déjà.")
    return erreur


def creer_service(nom, categorie, seuil_occupation, description=None):
    nom = nettoyer_texte_obligatoire(nom, "nom", LONGUEUR_MAX_NOM)
    categorie = nettoyer_texte_obligatoire(categorie, "catégorie", LONGUEUR_MAX_CATEGORIE)
    verifier_seuil(seuil_occupation)
    description = nettoyer_texte_facultatif(description)
    try:
        with transaction() as curseur:
            _verifier_nom_disponible(curseur, nom)
            curseur.execute(
                "INSERT INTO services (nom, categorie, description, seuil_occupation, actif) "
                "VALUES (%s, %s, %s, %s, 1)",
                (nom, categorie, description, seuil_occupation),
            )
            return curseur.lastrowid
    except ErreurBaseDeDonnees as erreur:
        raise _traduire_erreur_base(erreur) from erreur


def lister_services(inclure_inactifs=True):
    sql = f"SELECT {COLONNES} FROM services"
    if not inclure_inactifs:
        sql += " WHERE actif = 1"
    sql += " ORDER BY nom"
    return lire(sql)


def obtenir_service(id_service):
    service = lire_un(f"SELECT {COLONNES} FROM services WHERE id_service = %s", (id_service,))
    if service is None:
        raise ErreurIntrouvable(f"Le service n°{id_service} n'existe pas.")
    return service


def modifier_service(id_service, nom, categorie, seuil_occupation, description=None):
    nom = nettoyer_texte_obligatoire(nom, "nom", LONGUEUR_MAX_NOM)
    categorie = nettoyer_texte_obligatoire(categorie, "catégorie", LONGUEUR_MAX_CATEGORIE)
    verifier_seuil(seuil_occupation)
    description = nettoyer_texte_facultatif(description)
    try:
        with transaction() as curseur:
            curseur.execute(
                "SELECT id_service FROM services WHERE id_service = %s FOR UPDATE",
                (id_service,),
            )
            if curseur.fetchone() is None:
                raise ErreurIntrouvable(f"Le service n°{id_service} n'existe pas.")
            _verifier_nom_disponible(curseur, nom, id_a_ignorer=id_service)
            curseur.execute(
                "UPDATE services SET nom = %s, categorie = %s, description = %s, "
                "seuil_occupation = %s WHERE id_service = %s",
                (nom, categorie, description, seuil_occupation, id_service),
            )
    except ErreurBaseDeDonnees as erreur:
        raise _traduire_erreur_base(erreur) from erreur


def desactiver_service(id_service):
    with transaction() as curseur:
        curseur.execute(
            "SELECT actif FROM services WHERE id_service = %s FOR UPDATE", (id_service,)
        )
        ligne = curseur.fetchone()
        if ligne is None:
            raise ErreurIntrouvable(f"Le service n°{id_service} n'existe pas.")
        if ligne["actif"] == 0:
            raise ErreurRegleMetier("Ce service est déjà désactivé.")
        curseur.execute("UPDATE services SET actif = 0 WHERE id_service = %s", (id_service,))