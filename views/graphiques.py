from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg
from matplotlib.dates import AutoDateLocator, ConciseDateFormatter
from matplotlib.figure import Figure

COULEUR = "#2a78d6"
COULEUR_GRILLE = "#e1e0d9"


class Graphique(FigureCanvasQTAgg):
    def __init__(self):
        self.figure = Figure(figsize=(5, 3.2), dpi=100, layout="constrained")
        super().__init__(self.figure)
        self.setMinimumHeight(300)

    def _preparer(self, titre):
        self.figure.clear()
        axes = self.figure.add_subplot()
        axes.set_title(titre, loc="left")
        axes.set_ylabel("Taux d'occupation (%)")
        axes.set_ylim(0, 110)
        axes.grid(axis="y", color=COULEUR_GRILLE)
        axes.set_axisbelow(True)
        axes.spines[["top", "right"]].set_visible(False)
        return axes

    def comparer_services(self, noms, taux, etiquettes):
        axes = self._preparer("Comparaison entre les services")
        positions = range(len(noms))
        axes.bar(positions, [t or 0 for t in taux], width=0.6, color=COULEUR)
        for position, valeur, etiquette in zip(positions, taux, etiquettes):
            axes.annotate(
                etiquette,
                (position, valeur or 0),
                xytext=(0, 3),
                textcoords="offset points",
                ha="center",
                fontsize=8,
            )
        axes.set_xticks(list(positions), noms, rotation=20, ha="right")
        self.draw_idle()

    def evolution(self, points):
        axes = self._preparer("Évolution sur la période")
        jours = [jour for jour, _ in points]
        valeurs = [float("nan") if taux is None else taux for _, taux in points]
        if points:
            axes.plot(jours, valeurs, color=COULEUR, linewidth=2, marker="o", markersize=4)
            repere = AutoDateLocator(minticks=3, maxticks=7)
            axes.xaxis.set_major_locator(repere)
            axes.xaxis.set_major_formatter(ConciseDateFormatter(repere))
        self.draw_idle()