from PyQt5.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from controllers import alerte_controller, dashboard_controller
from views import creer_tableau, remplir_services, remplir_tableau

COLONNES_ALERTES = ["Date et heure", "Type", "Service", "Description", "Règle", "Résolue le"]


def lignes_alertes(alertes):
    return [
        (
            a["date_alerte"],
            a["type_alerte"],
            a["nom_service"],
            a["description"],
            a["regle_declenchee"],
            a["date_resolution"],
        )
        for a in alertes
    ]


class AlertesView(QWidget):
    def __init__(self):
        super().__init__()
        self.service = QComboBox()
        self.historique = QCheckBox("Afficher l'historique")
        bouton = QPushButton("Actualiser")
        self.tableau = creer_tableau(COLONNES_ALERTES)

        filtres = QHBoxLayout()
        filtres.addWidget(QLabel("Service"))
        filtres.addWidget(self.service)
        filtres.addWidget(self.historique)
        filtres.addWidget(bouton)
        filtres.addStretch()

        disposition = QVBoxLayout(self)
        disposition.addLayout(filtres)
        disposition.addWidget(self.tableau)

        bouton.clicked.connect(self.actualiser)
        self.service.currentIndexChanged.connect(self.actualiser)
        self.historique.toggled.connect(self.actualiser)

    def actualiser(self):
        succes, services = dashboard_controller.lister_services()
        if not succes:
            QMessageBox.warning(self, "Erreur", services)
            return
        remplir_services(self.service, services)
        consulter = (
            alerte_controller.historique_alertes
            if self.historique.isChecked()
            else alerte_controller.alertes_actives
        )
        succes, resultat = consulter(self.service.currentData())
        if not succes:
            QMessageBox.warning(self, "Erreur", resultat)
            return
        remplir_tableau(self.tableau, lignes_alertes(resultat))