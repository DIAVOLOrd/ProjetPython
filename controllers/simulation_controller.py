from controllers import executer
from models import service_model, simulation_model
from models.simulation_model import SCENARIO_ADMISSIONS, SCENARIOS


def lister_services():
    return executer(service_model.lister_services)


def simuler(scenario, id_service, date_debut, date_fin, nombre, duree_sejour=None):
    return executer(
        simulation_model.simuler,
        scenario,
        id_service,
        date_debut,
        date_fin,
        nombre,
        duree_sejour,
    )