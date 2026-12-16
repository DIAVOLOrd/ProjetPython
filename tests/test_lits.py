import uuid
from datetime import datetime, timedelta

import pytest

from controllers import lit_controller
from database.connexion import lire, transaction
from models import indisponibilite_model, lit_model, service_model
from models.exceptions import (
    ErreurDoublon,
    ErreurIntrouvable,
    ErreurRegleMetier,
    ErreurValidation,
)
from utils.dates import formater_date_heure

NOW = datetime(2026, 6, 15, 12, 0, 0)


def h(heures=0):
    return NOW + timedelta(hours=heures)


def nouveau_service(nom="Chirurgie"):
    return service_model.creer_service(nom, "Spécialité", 80.0)


def nouveau_lit(code="A-01", id_service=None):
    if id_service is None:
        id_service = nouveau_service()
    return lit_model.creer_lit(code, id_service)


def poser_sejour(id_service, id_lit, debut, fin=None):
    with transaction() as curseur:
        curseur.execute(
            "INSERT INTO patients (code_patient) VALUES (%s)", (uuid.uuid4().hex[:12],)
        )
        id_patient = curseur.lastrowid
        curseur.execute(
            "INSERT INTO sejours (id_patient, id_service, date_admission, date_sortie, statut) "
            "VALUES (%s, %s, %s, %s, %s)",
            (id_patient, id_service, debut, fin, "Terminé" if fin else "En cours"),
        )
        id_sejour = curseur.lastrowid
        curseur.execute(
            "INSERT INTO mouvements (id_sejour, id_lit, date_debut, date_fin, type_mouvement) "
            "VALUES (%s, %s, %s, %s, 'Admission')",
            (id_sejour, id_lit, debut, fin),
        )
        return id_sejour


def cloturer_sejour(id_sejour, fin):
    with transaction() as curseur:
        curseur.execute(
            "UPDATE sejours SET date_sortie = %s, statut = 'Terminé' WHERE id_sejour = %s",
            (fin, id_sejour),
        )
        curseur.execute(
            "UPDATE mouvements SET date_fin = %s WHERE id_sejour = %s", (fin, id_sejour)
        )


def etat(id_lit):
    return lit_model.obtenir_lit(id_lit)["etat"]


def nb_lits():
    return lire("SELECT COUNT(*) AS n FROM lits")[0]["n"]


def nb_indisponibilites():
    return lire("SELECT COUNT(*) AS n FROM indisponibilites")[0]["n"]


def test_creation_lit_valide():
    id_service = nouveau_service()
    id_lit = lit_model.creer_lit("A-01", id_service, "Près de la fenêtre")
    lit = lit_model.obtenir_lit(id_lit)
    assert lit["code_lit"] == "A-01"
    assert lit["id_service"] == id_service
    assert lit["etat"] == "Disponible"
    assert lit["motif_indisponibilite"] is None
    assert lit["description"] == "Près de la fenêtre"


@pytest.mark.parametrize("variante", ["A-01", "a-01", "  A-01  ", "À-01"])
def test_t3_code_existant_refuse(variante):
    id_service = nouveau_service()
    lit_model.creer_lit("A-01", id_service)
    with pytest.raises(ErreurDoublon):
        lit_model.creer_lit(variante, id_service)
    assert nb_lits() == 1


def test_code_unique_dans_tout_l_etablissement():
    s1 = nouveau_service("Chirurgie")
    s2 = nouveau_service("Pédiatrie")
    lit_model.creer_lit("A-01", s1)
    with pytest.raises(ErreurDoublon):
        lit_model.creer_lit("A-01", s2)


@pytest.mark.parametrize("code", ["", "   ", None])
def test_code_obligatoire(code):
    with pytest.raises(ErreurValidation):
        lit_model.creer_lit(code, nouveau_service())


def test_code_longueur_maximale():
    id_service = nouveau_service()
    with pytest.raises(ErreurValidation):
        lit_model.creer_lit("x" * 31, id_service)
    assert lit_model.creer_lit("x" * 30, id_service)


def test_creation_dans_service_inexistant():
    with pytest.raises(ErreurIntrouvable):
        lit_model.creer_lit("A-01", 999)
    assert nb_lits() == 0


def test_creation_dans_service_desactive_refusee():
    id_service = nouveau_service()
    service_model.desactiver_service(id_service)
    with pytest.raises(ErreurRegleMetier):
        lit_model.creer_lit("A-01", id_service)
    assert nb_lits() == 0


def test_description_facultative():
    id_lit = lit_model.creer_lit("A-01", nouveau_service(), "   ")
    assert lit_model.obtenir_lit(id_lit)["description"] is None


def test_consulter_lit_inexistant():
    with pytest.raises(ErreurIntrouvable):
        lit_model.obtenir_lit(999)


def test_modifier_code_et_description():
    id_lit = nouveau_lit("A-01")
    id_service = lit_model.obtenir_lit(id_lit)["id_service"]
    lit_model.modifier_lit(id_lit, "A-02", id_service, "Nouvelle description")
    lit = lit_model.obtenir_lit(id_lit)
    assert lit["code_lit"] == "A-02"
    assert lit["description"] == "Nouvelle description"


def test_modifier_en_gardant_son_propre_code():
    id_lit = nouveau_lit("A-01")
    id_service = lit_model.obtenir_lit(id_lit)["id_service"]
    lit_model.modifier_lit(id_lit, "a-01", id_service)
    assert lit_model.obtenir_lit(id_lit)["code_lit"] == "a-01"


def test_modifier_vers_le_code_d_un_autre_refuse():
    id_service = nouveau_service()
    lit_model.creer_lit("A-01", id_service)
    id_b = lit_model.creer_lit("A-02", id_service)
    with pytest.raises(ErreurDoublon):
        lit_model.modifier_lit(id_b, "a-01", id_service)
    assert lit_model.obtenir_lit(id_b)["code_lit"] == "A-02"


def test_modifier_lit_inexistant():
    with pytest.raises(ErreurIntrouvable):
        lit_model.modifier_lit(999, "A-01", nouveau_service())


def test_modifier_service_d_un_lit_libre():
    id_lit = nouveau_lit("A-01")
    autre = nouveau_service("Pédiatrie")
    lit_model.modifier_lit(id_lit, "A-01", autre)
    assert lit_model.obtenir_lit(id_lit)["id_service"] == autre


def test_modifier_vers_service_desactive_refuse():
    id_lit = nouveau_lit("A-01")
    autre = nouveau_service("Pédiatrie")
    service_model.desactiver_service(autre)
    with pytest.raises(ErreurRegleMetier):
        lit_model.modifier_lit(id_lit, "A-01", autre)


def test_modifier_vers_service_inexistant_refuse():
    id_lit = nouveau_lit("A-01")
    with pytest.raises(ErreurIntrouvable):
        lit_model.modifier_lit(id_lit, "A-01", 999)


def test_lit_occupe_ne_peut_pas_changer_de_service_mais_peut_etre_decrit():
    id_service = nouveau_service()
    id_lit = lit_model.creer_lit("A-01", id_service)
    autre = nouveau_service("Pédiatrie")
    poser_sejour(id_service, id_lit, h(-5))
    lit_model.actualiser_etats_lits(NOW)
    with pytest.raises(ErreurRegleMetier):
        lit_model.modifier_lit(id_lit, "A-01", autre)
    assert lit_model.obtenir_lit(id_lit)["id_service"] == id_service
    lit_model.modifier_lit(id_lit, "A-01", id_service, "Précision")
    assert lit_model.obtenir_lit(id_lit)["description"] == "Précision"


@pytest.fixture
def parc():
    s1 = nouveau_service("Chirurgie")
    s2 = nouveau_service("Pédiatrie")
    a1 = lit_model.creer_lit("A-01", s1)
    a2 = lit_model.creer_lit("A-02", s1)
    a3 = lit_model.creer_lit("A-03", s1)
    b1 = lit_model.creer_lit("B-01", s2)
    poser_sejour(s1, a2, h(-5))
    indisponibilite_model.declarer_indisponibilite(a3, h(-1), None, "Maintenance", maintenant=NOW)
    lit_model.actualiser_etats_lits(NOW)
    return {"s1": s1, "s2": s2, "a1": a1, "a2": a2, "a3": a3, "b1": b1}


def codes(lits):
    return [lit["code_lit"] for lit in lits]


def test_lister_tous_les_lits_tries_par_service_puis_code(parc):
    assert codes(lit_model.lister_lits()) == ["A-01", "A-02", "A-03", "B-01"]


def test_lister_par_service(parc):
    assert codes(lit_model.lister_lits(id_service=parc["s2"])) == ["B-01"]
    assert len(lit_model.lister_lits(id_service=parc["s1"])) == 3


@pytest.mark.parametrize(
    "etat_cherche,attendu",
    [("Disponible", ["A-01", "B-01"]), ("Occupé", ["A-02"]), ("Indisponible", ["A-03"])],
)
def test_lister_par_etat(parc, etat_cherche, attendu):
    assert codes(lit_model.lister_lits(etat=etat_cherche)) == attendu


def test_lister_par_service_et_etat(parc):
    assert codes(lit_model.lister_lits(parc["s1"], "Disponible")) == ["A-01"]
    assert lit_model.lister_lits(parc["s2"], "Indisponible") == []


def test_lister_etat_invalide_refuse(parc):
    with pytest.raises(ErreurValidation):
        lit_model.lister_lits(etat="Libre")


def test_rechercher_par_code_sans_tenir_compte_de_la_casse(parc):
    lit = lit_model.rechercher_lit("  a-02 ")
    assert lit["id_lit"] == parc["a2"]
    assert lit["nom_service"] == "Chirurgie"


def test_rechercher_code_inconnu(parc):
    with pytest.raises(ErreurIntrouvable):
        lit_model.rechercher_lit("Z-99")


def test_rechercher_code_vide():
    with pytest.raises(ErreurValidation):
        lit_model.rechercher_lit("  ")


def test_compter_par_etat_pour_l_etablissement(parc):
    assert lit_model.compter_lits() == {
        "disponibles": 2, "occupes": 1, "indisponibles": 1, "total": 4,
    }


def test_compter_par_service(parc):
    assert lit_model.compter_lits(parc["s1"]) == {
        "disponibles": 1, "occupes": 1, "indisponibles": 1, "total": 3,
    }
    assert lit_model.compter_lits(parc["s2"])["total"] == 1


def test_compter_sur_une_base_sans_lit():
    assert lit_model.compter_lits() == {
        "disponibles": 0, "occupes": 0, "indisponibles": 0, "total": 0,
    }


def test_compter_service_inexistant():
    with pytest.raises(ErreurIntrouvable):
        lit_model.compter_lits(999)


def test_historique_des_affectations_d_un_lit_dans_l_ordre():
    id_service = nouveau_service()
    id_lit = lit_model.creer_lit("A-01", id_service)
    autre = lit_model.creer_lit("A-02", id_service)
    poser_sejour(id_service, id_lit, h(-2))
    poser_sejour(id_service, autre, h(-20), h(-15))
    ancien = poser_sejour(id_service, id_lit, h(-10), h(-5))
    historique = lit_model.historique_affectations(id_lit)
    assert [ligne["id_sejour"] for ligne in historique][0] == ancien
    assert len(historique) == 2
    assert historique[0]["date_debut"] < historique[1]["date_debut"]
    assert historique[0]["date_fin"] == h(-5)
    assert historique[1]["date_fin"] is None
    assert historique[0]["type_mouvement"] == "Admission"
    assert historique[0]["code_patient"]
    assert historique[0]["statut"] == "Terminé"
    assert len(lit_model.historique_affectations()) == 3


def test_historique_lit_sans_affectation():
    assert lit_model.historique_affectations(nouveau_lit()) == []


def test_historique_lit_inexistant():
    with pytest.raises(ErreurIntrouvable):
        lit_model.historique_affectations(999)


def test_indisponibilite_en_cours_rend_le_lit_indisponible():
    id_lit = nouveau_lit()
    indisponibilite_model.declarer_indisponibilite(id_lit, h(-1), None, "Maintenance", maintenant=NOW)
    lit = lit_model.obtenir_lit(id_lit)
    assert lit["etat"] == "Indisponible"
    assert lit["motif_indisponibilite"] == "Maintenance"
    lignes = indisponibilite_model.lister_indisponibilites(id_lit)
    assert len(lignes) == 1 and lignes[0]["date_fin"] is None


def test_indisponibilite_future_ne_change_pas_l_etat_actuel():
    id_lit = nouveau_lit()
    indisponibilite_model.declarer_indisponibilite(id_lit, h(1), h(2), "Nettoyage", maintenant=NOW)
    lit = lit_model.obtenir_lit(id_lit)
    assert lit["etat"] == "Disponible" and lit["motif_indisponibilite"] is None
    assert nb_indisponibilites() == 1


def test_indisponibilite_passee_ne_change_pas_l_etat_actuel():
    id_lit = nouveau_lit()
    indisponibilite_model.declarer_indisponibilite(id_lit, h(-3), h(-2), "Nettoyage", maintenant=NOW)
    assert etat(id_lit) == "Disponible"


def test_indisponibilite_acceptee_avec_dates_en_texte():
    id_lit = nouveau_lit()
    indisponibilite_model.declarer_indisponibilite(
        id_lit, "2026-06-15 10:00:00", "2026-06-15 18:00:00", "Maintenance", maintenant=NOW
    )
    assert etat(id_lit) == "Indisponible"


def test_lit_occupe_ne_peut_pas_etre_declare_indisponible():
    id_service = nouveau_service()
    id_lit = lit_model.creer_lit("A-01", id_service)
    poser_sejour(id_service, id_lit, h(-5))
    lit_model.actualiser_etats_lits(NOW)
    with pytest.raises(ErreurRegleMetier, match="occupé"):
        indisponibilite_model.declarer_indisponibilite(id_lit, h(0), None, "Maintenance", maintenant=NOW)
    assert etat(id_lit) == "Occupé"
    assert nb_indisponibilites() == 0


def test_indisponibilite_future_sur_lit_occupe_prend_effet_apres_la_sortie():
    id_service = nouveau_service()
    id_lit = lit_model.creer_lit("A-01", id_service)
    id_sejour = poser_sejour(id_service, id_lit, h(-5))
    lit_model.actualiser_etats_lits(NOW)
    indisponibilite_model.declarer_indisponibilite(id_lit, h(48), h(72), "Peinture", maintenant=NOW)
    assert etat(id_lit) == "Occupé"
    cloturer_sejour(id_sejour, h(-1))
    lit_model.actualiser_etats_lits(h(49))
    lit = lit_model.obtenir_lit(id_lit)
    assert lit["etat"] == "Indisponible" and lit["motif_indisponibilite"] == "Peinture"
    lit_model.actualiser_etats_lits(h(80))
    assert etat(id_lit) == "Disponible"


def test_chevauchement_d_indisponibilites_refuse():
    id_lit = nouveau_lit()
    indisponibilite_model.declarer_indisponibilite(id_lit, h(-1), h(10), "A", maintenant=NOW)
    for debut, fin in [(h(5), h(20)), (h(-100), None), (h(0), h(1)), (h(-5), h(-0.5))]:
        with pytest.raises(ErreurRegleMetier):
            indisponibilite_model.declarer_indisponibilite(id_lit, debut, fin, "B", maintenant=NOW)
    assert nb_indisponibilites() == 1


def test_periodes_qui_se_touchent_sont_acceptees():
    id_lit = nouveau_lit()
    indisponibilite_model.declarer_indisponibilite(id_lit, h(-1), h(10), "A", maintenant=NOW)
    indisponibilite_model.declarer_indisponibilite(id_lit, h(10), h(20), "B", maintenant=NOW)
    assert nb_indisponibilites() == 2


def test_indisponibilites_de_deux_lits_ne_se_genent_pas():
    s = nouveau_service()
    a = lit_model.creer_lit("A-01", s)
    b = lit_model.creer_lit("A-02", s)
    indisponibilite_model.declarer_indisponibilite(a, h(-1), None, "A", maintenant=NOW)
    indisponibilite_model.declarer_indisponibilite(b, h(-1), None, "B", maintenant=NOW)
    assert nb_indisponibilites() == 2


@pytest.mark.parametrize("fin", [h(-1), h(-2)])
def test_fin_anterieure_ou_egale_au_debut_refusee(fin):
    id_lit = nouveau_lit()
    with pytest.raises(ErreurValidation):
        indisponibilite_model.declarer_indisponibilite(id_lit, h(-1), fin, "A", maintenant=NOW)
    assert nb_indisponibilites() == 0


@pytest.mark.parametrize("motif", ["", "   ", None])
def test_motif_obligatoire(motif):
    id_lit = nouveau_lit()
    with pytest.raises(ErreurValidation):
        indisponibilite_model.declarer_indisponibilite(id_lit, h(-1), None, motif, maintenant=NOW)


def test_motif_trop_long():
    id_lit = nouveau_lit()
    with pytest.raises(ErreurValidation):
        indisponibilite_model.declarer_indisponibilite(id_lit, h(-1), None, "x" * 256, maintenant=NOW)


@pytest.mark.parametrize("debut", ["15/06/2026", "2026-06-15", "n'importe quoi", "", None])
def test_date_de_debut_invalide(debut):
    id_lit = nouveau_lit()
    with pytest.raises(ErreurValidation):
        indisponibilite_model.declarer_indisponibilite(id_lit, debut, None, "A", maintenant=NOW)


def test_date_de_fin_invalide():
    id_lit = nouveau_lit()
    with pytest.raises(ErreurValidation):
        indisponibilite_model.declarer_indisponibilite(id_lit, h(-1), "demain", "A", maintenant=NOW)


def test_indisponibilite_sur_lit_inexistant():
    with pytest.raises(ErreurIntrouvable):
        indisponibilite_model.declarer_indisponibilite(999, h(-1), None, "A", maintenant=NOW)


def test_indisponibilite_ne_peut_pas_chevaucher_un_sejour_termine():
    id_service = nouveau_service()
    id_lit = lit_model.creer_lit("A-01", id_service)
    poser_sejour(id_service, id_lit, h(-10), h(-5))
    with pytest.raises(ErreurRegleMetier):
        indisponibilite_model.declarer_indisponibilite(id_lit, h(-7), h(-6), "A", maintenant=NOW)
    indisponibilite_model.declarer_indisponibilite(id_lit, h(-4), h(-3), "B", maintenant=NOW)
    indisponibilite_model.declarer_indisponibilite(id_lit, h(-12), h(-10), "C", maintenant=NOW)
    assert nb_indisponibilites() == 2


def test_terminer_une_indisponibilite_libere_le_lit():
    id_lit = nouveau_lit()
    id_indispo = indisponibilite_model.declarer_indisponibilite(id_lit, h(-1), None, "A", maintenant=NOW)
    indisponibilite_model.terminer_indisponibilite(id_indispo, NOW, maintenant=NOW)
    lit = lit_model.obtenir_lit(id_lit)
    assert lit["etat"] == "Disponible" and lit["motif_indisponibilite"] is None
    ligne = indisponibilite_model.lister_indisponibilites(id_lit)[0]
    assert ligne["date_fin"] == NOW


def test_terminer_avec_fin_future_garde_le_lit_indisponible():
    id_lit = nouveau_lit()
    id_indispo = indisponibilite_model.declarer_indisponibilite(id_lit, h(-1), None, "A", maintenant=NOW)
    indisponibilite_model.terminer_indisponibilite(id_indispo, h(5), maintenant=NOW)
    assert etat(id_lit) == "Indisponible"


def test_terminer_deux_fois_refuse():
    id_lit = nouveau_lit()
    id_indispo = indisponibilite_model.declarer_indisponibilite(id_lit, h(-1), None, "A", maintenant=NOW)
    indisponibilite_model.terminer_indisponibilite(id_indispo, NOW, maintenant=NOW)
    with pytest.raises(ErreurRegleMetier):
        indisponibilite_model.terminer_indisponibilite(id_indispo, h(3), maintenant=NOW)


@pytest.mark.parametrize("fin", [h(-1), h(-2)])
def test_terminer_avec_fin_anterieure_ou_egale_au_debut_refuse(fin):
    id_lit = nouveau_lit()
    id_indispo = indisponibilite_model.declarer_indisponibilite(
        id_lit, h(-1), None, "A", maintenant=NOW
    )
    with pytest.raises(ErreurValidation):
        indisponibilite_model.terminer_indisponibilite(id_indispo, fin, maintenant=NOW)
    assert indisponibilite_model.lister_indisponibilites(id_lit)[0]["date_fin"] is None
    assert etat(id_lit) == "Indisponible"


def test_terminer_indisponibilite_inexistante():
    with pytest.raises(ErreurIntrouvable):
        indisponibilite_model.terminer_indisponibilite(999, NOW, maintenant=NOW)


def test_actualiser_corrige_un_etat_perime():
    id_lit = nouveau_lit()
    indisponibilite_model.declarer_indisponibilite(id_lit, h(-5), h(-1), "A", maintenant=h(-3))
    assert etat(id_lit) == "Indisponible"
    lit_model.actualiser_etats_lits(NOW)
    lit = lit_model.obtenir_lit(id_lit)
    assert lit["etat"] == "Disponible" and lit["motif_indisponibilite"] is None


def test_actualiser_suit_les_sejours_en_cours():
    id_service = nouveau_service()
    id_lit = lit_model.creer_lit("A-01", id_service)
    id_sejour = poser_sejour(id_service, id_lit, h(-5))
    lit_model.actualiser_etats_lits(NOW)
    assert etat(id_lit) == "Occupé"
    cloturer_sejour(id_sejour, h(-1))
    lit_model.actualiser_etats_lits(NOW)
    assert etat(id_lit) == "Disponible"


def test_sortie_d_un_lit_en_indisponibilite_le_laisse_indisponible():
    id_service = nouveau_service()
    id_lit = lit_model.creer_lit("A-01", id_service)
    id_sejour = poser_sejour(id_service, id_lit, h(-5))
    lit_model.actualiser_etats_lits(NOW)
    indisponibilite_model.declarer_indisponibilite(id_lit, h(1), None, "Réparation", maintenant=NOW)
    cloturer_sejour(id_sejour, h(2))
    lit_model.actualiser_etats_lits(h(3))
    assert etat(id_lit) == "Indisponible"


def test_controleur_creation_et_nettoyage_du_code():
    id_service = nouveau_service()
    succes, id_lit = lit_controller.creer_lit("  B-07 ", id_service, "  ")
    assert succes is True
    lit = lit_model.obtenir_lit(id_lit)
    assert lit["code_lit"] == "B-07" and lit["description"] is None


def test_controleur_doublon_renvoie_un_message():
    id_service = nouveau_service()
    lit_controller.creer_lit("A-01", id_service)
    succes, message = lit_controller.creer_lit("a-01", id_service)
    assert succes is False and "existe déjà" in message


def test_controleur_code_vide():
    succes, message = lit_controller.creer_lit("  ", nouveau_service())
    assert succes is False and "obligatoire" in message


def test_controleur_service_inexistant():
    succes, message = lit_controller.creer_lit("A-01", 999)
    assert succes is False and "n'existe pas" in message


def test_controleur_service_desactive():
    id_service = nouveau_service()
    service_model.desactiver_service(id_service)
    succes, message = lit_controller.creer_lit("A-01", id_service)
    assert succes is False and "désactivé" in message


def test_controleur_etat_invalide():
    succes, message = lit_controller.lister_lits(etat="Libre")
    assert succes is False and "invalide" in message


def test_controleur_recherche_et_comptage():
    id_service = nouveau_service()
    lit_controller.creer_lit("A-01", id_service)
    assert lit_controller.rechercher_lit("a-01")[1]["code_lit"] == "A-01"
    succes, message = lit_controller.rechercher_lit("Z-99")
    assert succes is False and "Aucun lit" in message
    assert lit_controller.compter_lits(id_service) == (
        True, {"disponibles": 1, "occupes": 0, "indisponibles": 0, "total": 1},
    )


def test_controleur_cycle_d_indisponibilite():
    id_service = nouveau_service()
    _, id_lit = lit_controller.creer_lit("A-01", id_service)
    maintenant = datetime.now().replace(microsecond=0)
    debut = formater_date_heure(maintenant - timedelta(hours=1))
    succes, id_indispo = lit_controller.declarer_indisponibilite(id_lit, debut, "", "Maintenance")
    assert succes is True
    succes, lits = lit_controller.lister_lits(etat="Indisponible")
    assert succes and [lit["code_lit"] for lit in lits] == ["A-01"]
    assert lit_controller.terminer_indisponibilite(id_indispo, formater_date_heure(maintenant)) == (True, None)
    assert lit_controller.lister_lits(etat="Indisponible") == (True, [])
    succes, message = lit_controller.terminer_indisponibilite(id_indispo, formater_date_heure(maintenant))
    assert succes is False and "déjà terminée" in message


def test_controleur_date_invalide():
    id_lit = nouveau_lit()
    succes, message = lit_controller.declarer_indisponibilite(id_lit, "hier", None, "A")
    assert succes is False and "AAAA-MM-JJ HH:MM:SS" in message


def test_controleur_lit_occupe_refuse_l_indisponibilite():
    id_service = nouveau_service()
    id_lit = lit_model.creer_lit("A-01", id_service)
    poser_sejour(id_service, id_lit, datetime.now() - timedelta(hours=5))
    debut = formater_date_heure(datetime.now() - timedelta(hours=1))
    succes, message = lit_controller.declarer_indisponibilite(id_lit, debut, None, "Maintenance")
    assert succes is False and "occupé" in message
    assert nb_indisponibilites() == 0