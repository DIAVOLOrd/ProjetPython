import functools
import time
from contextlib import contextmanager
from pathlib import Path

import mysql.connector
from mysql.connector import Error as MySQLError

from config.settings import (
    CODE_MYSQL_INTERBLOCAGE,
    DB_CONFIG,
    DB_NAME,
    NOMBRE_TENTATIVES_INTERBLOCAGE,
)

CHEMIN_SCHEMA = Path(__file__).with_name("schema.sql")

TABLES_A_SUPPRIMER = (
    "alertes",
    "indisponibilites",
    "mouvements",
    "sejours",
    "patients",
    "lits",
    "services",
)


class ErreurBaseDeDonnees(Exception):
    def __init__(self, message, code=None):
        super().__init__(message)
        self.code = code


def obtenir_connexion(avec_base=True):
    config = dict(DB_CONFIG)
    if avec_base:
        config["database"] = DB_NAME
    try:
        connexion = mysql.connector.connect(**config)
        connexion.autocommit = False
        return connexion
    except MySQLError as erreur:
        raise ErreurBaseDeDonnees(
            f"Connexion à MySQL impossible : {erreur}", getattr(erreur, "errno", None)
        ) from erreur


@contextmanager
def transaction():
    connexion = obtenir_connexion()
    curseur = connexion.cursor(dictionary=True)
    try:
        yield curseur
        connexion.commit()
    except MySQLError as erreur:
        connexion.rollback()
        raise ErreurBaseDeDonnees(str(erreur), getattr(erreur, "errno", None)) from erreur
    except Exception:
        connexion.rollback()
        raise
    finally:
        curseur.close()
        connexion.close()


def avec_reprise(fonction):
    @functools.wraps(fonction)
    def enveloppe(*args, **kwargs):
        derniere = NOMBRE_TENTATIVES_INTERBLOCAGE - 1
        for tentative in range(NOMBRE_TENTATIVES_INTERBLOCAGE):
            try:
                return fonction(*args, **kwargs)
            except ErreurBaseDeDonnees as erreur:
                if erreur.code != CODE_MYSQL_INTERBLOCAGE or tentative == derniere:
                    raise
                time.sleep(0.05 * (tentative + 1))

    return enveloppe


def lire(sql, params=()):
    connexion = obtenir_connexion()
    curseur = connexion.cursor(dictionary=True)
    try:
        curseur.execute(sql, params)
        return curseur.fetchall()
    except MySQLError as erreur:
        raise ErreurBaseDeDonnees(str(erreur), getattr(erreur, "errno", None)) from erreur
    finally:
        curseur.close()
        connexion.close()


def lire_un(sql, params=()):
    lignes = lire(sql, params)
    return lignes[0] if lignes else None


def creer_base_si_absente():
    connexion = obtenir_connexion(avec_base=False)
    curseur = connexion.cursor()
    try:
        curseur.execute(
            f"CREATE DATABASE IF NOT EXISTS `{DB_NAME}` "
            "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        )
        connexion.commit()
    except MySQLError as erreur:
        raise ErreurBaseDeDonnees(str(erreur), getattr(erreur, "errno", None)) from erreur
    finally:
        curseur.close()
        connexion.close()


def _lire_instructions_schema():
    texte = CHEMIN_SCHEMA.read_text(encoding="utf-8")
    return [morceau.strip() for morceau in texte.split(";") if morceau.strip()]


def initialiser_schema():
    creer_base_si_absente()
    with transaction() as curseur:
        for instruction in _lire_instructions_schema():
            curseur.execute(instruction)


def supprimer_toutes_les_tables():
    with transaction() as curseur:
        curseur.execute("SET FOREIGN_KEY_CHECKS = 0")
        for table in TABLES_A_SUPPRIMER:
            curseur.execute(f"DROP TABLE IF EXISTS `{table}`")
        curseur.execute("SET FOREIGN_KEY_CHECKS = 1")