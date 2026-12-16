# Gestion et optimisation de l'occupation des lits hospitaliers

Application de bureau en Python pour gérer des services et des lits, suivre les séjours, analyser l'occupation et simuler des scénarios. Elle utilise uniquement des données fictives et ne prend aucune décision médicale.

## Prérequis

- Python 3
- Un serveur MySQL démarré en local (MySQL 8.0.16 ou plus récent, ou MariaDB)

## Installation

    pip install -r requirements.txt

## Connexion à la base

Par défaut : serveur `localhost`, port `3306`, utilisateur `root`, mot de passe vide, base `gestion_lits`.
Pour changer ces valeurs, définir les variables d'environnement `LITS_DB_HOST`, `LITS_DB_PORT`, `LITS_DB_USER`, `LITS_DB_PASSWORD` et `LITS_DB_NAME`.

La base et les tables sont créées au premier lancement.

## Lancement

    python main.py

## Données de démonstration

    python seed.py

Attention : cette commande efface toutes les données après confirmation.

## Tests

    python -m pytest

Les tests utilisent la base `gestion_lits_test`, qu'ils vident à chaque test. L'utilisateur MySQL doit pouvoir créer des bases et des déclencheurs.

## Arborescence

| Dossier       | Contenu                                                       |
| ------------- | ------------------------------------------------------------- |
| `config`      | paramètres                                                    |
| `database`    | connexion et schéma                                           |
| `models`      | accès MySQL, règles métier, calculs, simulation               |
| `controllers` | validation des saisies, appels au modèle, gestion des erreurs |
| `views`       | interface PyQt5 et graphiques Matplotlib                      |
| `utils`       | dates et validation                                           |
| `tests`       | tests automatisés                                             |
| `docs`        | documentation et déclaration d'usage de l'IA                  |
