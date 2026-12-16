from datetime import datetime, timedelta

import pytest

from controllers import dashboard_controller
from models import (
    indisponibilite_model,
    lit_model,
    mouvement_model,
    patient_model,
    sejour_model,
    service_model,
)
from models.exceptions import ErreurIntrouvable, ErreurValidation
from models.indicateurs_model import (
    calculer_indicateurs,
    duree_moyenne_sejours,
    evolution_taux,
    formater_indicateur,
    indicateurs_par_service,
    occupation_sur_periode,
    periodes_depassement,
    services_les_plus_occupes,
    taux_instantane,
)
from utils.dates import formater_date_heure

NOW = datetime(2026, 6, 15, 12, 0, 0)


def h(heures=0):
    return NOW + timedelta(hours=heures)


def jour(numero, heure=0):
    return datetime(2026, 3, numero, heure)


def nouveau_service(nom="Chirurgie", seuil=80.0):
    return service_model.creer_service(nom, "Spécialité", seuil)


def admettre(id_service, id_lit, quand):
    id_patient = patient_model.creer_patient(maintenant=NOW)
    return sejour_model.admettre_patient(id_patient, id_service, id_lit, quand, maintenant=NOW)


def indicateurs(id_service=None, debut=None, fin=None):
    return calculer_indicateurs(debut or h(-48), fin or NOW, id_service, maintenant=NOW)


def test_taux_instantane():
    assert taux_instantane(3, 1) == 75


def test_sejour_borne_a_la_periode():
    resultat = occupation_sur_periode([1], [(1, jour(1), jour(8))], [], jour(5), jour(15))
    assert resultat["journees_occupees"] == 3
    assert resultat["taux"] == pytest.approx(30)


def test_indisponibilite_exclue_du_denominateur():
    resultat = occupation_sur_periode(
        [1, 2], [(1, jour(1), jour(6))], [(2, jour(1), jour(6))], jour(1), jour(11)
    )
    assert resultat["journees_operationnelles"] == 15
    assert resultat["heures_indisponibles"] == 120
    assert resultat["lits_indisponibles"] == 1
    assert resultat["taux"] == pytest.approx(100 / 3)


def test_indisponibilites_qui_se_recoupent_comptees_une_fois():
    arrets = [(1, jour(1), jour(4)), (1, jour(2), jour(5))]
    resultat = occupation_sur_periode([1], [], arrets, jour(1), jour(11))
    assert resultat["journees_operationnelles"] == 6


def test_occupation_prioritaire_sur_indisponibilite():
    resultat = occupation_sur_periode(
        [1], [(1, jour(1), jour(5))], [(1, jour(3), jour(7))], jour(1), jour(9)
    )
    assert resultat["journees_occupees"] == 4
    assert resultat["journees_operationnelles"] == 6


def test_duree_moyenne():
    assert duree_moyenne_sejours([(jour(1), jour(3)), (jour(1), jour(2))]) == 1.5
    assert formater_indicateur(1.5, "jours") == "1.5 jours"


def test_depassements_contigus_fusionnes():
    affectations = [(1, jour(2), jour(4)), (1, jour(4), jour(5)), (1, jour(7), None)]
    assert periodes_depassement([1], affectations, [], jour(1), jour(9), 80) == [
        (jour(2), jour(5)),
        (jour(7), jour(9)),
    ]


def test_seuil_atteint_sans_etre_depasse():
    assert periodes_depassement([1, 2], [(1, jour(1), None)], [], jour(1), jour(3), 50) == []


def test_t11_base_sans_sejour():
    id_service = nouveau_service()
    lit_model.creer_lit("A-01", id_service)
    resultat = indicateurs()
    assert resultat["taux_instantane"] == 0 and resultat["taux_periode"] == 0
    assert resultat["duree_moyenne"] is None
    assert resultat["admissions"] == resultat["sorties"] == resultat["transferts"] == 0
    assert resultat["depassements"] == []


def test_base_vide():
    resultat = indicateurs()
    assert resultat["taux_instantane"] is None and resultat["taux_periode"] is None
    assert indicateurs_par_service(h(-48), NOW, maintenant=NOW) == []


def test_t12_aucun_lit_operationnel():
    id_service = nouveau_service()
    id_lit = lit_model.creer_lit("A-01", id_service)
    indisponibilite_model.declarer_indisponibilite(id_lit, h(-72), None, "Travaux", maintenant=NOW)
    resultat = indicateurs(id_service)
    assert formater_indicateur(resultat["taux_instantane"], "%") == "Non calculable"
    assert formater_indicateur(resultat["taux_periode"], "%") == "Non calculable"
    assert resultat["lits"]["indisponibles"] == 1
    assert resultat["heures_indisponibles"] == 48


def test_indicateurs_avec_transfert_entre_services():
    chirurgie = nouveau_service("Chirurgie")
    pediatrie = nouveau_service("Pédiatrie")
    a = lit_model.creer_lit("A-01", chirurgie)
    b = lit_model.creer_lit("B-01", pediatrie)
    id_sejour = admettre(chirurgie, a, h(-36))
    mouvement_model.transferer_patient(id_sejour, b, h(-24), maintenant=NOW)
    sejour_model.enregistrer_sortie(id_sejour, h(-12), maintenant=NOW)

    total = indicateurs()
    assert (total["admissions"], total["transferts"], total["sorties"]) == (1, 1, 1)
    assert total["duree_moyenne"] == 1
    assert total["journees_occupees"] == 1
    assert total["taux_periode"] == pytest.approx(25)

    depart = indicateurs(chirurgie)
    assert (depart["admissions"], depart["transferts"], depart["sorties"]) == (1, 1, 0)
    assert depart["taux_periode"] == pytest.approx(25)
    assert depart["duree_moyenne"] is None

    arrivee = indicateurs(pediatrie)
    assert (arrivee["admissions"], arrivee["transferts"], arrivee["sorties"]) == (0, 1, 1)
    assert arrivee["duree_moyenne"] == 1
    assert [(d["debut"], d["fin"]) for d in arrivee["depassements"]] == [(h(-24), h(-12))]


def test_filtre_par_periode():
    id_service = nouveau_service()
    id_lit = lit_model.creer_lit("A-01", id_service)
    id_sejour = admettre(id_service, id_lit, h(-100))
    sejour_model.enregistrer_sortie(id_sejour, h(-90), maintenant=NOW)
    resultat = indicateurs()
    assert resultat["admissions"] == resultat["sorties"] == 0
    assert resultat["duree_moyenne"] is None and resultat["taux_periode"] == 0


def test_periode_future_limitee_a_maintenant():
    id_service = nouveau_service()
    id_lit = lit_model.creer_lit("A-01", id_service)
    admettre(id_service, id_lit, h(-12))
    assert indicateurs(debut=h(-24), fin=h(240))["taux_periode"] == pytest.approx(50)
    assert indicateurs(debut=h(24), fin=h(48))["taux_periode"] is None


def test_service_le_plus_occupe():
    chirurgie = nouveau_service("Chirurgie")
    pediatrie = nouveau_service("Pédiatrie")
    nouveau_service("Maternité")
    lit_model.creer_lit("A-01", chirurgie)
    b = lit_model.creer_lit("B-01", pediatrie)
    admettre(pediatrie, b, h(-24))
    liste = indicateurs_par_service(h(-48), NOW, maintenant=NOW)
    assert [s["nom"] for s in services_les_plus_occupes(liste)] == ["Pédiatrie"]


def test_periode_et_service_invalides():
    with pytest.raises(ErreurValidation):
        indicateurs(debut=NOW, fin=NOW)
    with pytest.raises(ErreurIntrouvable):
        indicateurs(999)


def test_controleur():
    id_service = nouveau_service()
    lit_model.creer_lit("A-01", id_service)
    debut = formater_date_heure(datetime.now() - timedelta(days=2))
    fin = formater_date_heure(datetime.now())
    succes, resultat = dashboard_controller.obtenir_indicateurs(debut, fin, id_service)
    assert succes and resultat["lits"]["total"] == 1
    succes, resultat = dashboard_controller.obtenir_indicateurs_par_service(debut, fin)
    assert succes and [s["nom"] for s in resultat["plus_occupes"]] == ["Chirurgie"]
    succes, message = dashboard_controller.obtenir_indicateurs("hier", fin)
    assert not succes and "AAAA-MM-JJ HH:MM:SS" in message


def test_evolution_jour_par_jour():
    id_service = nouveau_service()
    id_lit = lit_model.creer_lit("A-01", id_service)
    admettre(id_service, id_lit, datetime(2026, 6, 14, 0, 0))
    points = evolution_taux(datetime(2026, 6, 13), datetime(2026, 6, 20), maintenant=NOW)
    assert [jour.day for jour, _ in points] == [13, 14, 15]
    assert [taux for _, taux in points] == [0, 100, 100]


def test_evolution_sans_lit_et_dans_le_futur():
    points = evolution_taux(h(-1), NOW, maintenant=NOW)
    assert [taux for _, taux in points] == [None]
    assert evolution_taux(h(1), h(2), maintenant=NOW) == []


def test_controleur_tableau_de_bord():
    id_service = nouveau_service(seuil=50.0)
    id_lit = lit_model.creer_lit("A-01", id_service)
    admettre(id_service, id_lit, h(-1))
    debut = formater_date_heure(datetime.now() - timedelta(days=2))
    fin = formater_date_heure(datetime.now())
    succes, donnees = dashboard_controller.obtenir_tableau_de_bord(debut, fin)
    assert succes
    assert donnees["indicateurs"]["lits"]["occupes"] == 1
    assert [s["nom"] for s in donnees["services"]] == ["Chirurgie"]
    assert len(donnees["alertes"]) == 2
    assert donnees["evolution"]