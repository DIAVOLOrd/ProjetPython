from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import pytest

from controllers import sejour_controller
from database.connexion import ErreurBaseDeDonnees, avec_reprise, lire, transaction
from models import (
    indisponibilite_model,
    lit_model,
    mouvement_model,
    patient_model,
    sejour_model,
    service_model,
)
from models.exceptions import ErreurIntrouvable, ErreurRegleMetier, ErreurValidation
from utils.dates import formater_date_heure

NOW = datetime(2026, 6, 15, 12, 0, 0)


def h(heures=0):
    return NOW + timedelta(hours=heures)


def nouveau_service(nom="Chirurgie"):
    return service_model.creer_service(nom, "Spécialité", 80.0)


def nouveau_lit(id_service, code):
    return lit_model.creer_lit(code, id_service)


def nouveau_patient():
    return patient_model.creer_patient(maintenant=NOW)


def admettre(id_patient, id_service, id_lit, quand=None):
    return sejour_model.admettre_patient(
        id_patient, id_service, id_lit, quand if quand is not None else h(-10), maintenant=NOW
    )


def transferer(id_sejour, id_lit, quand=None):
    return mouvement_model.transferer_patient(
        id_sejour, id_lit, quand if quand is not None else h(-5), maintenant=NOW
    )


def decor():
    id_service = nouveau_service()
    lit_a = nouveau_lit(id_service, "A-01")
    lit_b = nouveau_lit(id_service, "A-02")
    id_patient = nouveau_patient()
    id_sejour = admettre(id_patient, id_service, lit_a)
    return id_service, lit_a, lit_b, id_patient, id_sejour


def etat(id_lit):
    return lit_model.obtenir_lit(id_lit)["etat"]


def compte(table):
    return lire(f"SELECT COUNT(*) AS n FROM {table}")[0]["n"]


def instantane():
    return (
        lire("SELECT * FROM sejours ORDER BY id_sejour"),
        lire("SELECT * FROM mouvements ORDER BY id_mouvement"),
        lire("SELECT * FROM lits ORDER BY id_lit"),
    )


def aucune_double_occupation():
    lits = lire(
        "SELECT id_lit FROM mouvements WHERE date_fin IS NULL AND type_mouvement <> 'Sortie' "
        "GROUP BY id_lit HAVING COUNT(*) > 1"
    )
    sejours = lire(
        "SELECT id_sejour FROM mouvements WHERE date_fin IS NULL AND type_mouvement <> 'Sortie' "
        "GROUP BY id_sejour HAVING COUNT(*) > 1"
    )
    return lits == [] and sejours == []


def test_t9_transfert_vers_un_lit_disponible():
    id_service, lit_a, lit_b, _, id_sejour = decor()
    id_mouvement = transferer(id_sejour, lit_b)
    assert id_mouvement
    mouvements = mouvement_model.lister_mouvements_sejour(id_sejour)
    assert [(m["code_lit"], m["type_mouvement"]) for m in mouvements] == [
        ("A-01", "Admission"),
        ("A-02", "Transfert"),
    ]
    assert mouvements[0]["date_debut"] == h(-10) and mouvements[0]["date_fin"] == h(-5)
    assert mouvements[1]["date_debut"] == h(-5) and mouvements[1]["date_fin"] is None
    assert etat(lit_a) == "Disponible" and etat(lit_b) == "Occupé"
    sejour = sejour_model.obtenir_sejour(id_sejour)
    assert sejour["statut"] == "En cours" and sejour["id_lit"] == lit_b
    assert aucune_double_occupation()


def test_transfert_sans_date_utilise_l_instant_present():
    _, _, lit_b, _, id_sejour = decor()
    mouvement_model.transferer_patient(id_sejour, lit_b, None, maintenant=NOW)
    assert mouvement_model.lister_mouvements_sejour(id_sejour)[1]["date_debut"] == NOW


def test_transfert_vers_un_autre_service():
    id_service, lit_a, _, _, id_sejour = decor()
    autre = nouveau_service("Pédiatrie")
    lit_c = nouveau_lit(autre, "B-01")
    transferer(id_sejour, lit_c)
    sejour = sejour_model.obtenir_sejour(id_sejour)
    assert sejour["id_service"] == autre and sejour["nom_service"] == "Pédiatrie"
    assert sejour["id_lit"] == lit_c
    mouvements = mouvement_model.lister_mouvements_sejour(id_sejour)
    assert [m["id_service"] for m in mouvements] == [id_service, autre]
    assert etat(lit_a) == "Disponible" and etat(lit_c) == "Occupé"


def test_t10_transfert_vers_un_lit_occupe_refuse():
    id_service, lit_a, lit_b, _, id_sejour = decor()
    autre_patient = nouveau_patient()
    autre_sejour = admettre(autre_patient, id_service, lit_b, h(-8))
    avant = instantane()
    with pytest.raises(ErreurRegleMetier, match="occupé"):
        transferer(id_sejour, lit_b)
    assert instantane() == avant
    assert etat(lit_a) == "Occupé" and etat(lit_b) == "Occupé"
    assert sejour_model.obtenir_sejour(autre_sejour)["id_lit"] == lit_b


def test_transfert_vers_un_lit_indisponible_refuse():
    _, lit_a, lit_b, _, id_sejour = decor()
    indisponibilite_model.declarer_indisponibilite(lit_b, h(-6), None, "Maintenance", maintenant=NOW)
    avant = instantane()
    with pytest.raises(ErreurRegleMetier, match="indisponible"):
        transferer(id_sejour, lit_b)
    assert instantane() == avant
    assert etat(lit_a) == "Occupé" and etat(lit_b) == "Indisponible"


def test_transfert_vers_un_lit_avec_indisponibilite_future_accepte():
    _, _, lit_b, _, id_sejour = decor()
    indisponibilite_model.declarer_indisponibilite(lit_b, h(24), h(48), "Peinture", maintenant=NOW)
    transferer(id_sejour, lit_b)
    assert etat(lit_b) == "Occupé"


def test_transfert_vers_le_lit_actuel_refuse():
    _, lit_a, _, _, id_sejour = decor()
    avant = instantane()
    with pytest.raises(ErreurRegleMetier, match="lit actuel"):
        transferer(id_sejour, lit_a)
    assert instantane() == avant


def test_transfert_lit_inexistant():
    _, _, _, _, id_sejour = decor()
    avant = instantane()
    with pytest.raises(ErreurIntrouvable, match="lit"):
        transferer(id_sejour, 999)
    assert instantane() == avant


def test_transfert_sejour_inexistant():
    id_service = nouveau_service()
    lit = nouveau_lit(id_service, "A-01")
    with pytest.raises(ErreurIntrouvable, match="séjour"):
        transferer(999, lit)


def test_transfert_d_un_sejour_termine_refuse():
    _, _, lit_b, _, id_sejour = decor()
    sejour_model.enregistrer_sortie(id_sejour, h(-6), maintenant=NOW)
    avant = instantane()
    with pytest.raises(ErreurRegleMetier, match="terminé"):
        transferer(id_sejour, lit_b, h(-3))
    assert instantane() == avant


def test_transfert_vers_un_service_desactive_refuse():
    _, lit_a, _, _, id_sejour = decor()
    autre = nouveau_service("Pédiatrie")
    lit_c = nouveau_lit(autre, "B-01")
    service_model.desactiver_service(autre)
    avant = instantane()
    with pytest.raises(ErreurRegleMetier, match="désactivé"):
        transferer(id_sejour, lit_c)
    assert instantane() == avant


def test_transfert_dans_son_propre_service_desactive_reste_possible():
    id_service, _, lit_b, _, id_sejour = decor()
    service_model.desactiver_service(id_service)
    transferer(id_sejour, lit_b)
    assert etat(lit_b) == "Occupé"


@pytest.mark.parametrize("quand", [h(-10), h(-11)])
def test_transfert_anterieur_ou_egal_au_debut_de_l_affectation_refuse(quand):
    _, _, lit_b, _, id_sejour = decor()
    avant = instantane()
    with pytest.raises(ErreurValidation, match="postérieure"):
        transferer(id_sejour, lit_b, quand)
    assert instantane() == avant


def test_transfert_dans_le_futur_refuse():
    _, _, lit_b, _, id_sejour = decor()
    with pytest.raises(ErreurValidation, match="futur"):
        transferer(id_sejour, lit_b, h(1))


@pytest.mark.parametrize("valeur", ["15/06/2026", "2026-06-15", "hier"])
def test_transfert_date_invalide(valeur):
    _, _, lit_b, _, id_sejour = decor()
    with pytest.raises(ErreurValidation):
        transferer(id_sejour, lit_b, valeur)


def test_lit_de_depart_devient_indisponible_si_une_indisponibilite_est_enregistree():
    _, lit_a, lit_b, _, id_sejour = decor()
    indisponibilite_model.declarer_indisponibilite(lit_a, h(1), None, "Réparation", maintenant=NOW)
    mouvement_model.transferer_patient(id_sejour, lit_b, h(2), maintenant=h(3))
    lit = lit_model.obtenir_lit(lit_a)
    assert lit["etat"] == "Indisponible" and lit["motif_indisponibilite"] == "Réparation"


def test_chaine_de_transferts_puis_sortie():
    id_service, lit_a, lit_b, _, id_sejour = decor()
    lit_c = nouveau_lit(id_service, "A-03")
    transferer(id_sejour, lit_b, h(-8))
    transferer(id_sejour, lit_c, h(-5))
    mouvements = mouvement_model.lister_mouvements_sejour(id_sejour)
    assert [m["code_lit"] for m in mouvements] == ["A-01", "A-02", "A-03"]
    assert [m["date_fin"] for m in mouvements] == [h(-8), h(-5), None]
    with pytest.raises(ErreurValidation, match="affectation actuelle"):
        sejour_model.enregistrer_sortie(id_sejour, h(-6), maintenant=NOW)
    assert etat(lit_c) == "Occupé"
    sejour_model.enregistrer_sortie(id_sejour, h(-2), maintenant=NOW)
    assert [etat(l) for l in (lit_a, lit_b, lit_c)] == ["Disponible"] * 3
    types = [m["type_mouvement"] for m in mouvement_model.lister_mouvements_sejour(id_sejour)]
    assert types == ["Admission", "Transfert", "Transfert", "Sortie"]
    assert aucune_double_occupation()


def test_retour_dans_un_lit_precedemment_occupe():
    _, lit_a, lit_b, _, id_sejour = decor()
    transferer(id_sejour, lit_b, h(-8))
    transferer(id_sejour, lit_a, h(-5))
    assert etat(lit_a) == "Occupé" and etat(lit_b) == "Disponible"
    assert aucune_double_occupation()


def test_un_autre_patient_peut_prendre_le_lit_libere_apres_le_transfert():
    id_service, lit_a, lit_b, _, id_sejour = decor()
    second = nouveau_patient()
    transferer(id_sejour, lit_b, h(-5))
    with pytest.raises(ErreurRegleMetier, match="autre séjour"):
        admettre(second, id_service, lit_a, h(-7))
    admettre(second, id_service, lit_a, h(-5))
    assert etat(lit_a) == "Occupé" and etat(lit_b) == "Occupé"
    assert aucune_double_occupation()


def test_transferts_simultanes_vers_le_meme_lit_un_seul_reussit():
    id_service = nouveau_service()
    destination = nouveau_lit(id_service, "CIBLE")
    sejours = []
    for i in range(6):
        lit = nouveau_lit(id_service, f"S-{i}")
        sejours.append(admettre(nouveau_patient(), id_service, lit))

    def tenter(id_sejour):
        try:
            transferer(id_sejour, destination)
            return True
        except ErreurRegleMetier:
            return False

    with ThreadPoolExecutor(max_workers=6) as pool:
        resultats = list(pool.map(tenter, sejours))
    assert resultats.count(True) == 1
    assert aucune_double_occupation()
    assert len(lit_model.lister_lits(etat="Occupé")) == 6
    assert etat(destination) == "Occupé"


def test_t15_panne_sur_la_derniere_etape_annule_tout(monkeypatch):
    _, lit_a, lit_b, _, id_sejour = decor()
    avant = instantane()
    appels = []
    original = mouvement_model.synchroniser_etat_lit

    def echec_au_second_appel(*args, **kwargs):
        appels.append(1)
        if len(appels) == 2:
            raise RuntimeError("panne")
        return original(*args, **kwargs)

    monkeypatch.setattr(mouvement_model, "synchroniser_etat_lit", echec_au_second_appel)
    with pytest.raises(RuntimeError):
        transferer(id_sejour, lit_b)
    assert len(appels) == 2
    assert instantane() == avant
    assert etat(lit_a) == "Occupé" and etat(lit_b) == "Disponible"
    assert sejour_model.obtenir_sejour(id_sejour)["id_lit"] == lit_a
    assert aucune_double_occupation()


def test_t15_panne_mysql_apres_la_cloture_de_l_affectation_annule_tout():
    _, lit_a, lit_b, _, id_sejour = decor()
    with transaction() as curseur:
        curseur.execute(
            "CREATE TRIGGER refus_transfert BEFORE INSERT ON mouvements FOR EACH ROW "
            "BEGIN IF NEW.type_mouvement = 'Transfert' THEN "
            "SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'panne simulée'; END IF; END"
        )
    avant = instantane()
    with pytest.raises(ErreurBaseDeDonnees, match="panne simulée"):
        transferer(id_sejour, lit_b)
    assert instantane() == avant
    ouverts = lire("SELECT id_lit FROM mouvements WHERE date_fin IS NULL")
    assert [m["id_lit"] for m in ouverts] == [lit_a]
    assert etat(lit_a) == "Occupé" and etat(lit_b) == "Disponible"
    assert aucune_double_occupation()


def test_t15_apres_un_echec_le_transfert_peut_etre_refait(monkeypatch):
    _, lit_a, lit_b, _, id_sejour = decor()

    def echec(*args, **kwargs):
        raise RuntimeError("panne")

    with monkeypatch.context() as m:
        m.setattr(mouvement_model, "synchroniser_etat_lit", echec)
        with pytest.raises(RuntimeError):
            transferer(id_sejour, lit_b)
    transferer(id_sejour, lit_b)
    assert etat(lit_a) == "Disponible" and etat(lit_b) == "Occupé"
    assert compte("mouvements") == 2


def maintenant_texte(decalage_heures=0):
    return formater_date_heure(
        datetime.now().replace(microsecond=0) + timedelta(hours=decalage_heures)
    )


def test_controleur_transfert_et_historique():
    id_service = nouveau_service()
    lit_a = nouveau_lit(id_service, "A-01")
    lit_b = nouveau_lit(id_service, "A-02")
    _, id_patient = sejour_controller.creer_patient()
    _, id_sejour = sejour_controller.admettre_patient(id_patient, id_service, lit_a, maintenant_texte(-10))
    succes, id_mouvement = sejour_controller.transferer_patient(id_sejour, lit_b, maintenant_texte(-5))
    assert succes is True and id_mouvement
    succes, mouvements = sejour_controller.lister_mouvements_sejour(id_sejour)
    assert succes and [m["type_mouvement"] for m in mouvements] == ["Admission", "Transfert"]
    assert etat(lit_a) == "Disponible" and etat(lit_b) == "Occupé"


def test_controleur_messages_de_refus():
    id_service = nouveau_service()
    lit_a = nouveau_lit(id_service, "A-01")
    lit_b = nouveau_lit(id_service, "A-02")
    _, p1 = sejour_controller.creer_patient()
    _, p2 = sejour_controller.creer_patient()
    _, s1 = sejour_controller.admettre_patient(p1, id_service, lit_a, maintenant_texte(-10))
    sejour_controller.admettre_patient(p2, id_service, lit_b, maintenant_texte(-9))
    succes, message = sejour_controller.transferer_patient(s1, lit_b)
    assert succes is False and "occupé" in message
    succes, message = sejour_controller.transferer_patient(s1, lit_b, "hier")
    assert succes is False and "AAAA-MM-JJ HH:MM:SS" in message
    succes, message = sejour_controller.transferer_patient(999, lit_b)
    assert succes is False and "n'existe pas" in message
    succes, message = sejour_controller.lister_mouvements_sejour(999)
    assert succes is False and "n'existe pas" in message
    assert sejour_controller.transferer_patient(s1, lit_a)[0] is False


def test_reprise_apres_un_interblocage():
    appels = []

    @avec_reprise
    def operation():
        appels.append(1)
        if len(appels) < 3:
            raise ErreurBaseDeDonnees("Deadlock", 1213)
        return "ok"

    assert operation() == "ok" and len(appels) == 3


def test_reprise_abandonne_apres_le_nombre_maximal_de_tentatives():
    appels = []

    @avec_reprise
    def operation():
        appels.append(1)
        raise ErreurBaseDeDonnees("Deadlock", 1213)

    with pytest.raises(ErreurBaseDeDonnees):
        operation()
    assert len(appels) == 5


def test_reprise_ne_relance_pas_les_autres_erreurs():
    appels = []

    @avec_reprise
    def operation():
        appels.append(1)
        raise ErreurBaseDeDonnees("Autre", 1062)

    with pytest.raises(ErreurBaseDeDonnees):
        operation()
    assert len(appels) == 1