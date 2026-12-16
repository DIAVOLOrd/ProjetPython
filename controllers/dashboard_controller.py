from controllers import executer
from models import alerte_model, indicateurs_model, service_model


def lister_services():
    return executer(service_model.lister_services)


def formater(valeur, unite):
    return indicateurs_model.formater_indicateur(valeur, unite)


def obtenir_indicateurs(date_debut, date_fin, id_service=None):
    return executer(indicateurs_model.calculer_indicateurs, date_debut, date_fin, id_service)


def obtenir_indicateurs_par_service(date_debut, date_fin):
    def action():
        indicateurs = indicateurs_model.indicateurs_par_service(date_debut, date_fin)
        return {
            "services": indicateurs,
            "plus_occupes": indicateurs_model.services_les_plus_occupes(indicateurs),
        }

    return executer(action)


def obtenir_tableau_de_bord(date_debut, date_fin, id_service=None):
    def action():
        alerte_model.actualiser_alertes()
        services = indicateurs_model.indicateurs_par_service(date_debut, date_fin)
        return {
            "indicateurs": indicateurs_model.calculer_indicateurs(
                date_debut, date_fin, id_service
            ),
            "services": services,
            "plus_occupes": indicateurs_model.services_les_plus_occupes(services),
            "evolution": indicateurs_model.evolution_taux(date_debut, date_fin, id_service),
            "alertes": alerte_model.lister_alertes(id_service, actives_seulement=True),
        }

    return executer(action)