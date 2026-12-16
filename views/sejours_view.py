from PyQt5.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from config.settings import ETAT_DISPONIBLE, STATUTS_SEJOUR
from controllers import lit_controller, sejour_controller, service_controller
from views import (
    creer_tableau,
    executer_action,
    identifiant_choisi,
    remplir_liste,
    remplir_services,
    remplir_tableau,
    valeur_ou_erreur,
)

AIDE_DATE = "AAAA-MM-JJ HH:MM:SS (vide = maintenant)"


class SejoursView(QWidget):
    def __init__(self):
        super().__init__()

        self.code_patient = QLineEdit()
        self.code_patient.setPlaceholderText("vide = code généré")
        self.patient = QComboBox()
        self.service = QComboBox()
        self.lit = QComboBox()
        self.date_admission = self._champ_date()
        self.service.currentIndexChanged.connect(
            lambda: self._remplir_lits(self.lit, self.service)
        )
        admission = QFormLayout()
        nouveau = QHBoxLayout()
        nouveau.addWidget(self.code_patient)
        nouveau.addWidget(self._bouton("Enregistrer le patient", self.creer_patient))
        admission.addRow("Nouveau patient", nouveau)
        admission.addRow("Patient", self.patient)
        admission.addRow("Service", self.service)
        admission.addRow("Lit disponible", self.lit)
        admission.addRow("Date d'admission", self.date_admission)
        admission.addRow(self._bouton("Admettre", self.admettre))
        cadre_admission = QGroupBox("Admission")
        cadre_admission.setLayout(admission)

        self.date_sortie = self._champ_date()
        sortie = QFormLayout()
        sortie.addRow("Date de sortie", self.date_sortie)
        sortie.addRow(self._bouton("Enregistrer la sortie", self.sortir))
        cadre_sortie = QGroupBox("Sortie du séjour sélectionné")
        cadre_sortie.setLayout(sortie)

        self.service_destination = QComboBox()
        self.lit_destination = QComboBox()
        self.date_transfert = self._champ_date()
        self.service_destination.currentIndexChanged.connect(
            lambda: self._remplir_lits(self.lit_destination, self.service_destination)
        )
        transfert = QFormLayout()
        transfert.addRow("Service de destination", self.service_destination)
        transfert.addRow("Lit de destination", self.lit_destination)
        transfert.addRow("Date du transfert", self.date_transfert)
        transfert.addRow(self._bouton("Transférer", self.transferer))
        cadre_transfert = QGroupBox("Transfert du séjour sélectionné")
        cadre_transfert.setLayout(transfert)

        formulaires = QHBoxLayout()
        for cadre in (cadre_admission, cadre_sortie, cadre_transfert):
            formulaires.addWidget(cadre)

        self.statut = QComboBox()
        remplir_liste(self.statut, [(s, s) for s in STATUTS_SEJOUR], "Tous les statuts")
        self.statut.currentIndexChanged.connect(self.actualiser)
        filtre = QHBoxLayout()
        filtre.addWidget(QLabel("Séjours"))
        filtre.addWidget(self.statut)
        filtre.addStretch()

        self.sejours = creer_tableau(
            ["Séjour", "Patient", "Service", "Lit", "Admission", "Sortie", "Statut"]
        )
        self.sejours.itemSelectionChanged.connect(self._afficher_mouvements)
        self.mouvements = creer_tableau(["Lit", "Mouvement", "Début", "Fin"])

        disposition = QVBoxLayout(self)
        disposition.addLayout(formulaires)
        disposition.addLayout(filtre)
        disposition.addWidget(self.sejours, 2)
        disposition.addWidget(QLabel("Historique des mouvements du séjour sélectionné"))
        disposition.addWidget(self.mouvements, 1)

    def _champ_date(self):
        champ = QLineEdit()
        champ.setPlaceholderText(AIDE_DATE)
        return champ

    def _bouton(self, texte, action):
        bouton = QPushButton(texte)
        bouton.clicked.connect(action)
        return bouton

    def actualiser(self):
        patients = valeur_ou_erreur(self, sejour_controller.lister_patients())
        services = valeur_ou_erreur(self, service_controller.lister_services())
        if patients is None or services is None:
            return
        remplir_liste(self.patient, [(p["code_patient"], p["id_patient"]) for p in patients])
        remplir_services(self.service, [s for s in services if s["actif"]], premier=None)
        remplir_services(self.service_destination, services, premier=None)
        self._remplir_lits(self.lit, self.service)
        self._remplir_lits(self.lit_destination, self.service_destination)
        sejours = valeur_ou_erreur(
            self, sejour_controller.lister_sejours(statut=self.statut.currentData())
        )
        if sejours is None:
            return
        remplir_tableau(
            self.sejours,
            [
                (
                    s["id_sejour"], s["code_patient"], s["nom_service"], s["code_lit"],
                    s["date_admission"], s["date_sortie"], s["statut"],
                )
                for s in sejours
            ],
            [s["id_sejour"] for s in sejours],
        )
        self._afficher_mouvements()

    def _remplir_lits(self, liste, service):
        lits = []
        if service.currentData() is not None:
            lits = valeur_ou_erreur(
                self, lit_controller.lister_lits(service.currentData(), ETAT_DISPONIBLE)
            )
        remplir_liste(liste, [(l["code_lit"], l["id_lit"]) for l in lits or []])

    def _afficher_mouvements(self):
        id_sejour = identifiant_choisi(self.sejours)
        mouvements = []
        if id_sejour is not None:
            mouvements = valeur_ou_erreur(
                self, sejour_controller.lister_mouvements_sejour(id_sejour)
            )
        remplir_tableau(
            self.mouvements,
            [
                (m["code_lit"], m["type_mouvement"], m["date_debut"], m["date_fin"])
                for m in mouvements or []
            ],
        )

    def _selection(self):
        id_sejour = identifiant_choisi(self.sejours)
        if id_sejour is None:
            QMessageBox.warning(self, "Erreur", "Sélectionnez un séjour dans le tableau.")
        return id_sejour

    def creer_patient(self):
        id_patient = valeur_ou_erreur(
            self, sejour_controller.creer_patient(self.code_patient.text())
        )
        if id_patient is None:
            return
        self.code_patient.clear()
        self.actualiser()
        self.patient.setCurrentIndex(self.patient.findData(id_patient))
        QMessageBox.information(
            self, "Confirmation", f"Patient {self.patient.currentText()} enregistré."
        )

    def admettre(self):
        choix = (self.patient.currentData(), self.service.currentData(), self.lit.currentData())
        if None in choix:
            QMessageBox.warning(self, "Erreur", "Choisissez un patient, un service et un lit.")
            return
        reponse = sejour_controller.admettre_patient(*choix, self.date_admission.text())
        if executer_action(self, reponse, "Admission enregistrée."):
            self.date_admission.clear()
        self.actualiser()

    def sortir(self):
        id_sejour = self._selection()
        if id_sejour is None:
            return
        date = self.date_sortie.text().strip() or sejour_controller.date_actuelle()
        reponse = sejour_controller.enregistrer_sortie(id_sejour, date)
        if executer_action(self, reponse, "Sortie enregistrée."):
            self.date_sortie.clear()
        self.actualiser()

    def transferer(self):
        id_sejour = self._selection()
        if id_sejour is None:
            return
        id_lit = self.lit_destination.currentData()
        if id_lit is None:
            QMessageBox.warning(self, "Erreur", "Choisissez un lit de destination.")
            return
        reponse = sejour_controller.transferer_patient(
            id_sejour, id_lit, self.date_transfert.text()
        )
        if executer_action(self, reponse, "Transfert enregistré."):
            self.date_transfert.clear()
        self.actualiser()