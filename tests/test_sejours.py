from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import pytest

from controllers import sejour_controller
from database.connexion import lire
from models import indisponibilite_model, lit_model, patient_model, sejour_model, service_model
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


def nouveau_lit(id_service, code="A-01"):
    return lit_model.creer_lit(code, id_service)


def nouveau_patient(code=None):
    return patient_model.creer_patient(code, maintenant=NOW)


def decor():
    id_service = nouveau_service()
    return id_service, nouveau_lit(id_service), nouveau_patient()


def admettre(id_patient, id_service, id_lit, quand=None):
    return sejour_model.admettre_patient(
        id_patient, id_service, id_lit, quand if quand is not None else h(-5), maintenant=NOW
    )


def compte(table):
    return lire(f"SELECT COUNT(*) AS n FROM {table}")[0]["n"]


def etat(id_lit):
    return lit_model.obtenir_lit(id_lit)["etat"]


def test_creation_patient_avec_code_fourni():
    id_patient = patient_model.creer_patient("  PSEUDO-7 ", maintenant=NOW)
    patient = patient_model.obtenir_patient(id_patient)
    assert patient["code_patient"] == "PSEUDO-7"
    assert patient["date_creation"] == NOW


def test_creation_patient_avec_code_genere():
    premier = patient_model.obtenir_patient(patient_model.creer_patient(maintenant=NOW))
    second = patient_model.obtenir_patient(patient_model.creer_patient("", maintenant=NOW))
    assert premier["code_patient"] == "PAT-0001"
    assert second["code_patient"] == "PAT-0002"


def test_code_genere_evite_un_code_deja_pris():
    patient_model.creer_patient("pat-0002", maintenant=NOW)
    id_patient = patient_model.creer_patient(maintenant=NOW)
    assert patient_model.obtenir_patient(id_patient)["code_patient"] == "PAT-0003"


@pytest.mark.parametrize("variante", ["PAT-1", "pat-1", "  Pat-1 "])
def test_code_patient_existant_refuse(variante):
    patient_model.creer_patient("PAT-1", maintenant=NOW)
    with pytest.raises(ErreurDoublon):
        patient_model.creer_patient(variante, maintenant=NOW)
    assert compte("patients") == 1


def test_code_patient_trop_long():
    with pytest.raises(ErreurValidation):
        patient_model.creer_patient("x" * 31, maintenant=NOW)
    assert patient_model.creer_patient("x" * 30, maintenant=NOW)


def test_rechercher_et_lister_patients():
    id_a = nouveau_patient("A")
    id_b = nouveau_patient("B")
    assert patient_model.rechercher_patient("a")["id_patient"] == id_a
    assert [p["id_patient"] for p in patient_model.lister_patients()] == [id_a, id_b]
    with pytest.raises(ErreurIntrouvable):
        patient_model.rechercher_patient("Z")
    with pytest.raises(ErreurIntrouvable):
        patient_model.obtenir_patient(999)
    with pytest.raises(ErreurValidation):
        patient_model.rechercher_patient("  ")


def test_t4_admission_dans_un_lit_disponible():
    id_service, id_lit, id_patient = decor()
    id_sejour = admettre(id_patient, id_service, id_lit)
    sejour = sejour_model.obtenir_sejour(id_sejour)
    assert sejour["statut"] == "En cours"
    assert sejour["date_admission"] == h(-5)
    assert sejour["date_sortie"] is None
    assert sejour["id_lit"] == id_lit and sejour["code_lit"] == "A-01"
    assert sejour["code_patient"] == "PAT-0001" and sejour["nom_service"] == "Chirurgie"
    assert etat(id_lit) == "Occupé"
    mouvements = lit_model.historique_affectations(id_lit)
    assert len(mouvements) == 1
    assert mouvements[0]["type_mouvement"] == "Admission"
    assert mouvements[0]["date_debut"] == h(-5) and mouvements[0]["date_fin"] is None


def test_admission_sans_date_utilise_l_instant_present():
    id_service, id_lit, id_patient = decor()
    id_sejour = sejour_model.admettre_patient(id_patient, id_service, id_lit, None, maintenant=NOW)
    assert sejour_model.obtenir_sejour(id_sejour)["date_admission"] == NOW


def test_admission_avec_date_en_texte():
    id_service, id_lit, id_patient = decor()
    id_sejour = sejour_model.admettre_patient(
        id_patient, id_service, id_lit, "2026-06-15 08:30:00", maintenant=NOW
    )
    assert sejour_model.obtenir_sejour(id_sejour)["date_admission"] == datetime(2026, 6, 15, 8, 30)


@pytest.mark.parametrize("valeur", ["15/06/2026", "2026-06-15", "hier"])
def test_admission_date_invalide(valeur):
    id_service, id_lit, id_patient = decor()
    with pytest.raises(ErreurValidation):
        admettre(id_patient, id_service, id_lit, valeur)
    assert compte("sejours") == 0


def test_admission_dans_le_futur_refusee():
    id_service, id_lit, id_patient = decor()
    with pytest.raises(ErreurValidation):
        admettre(id_patient, id_service, id_lit, h(1))
    assert compte("sejours") == 0 and etat(id_lit) == "Disponible"


def test_t5_admission_dans_un_lit_indisponible_refusee():
    id_service, id_lit, id_patient = decor()
    indisponibilite_model.declarer_indisponibilite(id_lit, h(-2), None, "Maintenance", maintenant=NOW)
    with pytest.raises(ErreurRegleMetier, match="indisponible"):
        admettre(id_patient, id_service, id_lit)
    assert compte("sejours") == 0 and compte("mouvements") == 0
    assert etat(id_lit) == "Indisponible"


def test_admission_refusee_si_une_indisponibilite_chevauche_le_sejour():
    id_service, id_lit, id_patient = decor()
    indisponibilite_model.declarer_indisponibilite(id_lit, h(-3), h(-1), "Nettoyage", maintenant=NOW)
    with pytest.raises(ErreurRegleMetier, match="indisponible"):
        admettre(id_patient, id_service, id_lit, h(-5))
    assert compte("sejours") == 0


def test_admission_acceptee_si_l_indisponibilite_est_terminee_avant():
    id_service, id_lit, id_patient = decor()
    indisponibilite_model.declarer_indisponibilite(id_lit, h(-9), h(-6), "Nettoyage", maintenant=NOW)
    admettre(id_patient, id_service, id_lit, h(-5))
    assert etat(id_lit) == "Occupé"


def test_admission_acceptee_avec_indisponibilite_future():
    id_service, id_lit, id_patient = decor()
    indisponibilite_model.declarer_indisponibilite(id_lit, h(24), h(48), "Peinture", maintenant=NOW)
    admettre(id_patient, id_service, id_lit)
    assert etat(id_lit) == "Occupé"


def test_t6_admission_dans_un_lit_deja_occupe_refusee():
    id_service, id_lit, premier = decor()
    second = nouveau_patient()
    id_sejour = admettre(premier, id_service, id_lit)
    with pytest.raises(ErreurRegleMetier, match="occupé"):
        admettre(second, id_service, id_lit, h(-1))
    assert compte("sejours") == 1 and compte("mouvements") == 1
    assert sejour_model.obtenir_sejour(id_sejour)["id_patient"] == premier
    assert etat(id_lit) == "Occupé"


def test_admission_patient_inexistant():
    id_service, id_lit, _ = decor()
    with pytest.raises(ErreurIntrouvable, match="patient"):
        admettre(999, id_service, id_lit)
    assert compte("sejours") == 0


def test_admission_service_inexistant():
    _, id_lit, id_patient = decor()
    with pytest.raises(ErreurIntrouvable, match="service"):
        admettre(id_patient, 999, id_lit)


def test_admission_lit_inexistant():
    id_service, _, id_patient = decor()
    with pytest.raises(ErreurIntrouvable, match="lit"):
        admettre(id_patient, id_service, 999)


def test_admission_dans_un_service_desactive_refusee():
    id_service, id_lit, id_patient = decor()
    service_model.desactiver_service(id_service)
    with pytest.raises(ErreurRegleMetier, match="désactivé"):
        admettre(id_patient, id_service, id_lit)
    assert compte("sejours") == 0


def test_admission_dans_un_lit_d_un_autre_service_refusee():
    id_service, _, id_patient = decor()
    autre = nouveau_service("Pédiatrie")
    lit_autre = nouveau_lit(autre, "B-01")
    with pytest.raises(ErreurRegleMetier, match="n'appartient pas"):
        admettre(id_patient, id_service, lit_autre)
    assert etat(lit_autre) == "Disponible"


def test_un_patient_ne_peut_pas_avoir_deux_sejours_en_cours():
    id_service, id_lit, id_patient = decor()
    second_lit = nouveau_lit(id_service, "A-02")
    admettre(id_patient, id_service, id_lit)
    with pytest.raises(ErreurRegleMetier, match="séjour en cours"):
        admettre(id_patient, id_service, second_lit, h(-1))
    assert compte("sejours") == 1 and etat(second_lit) == "Disponible"


def test_t7_sortie_anterieure_a_l_admission_refusee():
    id_service, id_lit, id_patient = decor()
    id_sejour = admettre(id_patient, id_service, id_lit)
    with pytest.raises(ErreurValidation, match="postérieure"):
        sejour_model.enregistrer_sortie(id_sejour, h(-6), maintenant=NOW)
    sejour = sejour_model.obtenir_sejour(id_sejour)
    assert sejour["statut"] == "En cours" and sejour["date_sortie"] is None
    assert etat(id_lit) == "Occupé"


def test_sortie_egale_a_l_admission_refusee():
    id_service, id_lit, id_patient = decor()
    id_sejour = admettre(id_patient, id_service, id_lit)
    with pytest.raises(ErreurValidation):
        sejour_model.enregistrer_sortie(id_sejour, h(-5), maintenant=NOW)
    assert sejour_model.obtenir_sejour(id_sejour)["statut"] == "En cours"


def test_t8_sortie_d_un_sejour_en_cours():
    id_service, id_lit, id_patient = decor()
    id_sejour = admettre(id_patient, id_service, id_lit)
    sejour_model.enregistrer_sortie(id_sejour, h(-1), maintenant=NOW)
    sejour = sejour_model.obtenir_sejour(id_sejour)
    assert sejour["statut"] == "Terminé" and sejour["date_sortie"] == h(-1)
    assert sejour["code_lit"] == "A-01"
    lit = lit_model.obtenir_lit(id_lit)
    assert lit["etat"] == "Disponible" and lit["motif_indisponibilite"] is None
    mouvements = lit_model.historique_affectations(id_lit)
    assert [m["type_mouvement"] for m in mouvements] == ["Admission", "Sortie"]
    assert mouvements[0]["date_fin"] == h(-1)
    assert mouvements[1]["date_debut"] == h(-1) and mouvements[1]["date_fin"] == h(-1)


def test_sortie_laisse_le_lit_indisponible_si_une_indisponibilite_est_enregistree():
    id_service, id_lit, id_patient = decor()
    id_sejour = admettre(id_patient, id_service, id_lit)
    indisponibilite_model.declarer_indisponibilite(id_lit, h(1), None, "Réparation", maintenant=NOW)
    sejour_model.enregistrer_sortie(id_sejour, h(2), maintenant=h(3))
    lit = lit_model.obtenir_lit(id_lit)
    assert lit["etat"] == "Indisponible" and lit["motif_indisponibilite"] == "Réparation"


def test_sortie_d_un_sejour_deja_termine_refusee():
    id_service, id_lit, id_patient = decor()
    id_sejour = admettre(id_patient, id_service, id_lit)
    sejour_model.enregistrer_sortie(id_sejour, h(-1), maintenant=NOW)
    with pytest.raises(ErreurRegleMetier, match="déjà terminé"):
        sejour_model.enregistrer_sortie(id_sejour, h(-0.5), maintenant=NOW)
    assert sejour_model.obtenir_sejour(id_sejour)["date_sortie"] == h(-1)
    assert compte("mouvements") == 2


def test_sortie_d_un_sejour_inexistant():
    with pytest.raises(ErreurIntrouvable):
        sejour_model.enregistrer_sortie(999, h(-1), maintenant=NOW)


def test_sortie_dans_le_futur_refusee():
    id_service, id_lit, id_patient = decor()
    id_sejour = admettre(id_patient, id_service, id_lit)
    with pytest.raises(ErreurValidation, match="futur"):
        sejour_model.enregistrer_sortie(id_sejour, h(1), maintenant=NOW)
    assert sejour_model.obtenir_sejour(id_sejour)["statut"] == "En cours"


@pytest.mark.parametrize("valeur", ["", None, "15/06/2026", "2026-06-15"])
def test_sortie_date_invalide(valeur):
    id_service, id_lit, id_patient = decor()
    id_sejour = admettre(id_patient, id_service, id_lit)
    with pytest.raises(ErreurValidation):
        sejour_model.enregistrer_sortie(id_sejour, valeur, maintenant=NOW)
    assert sejour_model.obtenir_sejour(id_sejour)["statut"] == "En cours"


def test_apres_la_sortie_le_lit_peut_recevoir_un_autre_patient():
    id_service, id_lit, premier = decor()
    second = nouveau_patient()
    id_sejour = admettre(premier, id_service, id_lit, h(-10))
    sejour_model.enregistrer_sortie(id_sejour, h(-4), maintenant=NOW)
    nouveau = admettre(second, id_service, id_lit, h(-3))
    assert sejour_model.obtenir_sejour(nouveau)["statut"] == "En cours"
    assert etat(id_lit) == "Occupé"


def test_un_sejour_termine_n_occupe_plus_le_lit_apres_sa_sortie():
    id_service, id_lit, premier = decor()
    second = nouveau_patient()
    id_sejour = admettre(premier, id_service, id_lit, h(-10))
    sejour_model.enregistrer_sortie(id_sejour, h(-4), maintenant=NOW)
    with pytest.raises(ErreurRegleMetier, match="autre séjour"):
        admettre(second, id_service, id_lit, h(-6))
    admettre(second, id_service, id_lit, h(-4))
    assert compte("sejours") == 2


def test_un_patient_peut_etre_admis_de_nouveau_apres_sa_sortie():
    id_service, id_lit, id_patient = decor()
    second_lit = nouveau_lit(id_service, "A-02")
    premier = admettre(id_patient, id_service, id_lit, h(-10))
    sejour_model.enregistrer_sortie(premier, h(-6), maintenant=NOW)
    second = admettre(id_patient, id_service, second_lit, h(-5))
    assert len(sejour_model.lister_sejours(id_patient=id_patient)) == 2
    assert sejour_model.obtenir_sejour(second)["statut"] == "En cours"


def test_admission_chevauchant_un_sejour_termine_du_meme_patient_refusee():
    id_service, id_lit, id_patient = decor()
    second_lit = nouveau_lit(id_service, "A-02")
    premier = admettre(id_patient, id_service, id_lit, h(-10))
    sejour_model.enregistrer_sortie(premier, h(-4), maintenant=NOW)
    with pytest.raises(ErreurRegleMetier, match="sur cette période"):
        admettre(id_patient, id_service, second_lit, h(-6))


def test_les_sejours_termines_sont_conserves():
    id_service, id_lit, id_patient = decor()
    id_sejour = admettre(id_patient, id_service, id_lit)
    sejour_model.enregistrer_sortie(id_sejour, h(-1), maintenant=NOW)
    termines = sejour_model.lister_sejours(statut="Terminé")
    assert [s["id_sejour"] for s in termines] == [id_sejour]
    assert sejour_model.lister_sejours(statut="En cours") == []


def test_lister_sejours_avec_filtres_et_ordre():
    s1 = nouveau_service("Chirurgie")
    s2 = nouveau_service("Pédiatrie")
    l1 = nouveau_lit(s1, "A-01")
    l2 = nouveau_lit(s2, "B-01")
    p1, p2 = nouveau_patient(), nouveau_patient()
    ancien = admettre(p1, s1, l1, h(-20))
    sejour_model.enregistrer_sortie(ancien, h(-10), maintenant=NOW)
    recent = admettre(p1, s1, l1, h(-5))
    autre = admettre(p2, s2, l2, h(-8))
    assert [s["id_sejour"] for s in sejour_model.lister_sejours()] == [recent, autre, ancien]
    assert [s["id_sejour"] for s in sejour_model.lister_sejours(id_patient=p1)] == [recent, ancien]
    assert [s["id_sejour"] for s in sejour_model.lister_sejours(id_service=s2)] == [autre]
    assert [s["id_sejour"] for s in sejour_model.lister_sejours(p1, s1, "Terminé")] == [ancien]
    assert sejour_model.lister_sejours(id_patient=999) == []


def test_lister_sejours_statut_invalide():
    with pytest.raises(ErreurValidation):
        sejour_model.lister_sejours(statut="Fini")


def test_consulter_sejour_inexistant():
    with pytest.raises(ErreurIntrouvable):
        sejour_model.obtenir_sejour(999)


def test_admission_echouee_en_cours_de_route_ne_laisse_rien(monkeypatch):
    id_service, id_lit, id_patient = decor()

    def echec(*args, **kwargs):
        raise RuntimeError("panne")

    monkeypatch.setattr(sejour_model, "synchroniser_etat_lit", echec)
    with pytest.raises(RuntimeError):
        admettre(id_patient, id_service, id_lit)
    assert compte("sejours") == 0 and compte("mouvements") == 0
    assert etat(id_lit) == "Disponible"


def test_sortie_echouee_en_cours_de_route_conserve_l_etat_initial(monkeypatch):
    id_service, id_lit, id_patient = decor()
    id_sejour = admettre(id_patient, id_service, id_lit)

    def echec(*args, **kwargs):
        raise RuntimeError("panne")

    monkeypatch.setattr(sejour_model, "synchroniser_etat_lit", echec)
    with pytest.raises(RuntimeError):
        sejour_model.enregistrer_sortie(id_sejour, h(-1), maintenant=NOW)
    sejour = sejour_model.obtenir_sejour(id_sejour)
    assert sejour["statut"] == "En cours" and sejour["date_sortie"] is None
    assert compte("mouvements") == 1
    assert lit_model.historique_affectations(id_lit)[0]["date_fin"] is None
    assert etat(id_lit) == "Occupé"


def maintenant_texte(decalage_heures=0):
    return formater_date_heure(
        datetime.now().replace(microsecond=0) + timedelta(hours=decalage_heures)
    )


def test_controleur_creation_patient():
    succes, id_patient = sejour_controller.creer_patient("  ")
    assert succes is True
    assert sejour_controller.obtenir_patient(id_patient)[1]["code_patient"] == "PAT-0001"
    succes, message = sejour_controller.creer_patient("pat-0001")
    assert succes is False and "existe déjà" in message
    assert sejour_controller.rechercher_patient("PAT-0001")[0] is True
    succes, message = sejour_controller.rechercher_patient("Z")
    assert succes is False and "Aucun patient" in message
    assert len(sejour_controller.lister_patients()[1]) == 1


def test_controleur_cycle_admission_sortie():
    id_service = nouveau_service()
    id_lit = nouveau_lit(id_service)
    _, id_patient = sejour_controller.creer_patient()
    succes, id_sejour = sejour_controller.admettre_patient(
        id_patient, id_service, id_lit, maintenant_texte(-5)
    )
    assert succes is True and etat(id_lit) == "Occupé"
    succes, message = sejour_controller.admettre_patient(id_patient, id_service, id_lit)
    assert succes is False and "séjour en cours" in message
    succes, message = sejour_controller.enregistrer_sortie(id_sejour, maintenant_texte(-6))
    assert succes is False and "postérieure" in message
    assert sejour_controller.enregistrer_sortie(id_sejour, maintenant_texte(-1)) == (True, None)
    assert etat(id_lit) == "Disponible"
    succes, message = sejour_controller.enregistrer_sortie(id_sejour, maintenant_texte(-1))
    assert succes is False and "déjà terminé" in message
    assert sejour_controller.obtenir_sejour(id_sejour)[1]["statut"] == "Terminé"
    assert len(sejour_controller.lister_sejours(statut="Terminé")[1]) == 1


def test_controleur_admission_sans_date_et_messages_d_erreur():
    id_service = nouveau_service()
    id_lit = nouveau_lit(id_service)
    _, id_patient = sejour_controller.creer_patient()
    assert sejour_controller.admettre_patient(id_patient, id_service, id_lit, "")[0] is True
    succes, message = sejour_controller.admettre_patient(999, id_service, id_lit)
    assert succes is False and "patient" in message
    succes, message = sejour_controller.admettre_patient(id_patient, id_service, id_lit, "hier")
    assert succes is False and "AAAA-MM-JJ HH:MM:SS" in message
    succes, message = sejour_controller.lister_sejours(statut="Fini")
    assert succes is False and "invalide" in message
    succes, message = sejour_controller.obtenir_sejour(999)
    assert succes is False and "n'existe pas" in message


def tenter(fonction, *args):
    try:
        fonction(*args)
        return True
    except ErreurRegleMetier:
        return False


def test_admissions_simultanees_dans_le_meme_lit_une_seule_reussit():
    id_service, id_lit, _ = decor()
    patients = [nouveau_patient() for _ in range(6)]
    with ThreadPoolExecutor(max_workers=6) as pool:
        resultats = list(pool.map(lambda p: tenter(admettre, p, id_service, id_lit, h(-1)), patients))
    assert resultats.count(True) == 1
    assert compte("sejours") == 1 and compte("mouvements") == 1
    assert etat(id_lit) == "Occupé"


def test_admissions_simultanees_du_meme_patient_une_seule_reussit():
    id_service, _, id_patient = decor()
    lits = [nouveau_lit(id_service, f"L-{i}") for i in range(6)]
    with ThreadPoolExecutor(max_workers=6) as pool:
        resultats = list(pool.map(lambda l: tenter(admettre, id_patient, id_service, l, h(-1)), lits))
    assert resultats.count(True) == 1
    assert compte("sejours") == 1
    assert len(lit_model.lister_lits(etat="Occupé")) == 1