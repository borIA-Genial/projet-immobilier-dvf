"""Vérifie les contours locaux et la sélection d'un département par la carte Dash."""

import json
import math
import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from carte import figure_carte
from dashboard import creer_application
from interface import carte_des_prix


class CarteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Le zéro du code « 01 » et les trois caractères de « 971 » sont significatifs.
        # Paris manque au petit jeu de ventes, bien qu'il figure sur la carte officielle.
        cls.lignes = pd.DataFrame([
            ("2025-03-01", "33", "Gironde", "75", "Nouvelle-Aquitaine", 3000, 100),
            ("2025-04-01", "33", "Gironde", "75", "Nouvelle-Aquitaine", 4000, 110),
            ("2025-03-01", "01", "Ain", "84", "Auvergne-Rhône-Alpes", 2500, 30),
            ("2025-03-01", "971", "Guadeloupe", "01", "Guadeloupe", None, 0),
        ], columns=["date_mois", "code_departement", "nom_departement", "code_region",
                    "nom_region", "prix_median_m2_appartement", "nb_ventes_appartement"])
        cls.app = creer_application(cls.lignes)
        cls.client = cls.app.server.test_client()

    def test_le_graphe_responsif_a_son_propre_cadre_avant_la_legende(self):
        # Dash donne 100 % de hauteur au graphe. Sans parent dédié, cette hauteur
        # dépendrait de l'article entier et le canevas pourrait couvrir la légende.
        blocs = carte_des_prix().children
        position = next(i for i, bloc in enumerate(blocs) if getattr(bloc, "id", None) == "cadre-carte")
        self.assertEqual(blocs[position].children.id, "carte-prix")
        self.assertTrue(blocs[position].children.responsive)
        self.assertEqual(blocs[position + 1].className, "legende-carte")

    def test_contours_de_metropole_et_d_outre_mer_servis_localement(self):
        with self.client.get("/donnees/contours-departements.geojson") as reponse:
            self.assertEqual(reponse.status_code, 200)
            geojson = json.loads(reponse.data)
            version = reponse.headers["ETag"]
        self.assertEqual(geojson["type"], "FeatureCollection")
        codes = [forme["properties"]["code"] for forme in geojson["features"]]
        self.assertEqual(len(codes), 101)
        self.assertEqual(len(set(codes)), len(codes))
        self.assertTrue({"01", "2A", "2B", "971", "972", "973", "974", "976"}.issubset(codes))
        # Le navigateur qui possède déjà ce fichier n'a pas à retransférer ses contours.
        with self.client.get("/donnees/contours-departements.geojson",
                             headers={"If-None-Match": version}) as reponse:
            self.assertEqual((reponse.status_code, reponse.data), (304, b""))

    def test_le_mois_change_les_prix_sans_service_cartographique_externe(self):
        for date, prix in (("2025-03-01", 3000), ("2025-04-01", 4000)):
            with self.subTest(date=date):
                mois = self.lignes[self.lignes.date_mois == date]
                figure = figure_carte(mois, "33", date, "toutes", "metropole")
                trace = figure.data[0]
                self.assertEqual(figure.layout.map.style, "white-bg")
                self.assertEqual(trace.geojson, "/donnees/contours-departements.geojson")
                self.assertEqual(len(trace.locations), 96)
                self.assertEqual(dict(zip(trace.locations, trace.z))["33"], prix)

    def test_le_survol_distingue_zero_vente_et_prix_inconnu_en_outre_mer(self):
        date = "2025-03-01"
        mars = self.lignes[self.lignes.date_mois == date]
        figure = figure_carte(mars, "971", date, "01", "auto")
        trace = figure.data[0]
        self.assertEqual(list(trace.locations), ["971"])
        code, nom, prix, ventes = trace.customdata[0][:4]
        self.assertEqual((code, nom), ("971", "Guadeloupe"))
        self.assertIn("indisponible", prix.lower())
        self.assertEqual(ventes, "0")

    def test_les_contours_eux_memes_tiennent_dans_le_cadre_et_le_remplissent(self):
        # On mesure les sommets du GeoJSON réellement servi, indépendamment du
        # calcul d'emprise côté Python. En Web Mercator, le monde mesure 512 × 2^zoom
        # pixels. Comparer les sommets au centre donne ainsi leurs positions à l'écran.
        with self.client.get("/donnees/contours-departements.geojson") as reponse:
            formes = json.loads(reponse.data)["features"]
        mars = self.lignes[self.lignes.date_mois == "2025-03-01"]

        def projeter(lon, lat):
            y = math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))
            return (lon + 180) / 360, 0.5 - y / (2 * math.pi)

        for region, zone in [("toutes", "metropole"), ("75", "auto"), ("94", "auto"),
                             *(("toutes", code) for code in ("971", "972", "973", "974", "976"))]:
            if region != "toutes":
                attendues = [f for f in formes if f["properties"]["region"] == region]
            elif zone == "metropole":
                attendues = [f for f in formes if len(f["properties"]["code"]) == 2]
            else:
                attendues = [f for f in formes if f["properties"]["code"] == zone]
            points = []
            for forme in attendues:
                geometrie = forme["geometry"]
                polygones = geometrie["coordinates"]
                if geometrie["type"] == "Polygon":
                    polygones = [polygones]
                for polygone in polygones:
                    points.extend(projeter(lon, lat) for lon, lat in polygone[0])
            self.assertTrue(points)
            x, y = zip(*points)
            for largeur, hauteur in [(320, 370), (720, 480), (1180, 620)]:
                with self.subTest(region=region, zone=zone, largeur=largeur, hauteur=hauteur):
                    fig = figure_carte(mars, "33", "2025-03-01", region, zone, taille=(largeur, hauteur))
                    self.assertEqual(set(fig.data[0].locations), {f["properties"]["code"] for f in attendues})
                    vue = fig.layout.map
                    cx, cy = projeter(vue.center.lon, vue.center.lat)
                    monde = 512 * 2 ** vue.zoom
                    gauche = largeur / 2 + (min(x) - cx) * monde
                    droite = largeur / 2 + (max(x) - cx) * monde
                    haut = hauteur / 2 + (min(y) - cy) * monde
                    bas = hauteur / 2 + (max(y) - cy) * monde
                    # Les îles et pointes extrêmes doivent aussi laisser une petite
                    # marge. Une carte miniature réussirait ce contrôle, d'où le
                    # second critère : au moins 80 % du côté limitant est utile.
                    self.assertGreaterEqual(min(gauche, largeur - droite, haut, hauteur - bas), 8)
                    self.assertGreaterEqual(max((droite - gauche) / largeur, (bas - haut) / hauteur), .80)

    def test_le_zoom_s_adapte_a_l_ecran_et_le_changement_de_mois_preserve_la_vue(self):
        def cadrage(date, taille):
            mois = self.lignes[self.lignes.date_mois == date]
            return figure_carte(mois, "33", date, "toutes", "metropole", taille=taille).layout.map

        mobile = cadrage("2025-03-01", (320, 370))
        bureau = cadrage("2025-03-01", (1180, 620))
        avril = cadrage("2025-04-01", (1180, 620))
        self.assertGreater(bureau.zoom, mobile.zoom)
        self.assertNotEqual(bureau.uirevision, mobile.uirevision)
        self.assertEqual((avril.uirevision, avril.zoom, avril.center),
                         (bureau.uirevision, bureau.zoom, bureau.center))

    def cliquer(self, code, region="toutes"):
        # On poste le point géographique comme le ferait Plotly lorsqu'on clique
        # sur un polygone. On teste ainsi la même synchronisation que le menu et
        # les autres graphiques, sans serveur MySQL ni appel à un site externe.
        cle = next(cle for cle in self.app.callback_map if "departement.options" in cle)
        callback = self.app.callback_map[cle]
        valeurs = {
            "region.value": region, "periode.value": [0, 1],
            "carte-prix.clickData": {"points": [{"location": code}]},
            "departement.value": "33", "mois.value": "2025-03-01",
            "mois.options": [{"value": "2025-03-01"}, {"value": "2025-04-01"}],
        }

        def renseigner(controles):
            return [dict(c, value=valeurs.get(f"{c['id']}.{c['property']}")) for c in controles]

        return self.client.post("/_dash-update-component", json={
            "output": cle,
            "outputs": [{"id": sortie.component_id, "property": sortie.component_property}
                        for sortie in callback["output"]],
            "inputs": renseigner(callback["inputs"]),
            "state": renseigner(callback["state"]),
            "changedPropIds": ["carte-prix.clickData"],
        })

    def test_clic_sur_un_departement_du_perimetre_conserve_le_mois(self):
        for code in ("01", "971"):
            with self.subTest(code=code):
                reponse = self.cliquer(code)
                self.assertEqual(reponse.status_code, 200)
                self.assertEqual(reponse.get_json()["response"], {"departement": {"value": code}})

    def test_clic_hors_region_ou_hors_dvf_conserve_les_filtres(self):
        for code, region in (("01", "75"), ("75", "toutes")):
            with self.subTest(code=code, region=region):
                self.assertEqual(self.cliquer(code, region).status_code, 204)
