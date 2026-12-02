"""Exemples reproductibles du comparateur, exécutables hors ligne avec unittest."""

import sys
import unittest
from pathlib import Path

import pandas as pd

# L'application est lancée depuis src/dashboard.py. Pour les essais lancés depuis
# la racine, on importe les mêmes fonctions, directement depuis ce dossier.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from dashboard import creer_application
from periodes import classe_variation, lignes_comparaison, variation_mensuelle


class ComparaisonTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Jeu volontairement petit : février comporte zéro vente, avril est absent.
        # Ainsi les assertions distinguent une donnée manquante d'un véritable zéro.
        cls.historique = pd.DataFrame(
            {"prix_median_m2_appartement": [2000, None, 2400, 2300],
             "nb_ventes_appartement": [12, 0, 18, 30]},
            index=pd.Index(["2025-01-01", "2025-02-01", "2025-03-01", "2025-05-01"], name="date_mois"),
        )
        donnees = cls.historique.reset_index().assign(
            code_departement="33", nom_departement="Gironde", code_region="75", nom_region="Nouvelle-Aquitaine"
        )
        app = creer_application(donnees)
        cls.client = app.server.test_client()
        # Identifier le callback par sa sortie, de la même façon que Dash le publie
        # dans ses dépendances. Les requêtes des tests empruntent la route HTTP de Dash.
        cls.sortie = next(cle for cle in app.callback_map if "compar-prix.figure" in cle)
        cls.sorties = [
            {"id": sortie.component_id, "property": sortie.component_property}
            for sortie in app.callback_map[cls.sortie]["output"]
        ]

    def appeler_comparateur(self, debut_a, fin_a, debut_b, fin_b, plages=True):
        entrees = {"departement": "33", "compar-a-debut": debut_a, "compar-a-fin": fin_a,
                   "compar-b-debut": debut_b, "compar-b-fin": fin_b, "compar-mode": ["plages"] if plages else []}
        reponse = self.client.post("/_dash-update-component", json={
            "output": self.sortie, "outputs": self.sorties,
            "inputs": [{"id": cle, "property": "value", "value": valeur} for cle, valeur in entrees.items()],
            "state": [], "changedPropIds": ["compar-b-fin.value"],
        })
        self.assertEqual(reponse.status_code, 200)
        return reponse.get_json()["response"]

    def test_deux_durees_differentes(self):
        # Janvier seul face au trimestre complet : 12 ventes contre 30 au total,
        # mais 12 par mois contre 10. Les prix de fin sont ceux de janvier et de mars.
        r = self.appeler_comparateur("2025-01-01", "2025-01-01", "2025-01-01", "2025-03-01")
        self.assertEqual(r["compar-ventes"]["figure"]["data"][0]["x"], [12, 10])
        self.assertEqual(r["compar-prix"]["figure"]["data"][0]["x"], [2000, 2400])
        prix, ventes = [e["props"]["children"][1]["props"] for e in r["compar-message"]["children"]]
        self.assertEqual((prix["children"], prix["className"]), ("+400 €/m² (+20,00 %)", "variation-hausse"))
        self.assertEqual((ventes["children"], ventes["className"]), ("−2,00", "variation-baisse"))

    def test_fin_anterieure_au_debut(self):
        r = self.appeler_comparateur("2025-01-01", "2025-01-01", "2025-03-01", "2025-02-01")
        self.assertIsNone(r["compar-tableau"]["children"])
        self.assertIn("mois de fin", r["compar-message"]["children"])
        for graphique in ("compar-prix", "compar-ventes"):
            self.assertEqual(r[graphique]["figure"]["data"], [])

    def test_periode_incomplete_et_mois_a_zero_vente(self):
        zero, incomplete = lignes_comparaison(self.historique, [
            ("2025-02-01", "2025-02-01"), ("2025-03-01", "2025-05-01")
        ])
        self.assertEqual(zero["moyenne_valeur"], 0)
        self.assertIsNone(zero["prix_valeur"])
        self.assertEqual(incomplete["couverture"], "2/3 mois")
        self.assertIsNone(incomplete["moyenne_valeur"])
        self.assertEqual(incomplete["prix_valeur"], 2300)

    def test_memes_dates_et_comparaison_avec_mois_absent(self):
        mai = ("2025-05-01", "2025-05-01")
        r = self.appeler_comparateur(*mai, *mai)
        self.assertEqual(r["compar-message"]["children"], ["Les deux périodes sont identiques."])
        self.assertEqual(variation_mensuelle(self.historique, mai[0]), "Prix indisponible pour avril 2025.")

    def test_mode_mois_ignore_les_bornes_cachees_et_permet_le_sens_inverse(self):
        # Le début masqué est volontairement après la fin des deux plages : seule
        # la valeur de chacun des deux menus visibles doit influencer les résultats.
        r = self.appeler_comparateur("2025-05-01", "2025-03-01", "2025-05-01", "2025-01-01", plages=False)
        self.assertEqual(r["compar-commandes"]["className"], "compar-commandes mode-mois")
        ventes = r["compar-ventes"]["figure"]
        self.assertEqual(ventes["data"][0]["x"], [18, 12])
        self.assertEqual(ventes["layout"]["yaxis"]["ticktext"], ["mars 2025", "janvier 2025"])
        self.assertEqual(ventes["layout"]["xaxis"]["title"]["text"], "Ventes")
        prix, volume = [e["props"]["children"][1]["props"] for e in r["compar-message"]["children"]]
        self.assertEqual(prix["children"], "−400 €/m² (−16,67 %)")
        self.assertEqual((volume["children"], volume["className"]), ("−6", "variation-baisse"))

    def test_mois_identique_et_variations_neutres(self):
        r = self.appeler_comparateur(None, "2025-02-01", None, "2025-02-01", plages=False)
        self.assertEqual(r["compar-message"]["children"], ["Vous avez choisi le même mois."])
        self.assertEqual(r["compar-ventes"]["figure"]["data"][0]["x"], [0, 0])
        self.assertEqual(classe_variation(0), "variation-stable")
        self.assertEqual(classe_variation(None), "variation-indisponible")
        self.assertEqual(classe_variation(0, 12), "variation-baisse")
