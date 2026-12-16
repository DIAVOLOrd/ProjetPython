from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QHeaderView,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
)


def creer_tableau(colonnes):
    tableau = QTableWidget(0, len(colonnes))
    tableau.setHorizontalHeaderLabels(colonnes)
    tableau.setEditTriggers(QAbstractItemView.NoEditTriggers)
    tableau.setSelectionBehavior(QAbstractItemView.SelectRows)
    tableau.setSelectionMode(QAbstractItemView.SingleSelection)
    tableau.verticalHeader().setVisible(False)
    tableau.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
    tableau.horizontalHeader().setStretchLastSection(True)
    return tableau


def remplir_tableau(tableau, lignes, identifiants=None):
    choisi = identifiant_choisi(tableau)
    tableau.blockSignals(True)
    tableau.clearSelection()
    tableau.setRowCount(len(lignes))
    for i, ligne in enumerate(lignes):
        for j, valeur in enumerate(ligne):
            case = QTableWidgetItem("" if valeur is None else str(valeur))
            if identifiants is not None:
                case.setData(Qt.UserRole, identifiants[i])
            tableau.setItem(i, j, case)
    if identifiants is not None and choisi in identifiants:
        tableau.selectRow(identifiants.index(choisi))
    tableau.blockSignals(False)


def identifiant_choisi(tableau):
    cases = tableau.selectedItems()
    return cases[0].data(Qt.UserRole) if cases else None


def remplir_liste(liste, elements, premier=None):
    choisi = liste.currentData()
    liste.blockSignals(True)
    liste.clear()
    if premier is not None:
        liste.addItem(premier, None)
    for texte, valeur in elements:
        liste.addItem(texte, valeur)
    liste.setCurrentIndex(max(liste.findData(choisi), 0))
    liste.blockSignals(False)


def remplir_services(liste, services, premier="Tout l'établissement"):
    remplir_liste(liste, [(s["nom"], s["id_service"]) for s in services], premier)


def valeur_ou_erreur(parent, reponse):
    succes, resultat = reponse
    if not succes:
        QMessageBox.warning(parent, "Erreur", resultat)
        return None
    return resultat


def executer_action(parent, reponse, message):
    succes, resultat = reponse
    if succes:
        QMessageBox.information(parent, "Confirmation", message)
    else:
        QMessageBox.warning(parent, "Erreur", resultat)
    return succes