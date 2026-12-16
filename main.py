import sys

from PyQt5.QtWidgets import QApplication, QMessageBox

from database.connexion import ErreurBaseDeDonnees, initialiser_schema
from views.main_window import MainWindow


def main():
    application = QApplication(sys.argv)
    try:
        initialiser_schema()
    except ErreurBaseDeDonnees as erreur:
        QMessageBox.critical(None, "Base de données", str(erreur))
        return 1
    fenetre = MainWindow()
    fenetre.show()
    return application.exec_()


if __name__ == "__main__":
    sys.exit(main())