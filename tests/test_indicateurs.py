"""Contrôles du bandeau et des valeurs illustrées par Plotly, sans connexion à MySQL."""

import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from dashboard import creer_application, indicateurs
from graphiques import figures_periodes, historique_mensuel
from interface import carte_graphique, option_filtre
from periodes import lignes_comparaison


class FiltresTest(unittest.TestCase):
    def test_accents_du_libelle_et_recherche_sans_accents(self):
        for nom, recherche in [("février 2025", "fevrier 2025"), ("La Réunion", "La Reunion"),
                               ("Auvergne-Rhône-Alpes", "Auvergne-Rhone-Alpes")]:
            with self.subTest(nom=nom):
                option = option_filtre(nom, "01")
                self.assertEqual((option["label"], option["search"], option["value"]), (nom, recherche, "01"))

    def test_nom_de_la_carte_dans_le_menu_sans_modifier_les_donnees_dvf(self):
        donnees = pd.DataFrame([{
            "date_mois": "2025-03-01", "code_departement": "69", "nom_departement": "Rhone",
            "code_region": "84", "nom_region": "Auvergne-Rhône-Alpes",
        }])
        menu = creer_application(donnees).layout["departement"]
        self.assertEqual(menu.options[0], {"label": "69 · Rhône", "search": "69 · Rhone", "value": "69"})
        self.assertEqual(donnees.loc[0, "nom_departement"], "Rhone")


class IndicateursTest(unittest.TestCase):
    def setUp(self):
        # Le département sélectionné partage la deuxième place nationale et mène
        # sa région. La dernière ligne est un département sans volume pour ce mois.
        self.ligne = pd.Series({
            "prix_median_m2_appartement": 2000.5, "prix_median_m2_an_precedent": 2500,
            "variation_prix_annuelle_pct": -19.98, "nb_ventes_appartement": 40,
            "nb_ventes_an_precedent": 32, "variation_ventes_annuelle_pct": 25,
            "rang_ventes_national": 2, "rang_ventes_regional": 1,
        })
        self.mois = pd.DataFrame({
            "nb_ventes_appartement": [60, 40, 40, 12, None],
            "rang_ventes_national": [1, 2, 2, 4, None],
            "rang_ventes_regional": [1, 1, 2, 2, None],
        })

    def test_quatre_indicateurs_avec_mois_de_reference_et_rang_ex_aequo(self):
        self.assertEqual(indicateurs(self.ligne, "2025-03-01", self.mois, False), (
            "2 000,50 €", "−19,98 %", "2 500 €/m² en mars 2024", "40",
            "Rang national : 2ᵉ sur 4 (ex æquo)", "+25,00 %", "32 ventes en mars 2024", "",
        ))

    def test_rang_regional_compte_les_volumes_connus_de_la_region(self):
        sortie = indicateurs(self.ligne, "2025-03-01", self.mois.iloc[[1, 3, 4]], True)
        self.assertEqual(sortie[4], "Rang régional : 1ᵉʳ sur 2")

    def test_zero_vente_avec_prix_de_reference_absent(self):
        self.ligne[["prix_median_m2_an_precedent", "variation_prix_annuelle_pct"]] = None
        self.ligne["nb_ventes_appartement"] = 0
        self.ligne["variation_ventes_annuelle_pct"] = -100
        self.ligne["rang_ventes_national"] = 4
        self.mois.loc[3, "nb_ventes_appartement"] = 0
        prix, variation_prix, ref_prix, ventes, rang, variation_ventes, ref_ventes, statut = indicateurs(
            self.ligne, "2025-03-01", self.mois, False
        )
        self.assertEqual((prix, variation_prix, ref_prix), ("2 000,50 €", "—", "Prix indisponible en mars 2024"))
        self.assertEqual((ventes, rang, variation_ventes, ref_ventes),
                         ("0", "Rang national : 4ᵉ sur 4", "−100,00 %", "32 ventes en mars 2024"))
        self.assertIn("mars 2024", statut)

    def test_reference_de_zero_vente_et_prix_stable(self):
        self.ligne["nb_ventes_an_precedent"] = 0
        self.ligne["variation_ventes_annuelle_pct"] = None
        self.ligne["prix_median_m2_appartement"] = self.ligne["prix_median_m2_an_precedent"]
        self.ligne["variation_prix_annuelle_pct"] = 0
        sortie = indicateurs(self.ligne, "2025-03-01", self.mois, False)
        self.assertEqual(sortie[1], "0,00 %")
        self.assertEqual(sortie[5:7], ("—", "0 vente en mars 2024"))
        self.assertIn("zéro", sortie[7])

    def test_mois_entierement_absent(self):
        sortie = indicateurs(None, "2026-06-01", self.mois, False)
        self.assertEqual(sortie[:-1], ("—", "—", "", "—", "", "—", ""))
        self.assertIn("Aucune observation DVF", sortie[-1])
        self.assertIn("juin 2026", sortie[-1])

    def test_infobulles_des_historiques_conservent_la_date_du_clic_et_la_precision(self):
        date = "2025-03-01"
        ligne = self.ligne.copy()
        ligne["variation_ventes_annuelle_pct"] = None
        historique = pd.DataFrame([ligne]).assign(date_mois=date)
        exemples = {
            "prix_median_m2_appartement": ["−19,98 %", "2 000,50 €/m²"],
            "nb_ventes_appartement": ["Indisponible", "40 ventes"],
        }
        for mesure, detail in exemples.items():
            with self.subTest(mesure=mesure):
                trace = historique_mensuel(historique, date, mesure).data[0]
                self.assertEqual(list(trace.customdata[0]), [date, *detail])
                self.assertIn("%{customdata[1]}", trace.hovertemplate)
                self.assertIn("%{customdata[2]}", trace.hovertemplate)


class GraphiquesComparaisonTest(unittest.TestCase):
    def setUp(self):
        self.historique = pd.DataFrame(
            {"prix_median_m2_appartement": [2410, 2570], "nb_ventes_appartement": [10, 11]},
            index=["2025-09-01", "2025-10-01"],
        )

    def test_comparateur_confie_la_taille_au_conteneur_meme_si_les_dates_sont_invalides(self):
        # Le passage d'une colonne à deux ne doit pas laisser une taille figée
        # dans la figure. Ce contrat doit tenir aussi pendant une saisie incomplète.
        lignes = lignes_comparaison(self.historique, [
            ("2025-09-01", "2025-09-01"), ("2025-10-01", "2025-10-01"),
        ])
        for selection in (lignes, []):
            for identifiant, figure in zip(("compar-prix", "compar-ventes"), figures_periodes(selection)):
                with self.subTest(graphe=identifiant, dates_valides=bool(selection)):
                    graphe = carte_graphique(identifiant, "Comparaison").children[1]
                    self.assertIs(graphe.responsive, True)
                    self.assertIsNone(figure.layout.height)
                    self.assertIsNone(figure.layout.width)

    def test_deux_mois_identiques_restent_lisibles_et_affichent_des_ventes_entieres(self):
        septembre = ("2025-09-01", "2025-09-01")
        prix, ventes = figures_periodes(lignes_comparaison(self.historique, [septembre, septembre]))
        for figure in (prix, ventes):
            self.assertEqual(list(figure.layout.yaxis.tickvals), [0, 1])
            self.assertEqual(list(figure.layout.yaxis.ticktext), ["septembre 2025", "septembre 2025"])
            self.assertEqual(list(figure.data[0].y), [0, 1])
            self.assertEqual([ligne[0] for ligne in figure.data[0].customdata], ["septembre 2025"] * 2)
        self.assertEqual(ventes.layout.xaxis.title.text, "Ventes")
        self.assertEqual([a.text for a in ventes.layout.annotations], ["10", "10"])

    def test_plage_comparee_a_un_mois_sur_une_base_mensuelle(self):
        lignes = lignes_comparaison(self.historique, [
            ("2025-09-01", "2025-10-01"), ("2025-09-01", "2025-09-01")
        ])
        prix, ventes = figures_periodes(lignes)
        for figure in (prix, ventes):
            self.assertEqual(figure.layout.yaxis.ticktext[0], "septembre 2025<br>à octobre 2025")
            self.assertEqual(figure.data[0].customdata[0][0], "septembre 2025 – octobre 2025")
        self.assertEqual(ventes.layout.xaxis.title.text, "Ventes par mois")
        self.assertEqual([a.text for a in ventes.layout.annotations], ["10,50", "10,00"])
