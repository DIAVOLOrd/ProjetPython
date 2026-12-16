from controllers import executer
from models import alerte_model


def alertes_actives(id_service=None):
    def action():
        alerte_model.actualiser_alertes()
        return alerte_model.lister_alertes(id_service, actives_seulement=True)

    return executer(action)


def historique_alertes(id_service=None):
    def action():
        alerte_model.actualiser_alertes()
        return alerte_model.lister_alertes(id_service)

    return executer(action)