from PyQt5.QtWidgets import QMainWindow, QTabWidget

from views.alertes_view import AlertesView
from views.dashboard_view import DashboardView
from views.lits_view import LitsView
from views.sejours_view import SejoursView
from views.services_view import ServicesView
from views.simulation_view import SimulationView


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Gestion et optimisation de l'occupation des lits hospitaliers")
        self.resize(1200, 800)
        self.onglets = QTabWidget()
        self.onglets.addTab(DashboardView(), "Tableau de bord")
        self.onglets.addTab(ServicesView(), "Services")
        self.onglets.addTab(LitsView(), "Lits")
        self.onglets.addTab(SejoursView(), "Séjours")
        self.onglets.addTab(AlertesView(), "Alertes")
        self.onglets.addTab(SimulationView(), "Simulation")
        self.setCentralWidget(self.onglets)
        self.onglets.currentChanged.connect(self.actualiser)
        self.actualiser()

    def actualiser(self):
        self.onglets.currentWidget().actualiser()