from datetime import timedelta

from config.settings import (
    ETAT_DISPONIBLE,
    ETAT_INDISPONIBLE,
    ETAT_OCCUPE,
    HEURES_PAR_JOUR,
    MVT_ADMISSION,
    MVT_SORTIE,
    MVT_TRANSFERT,
    NON_CALCULABLE,
    STATUT_TERMINE,
)
from database.connexion import transaction
from models.exceptions import ErreurIntrouvable
from utils.dates import convertir_date_heure, verifier_fin_apres_debut
from utils.dates import maintenant as instant_present


def _fusionner(intervalles):
    fusion = []
    for debut, fin in sorted(intervalles):
        if fusion and debut <= fusion[-1][1]:
            fusion[-1][1] = max(fusion[-1][1], fin)
        else:
            fusion.append([debut, fin])
    return fusion


def _borner(periodes, id_lit, debut_periode, fin_periode):
    bornes = []
    for lit, debut, fin in periodes:
        if lit != id_lit:
            continue
        debut_borne = max(debut, debut_periode)
        fin_bornee = fin_periode if fin is None else min(fin, fin_periode)
        if fin_bornee > debut_borne:
            bornes.append((debut_borne, fin_bornee))
    return _fusionner(bornes)


def _duree(intervalles):
    return sum((fin - debut for debut, fin in intervalles), timedelta())


def _heures(duree):
    return duree.total_seconds() / 3600


def _journees(duree):
    return _heures(duree) / HEURES_PAR_JOUR


def taux_instantane(occupes, disponibles):
    operationnels = occupes + disponibles
    if operationnels == 0:
        return None
    return occupes / operationnels * 100


def occupation_sur_periode(ids_lits, affectations, indisponibilites, debut, fin):
    occupee = timedelta()
    indisponible = timedelta()
    lits_indisponibles = 0
    for id_lit in ids_lits:
        occupations = _borner(affectations, id_lit, debut, fin)
        arrets = _borner(indisponibilites, id_lit, debut, fin)
        duree_occupee = _duree(occupations)
        duree_arretee = _duree(_fusionner(occupations + arrets)) - duree_occupee
        occupee += duree_occupee
        indisponible += duree_arretee
        lits_indisponibles += bool(duree_arretee)
    operationnelle = len(ids_lits) * max(fin - debut, timedelta()) - indisponible
    return {
        "journees_occupees": _journees(occupee),
        "journees_operationnelles": _journees(operationnelle),
        "taux": occupee / operationnelle * 100 if operationnelle else None,
        "heures_indisponibles": _heures(indisponible),
        "lits_indisponibles": lits_indisponibles,
    }


def duree_moyenne_sejours(sejours_termines):
    durees = [sortie - admission for admission, sortie in sejours_termines]
    if not durees:
        return None
    return _journees(sum(durees, timedelta()) / len(durees))


def etats_a_instant(ids_lits, affectations, indisponibilites, instant):
    def couvre(periodes):
        return {
            lit
            for lit, debut, fin in periodes
            if debut <= instant and (fin is None or fin > instant)
        }

    occupes = couvre(affectations)
    arretes = couvre(indisponibilites)
    etats = {ETAT_DISPONIBLE: 0, ETAT_OCCUPE: 0, ETAT_INDISPONIBLE: 0}
    for id_lit in ids_lits:
        if id_lit in occupes:
            etats[ETAT_OCCUPE] += 1
        elif id_lit in arretes:
            etats[ETAT_INDISPONIBLE] += 1
        else:
            etats[ETAT_DISPONIBLE] += 1
    return {
        "disponibles": etats[ETAT_DISPONIBLE],
        "occupes": etats[ETAT_OCCUPE],
        "indisponibles": etats[ETAT_INDISPONIBLE],
        "total": len(ids_lits),
    }


def periodes_depassement(ids_lits, affectations, indisponibilites, debut, fin, seuil):
    concernes = set(ids_lits)
    bornes = {debut, fin}
    for lit, debut_p, fin_p in list(affectations) + list(indisponibilites):
        if lit in concernes:
            bornes.update(b for b in (debut_p, fin_p) if b is not None and debut < b < fin)
    instants = sorted(bornes)
    depassements = []
    for debut_segment, fin_segment in zip(instants, instants[1:]):
        etats = etats_a_instant(ids_lits, affectations, indisponibilites, debut_segment)
        taux = taux_instantane(etats["occupes"], etats["disponibles"])
        if taux is None or taux <= seuil:
            continue
        if depassements and depassements[-1][1] == debut_segment:
            depassements[-1] = (depassements[-1][0], fin_segment)
        else:
            depassements.append((debut_segment, fin_segment))
    return depassements


def formater_indicateur(valeur, unite):
    if valeur is None:
        return NON_CALCULABLE
    return f"{valeur:.1f} {unite}"


def charger_donnees():
    requetes = {
        "services": "SELECT id_service, nom, seuil_occupation FROM services ORDER BY nom",
        "lits": "SELECT id_lit, id_service FROM lits",
        "mouvements": "SELECT id_mouvement, id_sejour, id_lit, date_debut, date_fin, "
        "type_mouvement FROM mouvements ORDER BY id_sejour, date_debut, id_mouvement",
        "indisponibilites": "SELECT id_lit, date_debut, date_fin FROM indisponibilites",
        "sejours": "SELECT id_service, date_admission, date_sortie, statut FROM sejours",
    }
    donnees = {}
    with transaction() as curseur:
        for nom, sql in requetes.items():
            curseur.execute(sql)
            donnees[nom] = curseur.fetchall()
    return donnees


def extraire_periodes(donnees):
    affectations = [
        (m["id_lit"], m["date_debut"], m["date_fin"])
        for m in donnees["mouvements"]
        if m["type_mouvement"] != MVT_SORTIE
    ]
    arrets = [
        (i["id_lit"], i["date_debut"], i["date_fin"]) for i in donnees["indisponibilites"]
    ]
    return affectations, arrets


def _compter_mouvements(mouvements, ids_lits, debut, fin):
    compte = {MVT_ADMISSION: 0, MVT_TRANSFERT: 0, MVT_SORTIE: 0}
    precedent = {}
    for mouvement in mouvements:
        sejour = mouvement["id_sejour"]
        lits = {mouvement["id_lit"]}
        if mouvement["type_mouvement"] == MVT_TRANSFERT:
            lits.add(precedent.get(sejour))
        if debut <= mouvement["date_debut"] < fin and lits & ids_lits:
            compte[mouvement["type_mouvement"]] += 1
        precedent[sejour] = mouvement["id_lit"]
    return compte


def _calculer(donnees, services, id_service, debut, fin, instant):
    ids_lits = [
        lit["id_lit"]
        for lit in donnees["lits"]
        if id_service is None or lit["id_service"] == id_service
    ]
    affectations, arrets = extraire_periodes(donnees)
    fin_observee = max(debut, min(fin, instant))
    etats = etats_a_instant(ids_lits, affectations, arrets, instant)
    mouvements = _compter_mouvements(donnees["mouvements"], set(ids_lits), debut, fin)
    termines = [
        (s["date_admission"], s["date_sortie"])
        for s in donnees["sejours"]
        if s["statut"] == STATUT_TERMINE
        and debut <= s["date_sortie"] < fin
        and (id_service is None or s["id_service"] == id_service)
    ]
    depassements = []
    for service in services:
        lits_service = [
            lit["id_lit"] for lit in donnees["lits"] if lit["id_service"] == service["id_service"]
        ]
        for debut_d, fin_d in periodes_depassement(
            lits_service, affectations, arrets, debut, fin_observee, service["seuil_occupation"]
        ):
            depassements.append(
                {
                    "id_service": service["id_service"],
                    "nom": service["nom"],
                    "seuil": service["seuil_occupation"],
                    "debut": debut_d,
                    "fin": fin_d,
                }
            )
    resultat = occupation_sur_periode(ids_lits, affectations, arrets, debut, fin_observee)
    resultat["taux_periode"] = resultat.pop("taux")
    resultat.update(
        {
            "lits": etats,
            "taux_instantane": taux_instantane(etats["occupes"], etats["disponibles"]),
            "duree_moyenne": duree_moyenne_sejours(termines),
            "admissions": mouvements[MVT_ADMISSION],
            "sorties": mouvements[MVT_SORTIE],
            "transferts": mouvements[MVT_TRANSFERT],
            "depassements": depassements,
        }
    )
    return resultat


def _preparer(date_debut, date_fin, maintenant):
    debut = convertir_date_heure(date_debut, "date de début")
    fin = convertir_date_heure(date_fin, "date de fin")
    verifier_fin_apres_debut(debut, fin, "date de fin")
    return debut, fin, maintenant or instant_present()


def calculer_indicateurs(date_debut, date_fin, id_service=None, maintenant=None):
    debut, fin, instant = _preparer(date_debut, date_fin, maintenant)
    donnees = charger_donnees()
    services = [
        s for s in donnees["services"] if id_service is None or s["id_service"] == id_service
    ]
    if id_service is not None and not services:
        raise ErreurIntrouvable("Ce service n'existe pas.")
    return _calculer(donnees, services, id_service, debut, fin, instant)


def indicateurs_par_service(date_debut, date_fin, maintenant=None):
    debut, fin, instant = _preparer(date_debut, date_fin, maintenant)
    donnees = charger_donnees()
    return [
        {
            "id_service": service["id_service"],
            "nom": service["nom"],
            **_calculer(donnees, [service], service["id_service"], debut, fin, instant),
        }
        for service in donnees["services"]
    ]


def evolution_taux(date_debut, date_fin, id_service=None, maintenant=None):
    debut, fin, instant = _preparer(date_debut, date_fin, maintenant)
    donnees = charger_donnees()
    ids_lits = [
        lit["id_lit"]
        for lit in donnees["lits"]
        if id_service is None or lit["id_service"] == id_service
    ]
    affectations, arrets = extraire_periodes(donnees)
    limite = min(fin, instant)
    points = []
    courant = debut
    while courant < limite:
        minuit = courant.replace(hour=0, minute=0, second=0) + timedelta(days=1)
        suivant = min(minuit, limite)
        taux = occupation_sur_periode(ids_lits, affectations, arrets, courant, suivant)["taux"]
        points.append((courant.date(), taux))
        courant = suivant
    return points


def services_les_plus_occupes(indicateurs):
    calculables = [i for i in indicateurs if i["taux_periode"] is not None]
    if not calculables:
        return []
    maximum = max(i["taux_periode"] for i in calculables)
    return [i for i in calculables if i["taux_periode"] == maximum]