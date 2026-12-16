from PyQt5.QtCore import QDateTime
from PyQt5.QtWidgets import (
    QComboBox,
    QDateTimeEdit,
    QFormLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from controllers import dashboard_controller, simulation_controller
from controllers.simulation_controller import SCENARIO_ADMISSIONS, SCENARIOS
from views import (
    creer_tableau,
    remplir_liste,
    remplir_services,
    remplir_tableau,
    valeur_ou_erreur,
)

FORMAT_QT = "yyyy-MM-dd HH:mm:ss"

LIGNES = [
    ("capacite", "Capacité opérationnelle moyenne", "lits"),
    ("lits_occupes", "Lits occupés en moyenne", "lits"),
    ("lits_libres", "Lits libres en moyenne", "lits"),
    ("taux", "Taux d'occupation estimé", "%"),
    ("lits_indisponibles", "Lits indisponibles sur la période", "lits"),
    ("journees_non_accueillies", "Demande non accueillie", "journées-lits"),
]

HYPOTHESES = (
    "Estimation sur des données fictives, sans prédiction des admissions réelles. "
    "Les séjours en cours sont supposés durer jusqu'à la fin de la période. "
    "Aucune donnée enregistrée n'est modifiée."
)


class SimulationView(QWidget):
    def __init__(self):
        super().__init__()
        self.scenario = QComboBox()
        remplir_liste(self.scenario, [(s, s) for s in SCENARIOS])
        self.service = QComboBox()
        maintenant = QDateTime.currentDateTime()
        self.debut = self._champ_date(maintenant)
        self.fin = self._champ_date(maintenant.addDays(7))
        self.nombre = QLineEdit("1")
        self.duree = QLineEdit()
        self.duree.setPlaceholderText("vide = toute la période")
        bouton = QPushButton("Simuler")

        formulaire = QFormLayout()
        formulaire.addRow("Scénario", self.scenario)
        formulaire.addRow("Service", self.service)
        formulaire.addRow("Du", self.debut)
        formulaire.addRow("Au", self.fin)
        formulaire.addRow("Nombre d'admissions ou de lits", self.nombre)
        formulaire.addRow("Durée de séjour supposée (jours)", self.duree)
        formulaire.addRow(bouton)

        hypotheses = QLabel(HYPOTHESES)
        hypotheses.setWordWrap(True)
        self.parametres = QLabel()
        self.parametres.setWordWrap(True)
        self.resultats = creer_tableau(
            ["Indicateur", "Situation initiale", "Situation simulée", "Différence"]
        )
        self.alertes = creer_tableau(["Alerte", "Description"])

        disposition = QVBoxLayout(self)
        disposition.addWidget(hypotheses)
        disposition.addLayout(formulaire)
        disposition.addWidget(self.parametres)
        disposition.addWidget(self.resultats, 2)
        disposition.addWidget(QLabel("Alertes éventuelles de la situation simulée"))
        disposition.addWidget(self.alertes, 1)

        bouton.clicked.connect(self.simuler)
        self.scenario.currentIndexChanged.connect(self._adapter)

    def _champ_date(self, valeur):
        champ = QDateTimeEdit(valeur)
        champ.setDisplayFormat(FORMAT_QT)
        champ.setCalendarPopup(True)
        return champ

    def _adapter(self):
        self.duree.setEnabled(self.scenario.currentData() == SCENARIO_ADMISSIONS)
        self._effacer()

    def _effacer(self):
        self.parametres.clear()
        self.resultats.setRowCount(0)
        self.alertes.setRowCount(0)

    def actualiser(self):
        services = valeur_ou_erreur(self, simulation_controller.lister_services())
        if services is not None:
            remplir_services(self.service, services, premier=None)
            self._effacer()

    def simuler(self):
        self._effacer()
        resultat = valeur_ou_erreur(
            self,
            simulation_controller.simuler(
                self.scenario.currentData(),
                self.service.currentData(),
                self.debut.dateTime().toString(FORMAT_QT),
                self.fin.dateTime().toString(FORMAT_QT),
                self.nombre.text(),
                self.duree.text(),
            ),
        )
        if resultat is not None:
            self._afficher(resultat)

    def _afficher(self, resultat):
        p = resultat["parametres"]
        texte = (
            f"Paramètres : {p['scenario']}, service {p['service']}, "
            f"du {p['debut']} au {p['fin']}, nombre : {p['nombre']}"
        )
        if p["duree_sejour"] is not None:
            texte += f", durée de séjour supposée : {p['duree_sejour']:.1f} jours"
        self.parametres.setText(texte)
        def formater(valeur, unite):
            if isinstance(valeur, int):
                return f"{valeur} {unite}"
            return dashboard_controller.formater(valeur, unite)

        remplir_tableau(
            self.resultats,
            [
                (
                    titre,
                    formater(resultat["initiale"][cle], unite),
                    formater(resultat["simulee"][cle], unite),
                    formater(resultat["difference"][cle], unite),
                )
                for cle, titre, unite in LIGNES
            ],
        )
        remplir_tableau(self.alertes, resultat["alertes"])