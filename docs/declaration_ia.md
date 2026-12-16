# Déclaration d'usage de l'intelligence artificielle

## Outil utilisé

Claude (Anthropic), comme assistant de programmation.

## Tâches concernées

| Tâche           | Usage                                                                                                         |
| --------------- | ------------------------------------------------------------------------------------------------------------- |
| Base de données | proposition du schéma, ajout de `alertes.date_resolution`                                                     |
| Code            | génération et modification des modèles, contrôleurs, vues, données fictives                                   |
| Erreurs         | correction de réglages absents, du transfert manquant dans le contrôleur, de `requirements.txt`, d'affichages |
| Tests           | création des tests automatisés                                                                                |
| Documentation   | rédaction du README, de la documentation et de ce brouillon                                                   |

## Principales suggestions retenues

- Transactions avec verrouillage des lignes pour éviter la double occupation.
- Durées en heures divisées par 24.
- Résolution des alertes pour éviter les doublons.
- Simulation en journées-lits, sans écriture dans la base.

## Vérifications réalisées par l'IA

255 tests automatisés réussis sous Linux avec MariaDB, et parcours simulé de l'interface sans écran réel.

## Vérifications réalisées par l'étudiant

À compléter avec ce qui a réellement été fait :

- [ ] Tests lancés sur ma machine (résultat : ...)
- [ ] Application essayée onglet par onglet (constats : ...)
- [ ] Code relu et compris (fichiers : ...)
- [ ] Modifications faites par moi-même : ...
