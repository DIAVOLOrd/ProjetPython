from database.connexion import ErreurBaseDeDonnees
from models.exceptions import ErreurMetier


def executer(fonction, *args, **kwargs):
    try:
        return True, fonction(*args, **kwargs)
    except ErreurMetier as erreur:
        return False, str(erreur)
    except ErreurBaseDeDonnees as erreur:
        return False, f"Erreur de base de données : {erreur}"
    