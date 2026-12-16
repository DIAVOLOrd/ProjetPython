from PyQt5.QtWidgets import (
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from config.settings import SEUIL_OCCUPATION_DEFAUT
from controllers import service_controller
from views import (
    creer_tableau,
    executer_action,
    identifiant_choisi,
    remplir_tableau,
    valeur_ou_erreur,
)


class ServicesView(QWidget):
    def __init__(self):
        super().__init__()
        self.services = {}
        self.nom = QLineEdit()
        self.categorie = QLineEdit()
        self.description = QLineEdit()
        self.seuil = QLineEdit(f"{SEUIL_OCCUPATION_DEFAUT:g}")

        formulaire = QFormLayout()
        formulaire.addRow("Nom", self.nom)
        formulaire.addRow("Catégorie ou spécialité", self.categorie)
        formulaire.addRow("Description (facultative)", self.description)
        formulaire.addRow("Seuil d'alerte (%)", self.seuil)

        boutons = QHBoxLayout()
        for texte, action in (
            ("Créer", self.creer),
            ("Modifier", self.modifier),
            ("Désactiver", self.desactiver),
            ("Vider le formulaire", self.vider),
        ):
            bouton = QPushButton(texte)
            bouton.clicked.connect(action)
            boutons.addWidget(bouton)
        boutons.addStretch()

        self.tableau = creer_tableau(
            ["Nom", "Catégorie", "Description", "Seuil (%)", "Statut"]
        )
        self.tableau.itemSelectionChanged.connect(self.choisir)

        disposition = QVBoxLayout(self)
        disposition.addLayout(formulaire)
        disposition.addLayout(boutons)
        disposition.addWidget(self.tableau)

    def actualiser(self):
        services = valeur_ou_erreur(self, service_controller.lister_services())
        if services is None:
            return
        self.services = {s["id_service"]: s for s in services}
        remplir_tableau(
            self.tableau,
            [
                (
                    s["nom"],
                    s["categorie"],
                    s["description"],
                    f"{s['seuil_occupation']:g}",
                    "Actif" if s["actif"] else "Inactif",
                )
                for s in services
            ],
            list(self.services),
        )

    def choisir(self):
        service = self.services.get(identifiant_choisi(self.tableau))
        if service is None:
            return
        self.nom.setText(service["nom"])
        self.categorie.setText(service["categorie"])
        self.description.setText(service["description"] or "")
        self.seuil.setText(f"{service['seuil_occupation']:g}")

    def vider(self):
        self.tableau.clearSelection()
        for champ in (self.nom, self.categorie, self.description):
            champ.clear()
        self.seuil.setText(f"{SEUIL_OCCUPATION_DEFAUT:g}")

    def _saisie(self):
        return (
            self.nom.text(),
            self.categorie.text(),
            self.seuil.text(),
            self.description.text(),
        )

    def _selection(self):
        id_service = identifiant_choisi(self.tableau)
        if id_service is None:
            QMessageBox.warning(self, "Erreur", "Sélectionnez un service dans le tableau.")
        return id_service

    def creer(self):
        reponse = service_controller.creer_service(*self._saisie())
        if executer_action(self, reponse, "Service enregistré."):
            self.vider()
            self.actualiser()

    def modifier(self):
        id_service = self._selection()
        if id_service is None:
            return
        reponse = service_controller.modifier_service(id_service, *self._saisie())
        if executer_action(self, reponse, "Service modifié."):
            self.actualiser()

    def desactiver(self):
        id_service = self._selection()
        if id_service is None:
            return
        choix = QMessageBox.question(self, "Confirmation", "Désactiver ce service ?")
        if choix != QMessageBox.Yes:
            return
        reponse = service_controller.desactiver_service(id_service)
        if executer_action(self, reponse, "Service désactivé."):
            self.actualiser()