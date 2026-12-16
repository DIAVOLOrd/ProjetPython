from PyQt5.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from config.settings import ETATS_LIT
from controllers import lit_controller, service_controller
from views import (
    creer_tableau,
    executer_action,
    identifiant_choisi,
    remplir_liste,
    remplir_services,
    remplir_tableau,
    valeur_ou_erreur,
)

AIDE_DATE = "AAAA-MM-JJ HH:MM:SS"


class LitsView(QWidget):
    def __init__(self):
        super().__init__()
        self.lits = {}

        self.filtre_service = QComboBox()
        self.filtre_etat = QComboBox()
        remplir_liste(self.filtre_etat, [(e, e) for e in ETATS_LIT], "Tous les états")
        self.recherche = QLineEdit()
        self.recherche.setPlaceholderText("Code du lit")
        chercher = QPushButton("Rechercher")
        chercher.clicked.connect(self.rechercher)
        self.recherche.returnPressed.connect(self.rechercher)
        tout = QPushButton("Afficher la liste")
        tout.clicked.connect(self.afficher_liste)
        filtres = QHBoxLayout()
        for element in (
            QLabel("Service"), self.filtre_service, QLabel("État"), self.filtre_etat,
            self.recherche, chercher, tout,
        ):
            filtres.addWidget(element)
        filtres.addStretch()
        self.filtre_service.currentIndexChanged.connect(self.actualiser)
        self.filtre_etat.currentIndexChanged.connect(self.actualiser)

        self.comptes = QLabel()
        self.tableau = creer_tableau(["Code", "Service", "État", "Motif", "Description"])
        self.tableau.itemSelectionChanged.connect(self.choisir)

        self.code = QLineEdit()
        self.service = QComboBox()
        self.description = QLineEdit()
        fiche = QFormLayout()
        fiche.addRow("Code", self.code)
        fiche.addRow("Service", self.service)
        fiche.addRow("Description (facultative)", self.description)
        fiche.addRow(self._boutons(("Ajouter", self.ajouter), ("Modifier", self.modifier)))
        cadre_fiche = QGroupBox("Lit")
        cadre_fiche.setLayout(fiche)

        self.debut = self._champ_date()
        self.fin = self._champ_date("facultative")
        self.motif = QLineEdit()
        arret = QFormLayout()
        arret.addRow("Début", self.debut)
        arret.addRow("Fin", self.fin)
        arret.addRow("Motif", self.motif)
        arret.addRow(self._boutons(("Déclarer indisponible", self.declarer)))
        cadre_arret = QGroupBox("Indisponibilité du lit sélectionné")
        cadre_arret.setLayout(arret)

        formulaires = QHBoxLayout()
        formulaires.addWidget(cadre_fiche)
        formulaires.addWidget(cadre_arret)

        self.historique = creer_tableau(
            ["Lit", "Patient", "Séjour", "Mouvement", "Début", "Fin", "Statut du séjour"]
        )
        self.arrets = creer_tableau(["Lit", "Début", "Fin", "Motif"])
        self.fin_arret = self._champ_date()
        page_arrets = QWidget()
        disposition_arrets = QVBoxLayout(page_arrets)
        disposition_arrets.addWidget(self.arrets)
        cloture = self._boutons(("Terminer l'indisponibilité sélectionnée", self.terminer))
        cloture.insertWidget(0, QLabel("Date de fin"))
        cloture.insertWidget(1, self.fin_arret)
        disposition_arrets.addLayout(cloture)
        onglets = QTabWidget()
        onglets.addTab(self.historique, "Historique des affectations")
        onglets.addTab(page_arrets, "Indisponibilités")

        disposition = QVBoxLayout(self)
        disposition.addLayout(filtres)
        disposition.addWidget(self.comptes)
        disposition.addWidget(self.tableau)
        disposition.addLayout(formulaires)
        disposition.addWidget(onglets)

    def _champ_date(self, mention=None):
        champ = QLineEdit()
        champ.setPlaceholderText(f"{AIDE_DATE} ({mention})" if mention else AIDE_DATE)
        return champ

    def _boutons(self, *actions):
        ligne = QHBoxLayout()
        for texte, action in actions:
            bouton = QPushButton(texte)
            bouton.clicked.connect(action)
            ligne.addWidget(bouton)
        ligne.addStretch()
        return ligne

    def actualiser(self):
        services = valeur_ou_erreur(self, service_controller.lister_services())
        if services is None:
            return
        remplir_services(self.filtre_service, services)
        remplir_services(self.service, services, premier=None)
        lits = valeur_ou_erreur(
            self,
            lit_controller.lister_lits(
                self.filtre_service.currentData(), self.filtre_etat.currentData()
            ),
        )
        if lits is None:
            return
        self._afficher_lits(lits)
        comptes = valeur_ou_erreur(
            self, lit_controller.compter_lits(self.filtre_service.currentData())
        )
        if comptes is not None:
            self.comptes.setText(
                f"Disponibles : {comptes['disponibles']}   Occupés : {comptes['occupes']}   "
                f"Indisponibles : {comptes['indisponibles']}   Total : {comptes['total']}"
            )
        self._afficher_details()

    def _afficher_lits(self, lits):
        self.lits = {lit["id_lit"]: lit for lit in lits}
        remplir_tableau(
            self.tableau,
            [
                (
                    lit["code_lit"],
                    lit["nom_service"],
                    lit["etat"],
                    lit["motif_indisponibilite"],
                    lit["description"],
                )
                for lit in lits
            ],
            list(self.lits),
        )

    def _afficher_details(self):
        id_lit = identifiant_choisi(self.tableau)
        historique = valeur_ou_erreur(self, lit_controller.historique_affectations(id_lit))
        if historique is not None:
            remplir_tableau(
                self.historique,
                [
                    (
                        m["code_lit"], m["code_patient"], m["id_sejour"], m["type_mouvement"],
                        m["date_debut"], m["date_fin"], m["statut"],
                    )
                    for m in historique
                ],
            )
        arrets = valeur_ou_erreur(self, lit_controller.lister_indisponibilites(id_lit))
        if arrets is not None:
            remplir_tableau(
                self.arrets,
                [(a["code_lit"], a["date_debut"], a["date_fin"], a["motif"]) for a in arrets],
                [a["id_indisponibilite"] for a in arrets],
            )

    def rechercher(self):
        lit = valeur_ou_erreur(self, lit_controller.rechercher_lit(self.recherche.text()))
        if lit is None:
            return
        self._afficher_lits([lit])
        self.tableau.selectRow(0)

    def afficher_liste(self):
        self.recherche.clear()
        self.tableau.clearSelection()
        self.actualiser()

    def choisir(self):
        lit = self.lits.get(identifiant_choisi(self.tableau))
        if lit is not None:
            self.code.setText(lit["code_lit"])
            self.service.setCurrentIndex(self.service.findData(lit["id_service"]))
            self.description.setText(lit["description"] or "")
        self._afficher_details()

    def _selection(self):
        id_lit = identifiant_choisi(self.tableau)
        if id_lit is None:
            QMessageBox.warning(self, "Erreur", "Sélectionnez un lit dans le tableau.")
        return id_lit

    def ajouter(self):
        reponse = lit_controller.creer_lit(
            self.code.text(), self.service.currentData(), self.description.text()
        )
        if executer_action(self, reponse, "Lit enregistré."):
            self.code.clear()
            self.description.clear()
            self.actualiser()

    def modifier(self):
        id_lit = self._selection()
        if id_lit is None:
            return
        reponse = lit_controller.modifier_lit(
            id_lit, self.code.text(), self.service.currentData(), self.description.text()
        )
        if executer_action(self, reponse, "Lit modifié."):
            self.actualiser()

    def declarer(self):
        id_lit = self._selection()
        if id_lit is None:
            return
        reponse = lit_controller.declarer_indisponibilite(
            id_lit, self.debut.text(), self.fin.text(), self.motif.text()
        )
        if executer_action(self, reponse, "Indisponibilité enregistrée."):
            for champ in (self.debut, self.fin, self.motif):
                champ.clear()
            self.actualiser()

    def terminer(self):
        id_indisponibilite = identifiant_choisi(self.arrets)
        if id_indisponibilite is None:
            QMessageBox.warning(self, "Erreur", "Sélectionnez une indisponibilité.")
            return
        reponse = lit_controller.terminer_indisponibilite(
            id_indisponibilite, self.fin_arret.text()
        )
        if executer_action(self, reponse, "Indisponibilité terminée."):
            self.fin_arret.clear()
            self.actualiser()