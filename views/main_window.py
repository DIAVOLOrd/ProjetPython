from PyQt5.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QMainWindow, QPushButton, QStackedWidget, QVBoxLayout, QWidget,
)

from views.alertes_view import AlertesView
from views.dashboard_view import DashboardView
from views.lits_view import LitsView
from views.sejours_view import SejoursView
from views.services_view import ServicesView
from views.simulation_view import SimulationView


class MainWindow(QMainWindow):
    """Fenêtre principale avec navigation latérale et style harmonisé."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("MediCare HMS - Gestion des lits hospitaliers")
        self.resize(1440, 900)
        self.setMinimumSize(1100, 700)

        self.pages = [
            ("⌂", "Tableau de bord", DashboardView()),
            ("▦", "Services", ServicesView()),
            ("▣", "Lits", LitsView()),
            ("♙", "Séjours", SejoursView()),
            ("⚑", "Alertes", AlertesView()),
            ("◷", "Simulations", SimulationView()),
        ]
        self._construire_interface()
        self._appliquer_style()
        self.navigation.setCurrentRow(0)
        self.changer_page(0)

    def _construire_interface(self):
        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)
        racine = QVBoxLayout(central)
        racine.setContentsMargins(0, 0, 0, 0)
        racine.setSpacing(0)

        barre_haute = QFrame()
        barre_haute.setObjectName("topBar")
        barre_haute.setFixedHeight(66)
        top_layout = QHBoxLayout(barre_haute)
        top_layout.setContentsMargins(24, 0, 24, 0)
        logo = QLabel("H+")
        logo.setObjectName("logo")
        nom = QLabel("MediCare HMS")
        nom.setObjectName("appName")
        top_layout.addWidget(logo)
        top_layout.addWidget(nom)
        top_layout.addStretch()
        self.bouton_actualiser = QPushButton("↻  Actualiser")
        self.bouton_actualiser.setObjectName("refreshButton")
        self.bouton_actualiser.clicked.connect(self.actualiser_page)
        top_layout.addWidget(self.bouton_actualiser)
        racine.addWidget(barre_haute)

        contenu = QHBoxLayout()
        contenu.setContentsMargins(0, 0, 0, 0)
        contenu.setSpacing(0)
        racine.addLayout(contenu, 1)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(238)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(14, 22, 14, 18)
        side.setSpacing(10)

        welcome = QFrame()
        welcome.setObjectName("welcomeCard")
        welcome_layout = QVBoxLayout(welcome)
        welcome_layout.setContentsMargins(14, 14, 14, 14)
        welcome_title = QLabel("GESTION HOSPITALIÈRE")
        welcome_title.setObjectName("welcomeTitle")
        welcome_subtitle = QLabel("Administration des lits")
        welcome_subtitle.setObjectName("welcomeSubtitle")
        welcome_layout.addWidget(welcome_title)
        welcome_layout.addWidget(welcome_subtitle)
        side.addWidget(welcome)
        side.addSpacing(12)

        section = QLabel("MENU PRINCIPAL")
        section.setObjectName("sectionLabel")
        side.addWidget(section)
        self.navigation = QListWidget()
        self.navigation.setObjectName("navigation")
        self.navigation.setSpacing(5)
        self.navigation.setFrameShape(QFrame.NoFrame)
        for icon, title, _page in self.pages:
            self.navigation.addItem(QListWidgetItem(f"  {icon}    {title}"))
        self.navigation.currentRowChanged.connect(self.changer_page)
        side.addWidget(self.navigation, 1)

        footer = QLabel("MediCare HMS\nGestion et optimisation de l'occupation")
        footer.setObjectName("sidebarFooter")
        footer.setWordWrap(True)
        side.addWidget(footer)
        contenu.addWidget(sidebar)

        panneau = QWidget()
        panneau.setObjectName("mainPanel")
        panneau_layout = QVBoxLayout(panneau)
        panneau_layout.setContentsMargins(26, 22, 26, 20)
        panneau_layout.setSpacing(14)
        entete = QHBoxLayout()
        titres = QVBoxLayout()
        titres.setSpacing(4)
        self.titre_page = QLabel("Tableau de bord")
        self.titre_page.setObjectName("pageTitle")
        self.description_page = QLabel(
            "Vue d'ensemble de l'occupation et de la disponibilité des lits"
        )
        self.description_page.setObjectName("pageDescription")
        titres.addWidget(self.titre_page)
        titres.addWidget(self.description_page)
        entete.addLayout(titres)
        entete.addStretch()
        panneau_layout.addLayout(entete)

        separator = QFrame()
        separator.setObjectName("separator")
        separator.setFixedHeight(1)
        panneau_layout.addWidget(separator)

        self.pages_stack = QStackedWidget()
        self.pages_stack.setObjectName("pagesStack")
        for _icon, _title, page in self.pages:
            self.pages_stack.addWidget(page)
        panneau_layout.addWidget(self.pages_stack, 1)
        contenu.addWidget(panneau, 1)
        self.statusBar().showMessage("Prêt  •  Gestion hospitalière")

    def changer_page(self, index):
        if index < 0 or index >= self.pages_stack.count():
            return
        self.pages_stack.setCurrentIndex(index)
        _icon, title, _page = self.pages[index]
        self.titre_page.setText(title)
        descriptions = {
            "Tableau de bord": "Vue d'ensemble de l'occupation et de la disponibilité des lits",
            "Services": "Gestion des services hospitaliers",
            "Lits": "Gestion des lits, de leur disponibilité et de leur affectation",
            "Séjours": "Admissions, sorties et transferts des patients fictifs",
            "Alertes": "Suivi des alertes et des incohérences",
            "Simulations": "Simulation de scénarios sans modifier les données réelles",
        }
        self.description_page.setText(descriptions.get(title, ""))
        self.actualiser_page()

    def actualiser_page(self):
        page = self.pages_stack.currentWidget()
        if page is not None and hasattr(page, "actualiser"):
            try:
                page.actualiser()
                self.statusBar().showMessage("Données actualisées", 3000)
            except Exception as erreur:
                self.statusBar().showMessage(
                    f"Actualisation impossible : {erreur}", 6000
                )

    def _appliquer_style(self):
        self.setStyleSheet("""
            QMainWindow, QWidget#central {
                background: #F4F7FB; color: #263445;
                font-family: "Segoe UI", "Arial"; font-size: 10pt;
            }
            QFrame#topBar { background: #FFFFFF; border-bottom: 1px solid #E1E7EF; }
            QLabel#logo {
                background: #0877C9; color: white; border-radius: 8px;
                min-width: 38px; max-width: 38px; min-height: 38px; max-height: 38px;
                qproperty-alignment: AlignCenter; font-size: 15pt; font-weight: bold;
            }
            QLabel#appName { color: #263445; font-size: 14pt; font-weight: 700; padding-left: 5px; }
            QFrame#sidebar { background: white; border-right: 1px solid #E1E7EF; }
            QFrame#welcomeCard { background: #0877C9; border: none; border-radius: 10px; }
            QLabel#welcomeTitle { color: #DCEEFF; font-size: 8pt; font-weight: bold; }
            QLabel#welcomeSubtitle { color: white; font-size: 11pt; font-weight: 700; }
            QLabel#sectionLabel { color: #8A96A5; font-size: 8pt; font-weight: bold; padding: 5px 8px; }
            QListWidget#navigation { background: transparent; border: none; outline: none; color: #344256; }
            QListWidget#navigation::item { min-height: 42px; padding: 2px 8px; border-radius: 7px; }
            QListWidget#navigation::item:hover { background: #EEF6FD; }
            QListWidget#navigation::item:selected {
                background: #E4F1FC; color: #0877C9; font-weight: bold;
                border-left: 3px solid #0877C9;
            }
            QLabel#sidebarFooter { color: #8A96A5; font-size: 8pt; padding: 10px 7px; border-top: 1px solid #E8EDF3; }
            QWidget#mainPanel { background: #F4F7FB; }
            QLabel#pageTitle { color: #243447; font-size: 21pt; font-weight: 700; }
            QLabel#pageDescription { color: #7C8998; font-size: 9pt; }
            QFrame#separator { background: #E1E7EF; border: none; }
            QPushButton {
                background: #0877C9; color: white; border: none; border-radius: 6px;
                padding: 9px 15px; font-weight: 600;
            }
            QPushButton:hover { background: #0667AE; }
            QPushButton#refreshButton { background: #EAF3FB; color: #0877C9; padding: 8px 13px; }
            QPushButton#refreshButton:hover { background: #DCECF9; }
            QLineEdit, QComboBox, QDateEdit, QSpinBox, QDoubleSpinBox,
            QTextEdit, QPlainTextEdit {
                background: white; border: 1px solid #DCE3EB; border-radius: 5px;
                padding: 7px; min-height: 20px; selection-background-color: #0877C9;
            }
            QLineEdit:focus, QComboBox:focus, QDateEdit:focus,
            QSpinBox:focus, QDoubleSpinBox:focus, QTextEdit:focus { border: 1px solid #0877C9; }
            QTableWidget, QTableView {
                background: white; alternate-background-color: #F7F9FC;
                gridline-color: #E8EDF3; border: 1px solid #E1E7EF;
                border-radius: 6px; selection-background-color: #E2F0FC;
                selection-color: #243447;
            }
            QHeaderView::section {
                background: #F0F4F8; color: #526174; border: none;
                border-bottom: 1px solid #DCE3EB; padding: 9px; font-weight: bold;
            }
            QGroupBox {
                background: white; border: 1px solid #E1E7EF; border-radius: 7px;
                margin-top: 12px; padding: 12px; font-weight: bold;
            }
            QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 5px; color: #344256; }
            QTabWidget::pane { background: white; border: 1px solid #E1E7EF; border-radius: 6px; top: -1px; }
            QTabBar::tab {
                background: #EDF2F7; color: #526174; padding: 9px 14px; margin-right: 3px;
                border-top-left-radius: 5px; border-top-right-radius: 5px;
            }
            QTabBar::tab:selected { background: #0877C9; color: white; }
            QCheckBox { spacing: 7px; }
            QStatusBar { background: white; color: #718096; border-top: 1px solid #E1E7EF; }
            QScrollBar:vertical { background: #F1F4F8; width: 10px; margin: 0; }
            QScrollBar::handle:vertical { background: #C5D0DC; min-height: 25px; border-radius: 5px; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
        """)
