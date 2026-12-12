"""Teste les règles du pipeline avec de petits exemples, sans Internet ni base MySQL."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pipeline import classer_departements, enrichir_regions


class PipelineTest(unittest.TestCase):
    def setUp(self):
        # L'Ain apparaît deux fois car deux mois sont observés. Dans l'API,
        # son code doit au contraire apparaître une seule fois.
        self.marche = pd.DataFrame({
            "code_departement": ["01", "69", "33", "17", "01", "69"],
            "date_mois": ["2025-03-01"] * 4 + ["2025-04-01"] * 2,
            "nb_ventes_appartement": [30, 30, 50, 20, 10, 40],
        })
        self.regions = [
            {"code": code, "region": {"code": "84", "nom": "Auvergne-Rhône-Alpes"}}
            for code in ("01", "69")
        ] + [
            {"code": code, "region": {"code": "75", "nom": "Nouvelle-Aquitaine"}}
            for code in ("33", "17")
        ]

    @patch("pipeline.requests.get")
    def test_un_appel_suffit_et_les_rangs_repartent_par_mois_et_region(self, appel):
        appel.return_value.json.return_value = self.regions
        resultat = classer_departements(enrichir_regions(self.marche))
        appel.assert_called_once()
        self.assertEqual(resultat.code_departement.tolist(), self.marche.code_departement.tolist())
        self.assertEqual(resultat.code_region.tolist(), ["84", "84", "75", "75", "84", "84"])
        # En mars, les deux départements à 30 ventes partagent la deuxième
        # place nationale. Le suivant est donc quatrième. En avril, tout repart à 1.
        self.assertEqual(resultat.rang_ventes_national.tolist(), [2, 2, 1, 4, 2, 1])
        self.assertEqual(resultat.rang_ventes_regional.tolist(), [1, 1, 1, 2, 2, 1])

    @patch("pipeline.requests.get")
    def test_region_absente_signale_le_code_concerne(self, appel):
        appel.return_value.json.return_value = self.regions[1:]
        with self.assertRaisesRegex(ValueError, "01"):
            enrichir_regions(self.marche)

    @patch("pipeline.requests.get")
    def test_code_en_double_dans_api_refuse_avant_de_multiplier_les_ventes(self, appel):
        appel.return_value.json.return_value = self.regions + [self.regions[0]]
        with self.assertRaises(pd.errors.MergeError):
            enrichir_regions(self.marche)

    @patch("pipeline.requests.get")
    def test_erreur_http_interrompt_la_lecture_avant_le_decodage(self, appel):
        appel.return_value.raise_for_status.side_effect = requests.HTTPError("API indisponible")
        with self.assertRaises(requests.HTTPError):
            enrichir_regions(self.marche)
        appel.return_value.json.assert_not_called()


if __name__ == "__main__":
    unittest.main()
