from PyQt5.QtCore import QDateTime, Qt, QTime
from PyQt5.QtWidgets import (
    QComboBox,
    QDateTimeEdit,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from controllers import dashboard_controller
from views import creer_tableau, remplir_services, remplir_tableau
from views.alertes_view import COLONNES_ALERTES, lignes_alertes
from views.graphiques import Graphique

FORMAT_QT = "yyyy-MM-dd HH:mm:ss"

TUILES = [
    ("total", "Lits au total"),
    ("occupes", "Lits occupés"),
    ("disponibles", "Lits disponibles"),
    ("indisponibles", "Lits indisponibles"),
    ("taux_instantane", "Taux instantané"),
    ("taux_periode", "Taux sur la période"),
    ("duree_moyenne", "Durée moyenne des séjours terminés"),
    ("admissions", "Admissions"),
    ("sorties", "Sorties"),
    ("transferts", "Transferts"),
    ("lits_indisponibles", "Lits indisponibles sur la période"),
    ("heures_indisponibles", "Heures d'indisponibilité"),
]


class DashboardView(QWidget):
    def __init__(self):
        super().__init__()
        fin = QDateTime.currentDateTime()
        fin.setTime(QTime(23, 59, 59))
        debut = fin.addDays(-30)
        debut.setTime(QTime(0, 0, 0))

        self.service = QComboBox()
        self.debut = self._champ_date(debut)
        self.fin = self._champ_date(fin)
        bouton = QPushButton("Actualiser")

        filtres = QHBoxLayout()
        for texte, champ in (("Service", self.service), ("Du", self.debut), ("Au", self.fin)):
            filtres.addWidget(QLabel(texte))
            filtres.addWidget(champ)
        filtres.addWidget(bouton)
        filtres.addStretch()

        tuiles = QGridLayout()
        self.valeurs = {}
        for position, (cle, titre) in enumerate(TUILES):
            tuiles.addWidget(self._tuile(cle, titre), position // 4, position % 4)

        self.plus_occupe = QLabel()
        self.comparaison = Graphique()
        self.evolution = Graphique()
        graphiques = QHBoxLayout()
        graphiques.addWidget(self.comparaison)
        graphiques.addWidget(self.evolution)

        self.tableau_services = creer_tableau(
            ["Service", "Disponibles", "Occupés", "Indisponibles", "Taux instantané",
             "Taux sur la période", "Admissions", "Sorties"]
        )
        self.tableau_alertes = creer_tableau(COLONNES_ALERTES)
        self.tableau_depassements = creer_tableau(["Service", "Seuil", "Début", "Fin"])
        onglets = QTabWidget()
        onglets.addTab(self.tableau_services, "Par service")
        onglets.addTab(self.tableau_alertes, "Alertes actives")
        onglets.addTab(self.tableau_depassements, "Dépassements de seuil")
        onglets.setMinimumHeight(220)

        contenu = QWidget()
        disposition = QVBoxLayout(contenu)
        disposition.addLayout(tuiles)
        disposition.addWidget(self.plus_occupe)
        disposition.addLayout(graphiques)
        disposition.addWidget(onglets)
        defilement = QScrollArea()
        defilement.setWidgetResizable(True)
        defilement.setWidget(contenu)

        principale = QVBoxLayout(self)
        principale.addLayout(filtres)
        principale.addWidget(defilement)

        bouton.clicked.connect(self.actualiser)
        self.service.currentIndexChanged.connect(self.actualiser)

    def _champ_date(self, valeur):
        champ = QDateTimeEdit(valeur)
        champ.setDisplayFormat(FORMAT_QT)
        champ.setCalendarPopup(True)
        return champ

    def _tuile(self, cle, titre):
        cadre = QFrame()
        cadre.setFrameShape(QFrame.StyledPanel)
        disposition = QVBoxLayout(cadre)
        libelle = QLabel(titre)
        valeur = QLabel("-")
        valeur.setStyleSheet("font-size: 20px; font-weight: bold;")
        for element in (libelle, valeur):
            element.setAlignment(Qt.AlignCenter)
            disposition.addWidget(element)
        self.valeurs[cle] = valeur
        return cadre

    def actualiser(self):
        succes, services = dashboard_controller.lister_services()
        if not succes:
            QMessageBox.warning(self, "Erreur", services)
            return
        remplir_services(self.service, services)
        succes, donnees = dashboard_controller.obtenir_tableau_de_bord(
            self.debut.dateTime().toString(FORMAT_QT),
            self.fin.dateTime().toString(FORMAT_QT),
            self.service.currentData(),
        )
        if not succes:
            QMessageBox.warning(self, "Erreur", donnees)
            return
        self._afficher(donnees)

    def _afficher(self, donnees):
        formater = dashboard_controller.formater
        indicateurs = donnees["indicateurs"]
        textes = dict(indicateurs["lits"])
        textes.update(
            {
                "taux_instantane": formater(indicateurs["taux_instantane"], "%"),
                "taux_periode": formater(indicateurs["taux_periode"], "%"),
                "duree_moyenne": formater(indicateurs["duree_moyenne"], "jours"),
                "admissions": indicateurs["admissions"],
                "sorties": indicateurs["sorties"],
                "transferts": indicateurs["transferts"],
                "lits_indisponibles": indicateurs["lits_indisponibles"],
                "heures_indisponibles": formater(indicateurs["heures_indisponibles"], "h"),
            }
        )
        for cle, _ in TUILES:
            self.valeurs[cle].setText(str(textes[cle]))

        noms_plus_occupes = ", ".join(s["nom"] for s in donnees["plus_occupes"]) or "aucun"
        self.plus_occupe.setText(
            f"Service au taux le plus élevé sur la période : {noms_plus_occupes}"
        )

        services = donnees["services"]
        self.comparaison.comparer_services(
            [s["nom"] for s in services],
            [s["taux_periode"] for s in services],
            [formater(s["taux_periode"], "%") for s in services],
        )
        self.evolution.evolution(donnees["evolution"])

        remplir_tableau(
            self.tableau_services,
            [
                (
                    s["nom"],
                    s["lits"]["disponibles"],
                    s["lits"]["occupes"],
                    s["lits"]["indisponibles"],
                    formater(s["taux_instantane"], "%"),
                    formater(s["taux_periode"], "%"),
                    s["admissions"],
                    s["sorties"],
                )
                for s in services
            ],
        )
        remplir_tableau(self.tableau_alertes, lignes_alertes(donnees["alertes"]))
        remplir_tableau(
            self.tableau_depassements,
            [
                (d["nom"], formater(d["seuil"], "%"), d["debut"], d["fin"])
                for d in indicateurs["depassements"]
            ],
        )