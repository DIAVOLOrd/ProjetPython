# Documentation

## 1. Architecture MVC

- **Modèle** (`models`) : requêtes SQL paramétrées, règles métier, calculs, alertes, simulation.
- **Vue** (`views`) : formulaires, tableaux, filtres, graphiques et messages. Aucune requête SQL.
- **Contrôleur** (`controllers`) : reçoit les actions, valide les saisies, appelle le modèle. `executer` renvoie `(True, résultat)` ou `(False, message)`.

## 2. Base de données

| Table              | Rôle                                                    |
| ------------------ | ------------------------------------------------------- |
| `services`         | services, seuil d'alerte, statut actif                  |
| `lits`             | code, service, état, motif d'indisponibilité            |
| `patients`         | code pseudonymisé et date de création                   |
| `sejours`          | patient, service actuel, admission, sortie, statut      |
| `mouvements`       | lit occupé par un séjour : admission, transfert, sortie |
| `indisponibilites` | périodes pendant lesquelles un lit est inutilisable     |
| `alertes`          | alertes actives et historiques                          |

La colonne `alertes.date_resolution` s'ajoute au schéma du sujet. Elle sépare les alertes actives (valeur vide) de l'historique et évite de créer deux fois la même alerte.

Les opérations à plusieurs écritures sont faites dans une transaction, avec verrouillage des lignes. Un transfert interrompu par un interblocage est relancé, au plus 5 tentatives.

## 3. Règles métier

- Noms de services et codes comparés sans tenir compte de la casse, des accents ni des espaces en trop.
- Un service désactivé ne reçoit ni nouveau lit ni nouvelle admission ; rien n'est supprimé.
- Un lit n'est affecté qu'à un séjour à la fois ; un patient n'a qu'un séjour à la fois.
- Un lit occupé ne peut être ni déclaré indisponible ni changé de service.
- Pas d'admission, de sortie ni de transfert dans le futur. La réservation, facultative, n'est pas développée.
- Format des dates : `AAAA-MM-JJ HH:MM:SS`.

## 4. Méthode de calcul

Les durées sont comptées en heures puis divisées par 24 pour obtenir des journées-lits.

- Taux instantané = lits occupés / (lits occupés + disponibles) × 100.
- Taux sur une période = journées-lits occupées / journées-lits opérationnelles × 100.
- Journées-lits opérationnelles = nombre de lits × durée de la période − journées-lits d'indisponibilité.
- Durée moyenne = somme des durées des séjours terminés / nombre de séjours terminés.
- Un dénominateur nul donne « Non calculable ».

Conventions :

- une période dépassant l'heure actuelle est arrêtée à maintenant ;
- l'occupation prime sur l'indisponibilité, et deux indisponibilités qui se recoupent ne comptent qu'une fois ;
- un transfert entre services compte pour les deux services, une seule fois pour l'établissement ;
- la durée moyenne porte sur les séjours sortis pendant la période, rattachés à leur dernier service ;
- les lits n'ayant pas de date de création, ils sont comptés sur toute la période.

## 5. Alertes

| Alerte                     | Déclenchement                                             |
| -------------------------- | --------------------------------------------------------- |
| Occupation élevée          | taux instantané strictement supérieur au seuil du service |
| Saturation                 | aucun lit disponible dans un service qui a des lits       |
| Indisponibilité importante | plus de 3 lits indisponibles (`SEUIL_LITS_INDISPONIBLES`) |
| Incohérence de séjour      | sortie antérieure ou égale à l'admission, refusée         |
| Conflit d'affectation      | lit déjà affecté, opération refusée                       |

Les trois premières concernent les services actifs et sont recalculées à chaque consultation du tableau de bord ou des alertes.

## 6. Simulation

La simulation lit les données sans rien écrire. La situation initiale reprend les séjours et indisponibilités enregistrés sur la période ; les séjours en cours sont supposés durer jusqu'à sa fin.

- **A, admissions** : chaque admission fictive ajoute une demande égale à la durée supposée (ou à toute la période). La demande au-delà de la capacité est « non accueillie ».
- **B, indisponibilité** : N lits sans indisponibilité sont retirés sur toute la période, les patients pouvant être replacés sur les lits restants.
- **C, réouverture** : les N lits les plus longtemps indisponibles sont rouverts.

Il s'agit d'une estimation moyenne sur la période : elle ne prédit pas les admissions réelles et ne montre pas les pics jour par jour.

## 7. Tests demandés

| Test         | Fichier                     |
| ------------ | --------------------------- |
| T1, T2       | `tests/test_services.py`    |
| T3           | `tests/test_lits.py`        |
| T4 à T8      | `tests/test_sejours.py`     |
| T9, T10, T15 | `tests/test_transferts.py`  |
| T11, T12     | `tests/test_indicateurs.py` |
| T13          | `tests/test_alertes.py`     |
| T14          | `tests/test_simulation.py`  |
