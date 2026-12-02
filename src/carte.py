"""Dessine la carte des prix avec les contours départementaux fournis dans le projet."""

import json
from functools import lru_cache
from math import asinh, atan, degrees, log2, radians, sinh, tan
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

from periodes import libelle_mois, montant, nombre_fr


FICHIER_CONTOURS = Path(__file__).resolve().parents[1] / "data" / "contours-departements-2026.geojson"
URL_CONTOURS = "/donnees/contours-departements.geojson"
OUTRE_MER = {"971", "972", "973", "974", "976"}
SANS_PRIX = "#c8cdd3"
CLASSES_PRIX = (
    (0, "#dcebf8", "Moins de 1 500"),
    (1500, "#a9cbea", "1 500 à < 2 500"),
    (2500, "#6b9fd2", "2 500 à < 3 500"),
    (3500, "#3676b0", "3 500 à < 5 000"),
    (5000, "#184b80", "5 000 et plus"),
)


@lru_cache(maxsize=1)
def contours_departements():
    """Lit le GeoJSON local une seule fois pour la route HTTP et le calcul des cadrages."""
    with FICHIER_CONTOURS.open(encoding="utf-8") as fichier:
        collection = json.load(fichier)
    # Le millésime national comprend aussi huit autres collectivités. Les codes
    # de métropole ont deux caractères (dont 2A et 2B), les cinq DROM en ont trois.
    # Conserver même les départements absents de DVF permet d'y expliquer le gris.
    collection["features"] = [
        forme for forme in collection["features"]
        if len(forme["properties"]["code"]) == 2 or forme["properties"]["code"] in OUTRE_MER
    ]
    return collection


@lru_cache(maxsize=32)
def perimetre_carte(region, zone):
    """Détermine les départements visibles et un cadrage commun à tous les mois."""
    formes = contours_departements()["features"]
    if region != "toutes":
        formes = [forme for forme in formes if forme["properties"]["region"] == region]
    elif zone == "metropole":
        formes = [forme for forme in formes if forme["properties"]["code"] not in OUTRE_MER]
    else:
        formes = [forme for forme in formes if forme["properties"]["code"] == zone]

    # Projeter la latitude sur l'axe vertical de Mercator donne le même repère que
    # le moteur de carte. Il faut prendre toutes les îles en compte (Guadeloupe,
    # Corse) et centrer en coordonnées projetées pour garder le territoire entier.
    points = []
    for forme in formes:
        geometrie = forme["geometry"]
        polygones = geometrie["coordinates"] if geometrie["type"] == "MultiPolygon" else [geometrie["coordinates"]]
        for polygone in polygones:
            points.extend(polygone[0])
    longitudes, latitudes = zip(*points)
    ouest, est = min(longitudes), max(longitudes)
    sud, nord = (degrees(asinh(tan(radians(lat)))) for lat in (min(latitudes), max(latitudes)))
    centre = {"lon": (ouest + est) / 2, "lat": degrees(atan(sinh(radians((sud + nord) / 2))))}
    return [forme["properties"] for forme in formes], centre, (est - ouest, nord - sud)


def echelle_prix():
    """Traduit les seuils en positions comprises entre 0 et 1 pour Plotly."""
    # -1 sert seulement à dessiner les départements où le prix est inconnu.
    # Une vraie observation de zéro appartient ainsi au premier intervalle bleu.
    # Un point juste avant chaque seuil conserve des aplats de couleur, y compris
    # pour un prix exactement égal à la borne supérieure de la classe précédente.
    minimum, maximum = -1, CLASSES_PRIX[-1][0] + 1
    echelle = [(0, SANS_PRIX)]
    precedent = SANS_PRIX
    for borne, couleur, _ in CLASSES_PRIX:
        position = (borne - minimum) / (maximum - minimum)
        echelle.extend([(position - 0.0000001, precedent), (position, couleur)])
        precedent = couleur
    return [*echelle, (1, precedent)]


def figure_carte(comparaison, departement, date, region="toutes", zone="auto", taille=(360, 360)):
    """Associe les prix et les ventes du mois aux contours grâce au code INSEE.

    Le navigateur récupère le fichier géographique sur le serveur Dash local.
    Ensuite seules les mesures et la sélection changent. Le style « white-bg »
    ne charge aucune tuile, police de carte ou image depuis un fournisseur tiers.
    """
    if zone == "auto":
        zone = departement if departement in OUTRE_MER else "metropole"
    elif zone not in OUTRE_MER:
        zone = "metropole"
    if region != "toutes":
        zone = "region"
    territoires, centre, (etendue_x, etendue_y) = perimetre_carte(region, zone)
    largeur, hauteur = taille
    # Le zoom 0 représente 360 degrés sur 512 pixels. On retient l'axe le plus
    # contraignant pour garder tout le territoire à l'écran, Corse ou îles incluses.
    # Les marges laissent 20 pixels entre les contours et chaque bord du cadre.
    echelle = min((largeur - 40) / etendue_x, (hauteur - 40) / etendue_y)
    zoom = log2(echelle * 360 / 512)
    observations = {ligne.code_departement: ligne for ligne in comparaison.itertuples()}
    codes, prix, details = [], [], []
    couleurs_trait, largeurs_trait = [], []
    # Tracer en dernier le territoire choisi laisse son contour visible, même
    # aux frontières communes. La valeur de remplissage reste son prix réel.
    for territoire in sorted(territoires, key=lambda t: t["code"] == departement):
        code = territoire["code"]
        ligne = observations.get(code)
        valeur = ligne.prix_median_m2_appartement if ligne is not None else None
        volume = ligne.nb_ventes_appartement if ligne is not None else None
        valeur_affichee = montant(valeur) if pd.notna(valeur) else "Indisponible"
        volume_affiche = nombre_fr(volume) if pd.notna(volume) else "Indisponible"
        codes.append(code)
        prix.append(float(valeur) if pd.notna(valeur) else -1)
        details.append([code, territoire["nom"], valeur_affichee, volume_affiche])
        couleurs_trait.append("#112e4c" if code == departement else "#ffffff")
        largeurs_trait.append(3 if code == departement else 0.9)
    trace = go.Choroplethmap(
        geojson=URL_CONTOURS, featureidkey="properties.code", locations=codes,
        z=prix, zmin=-1, zmax=CLASSES_PRIX[-1][0] + 1, colorscale=echelle_prix(), showscale=False,
        marker=dict(line=dict(color=couleurs_trait, width=largeurs_trait)), customdata=details,
        hovertemplate=("<b>%{customdata[1]} (%{customdata[0]})</b><br>" + libelle_mois(date)
                       + "<br>Prix médian : %{customdata[2]}<br>Ventes : %{customdata[3]}<extra></extra>"),
    )
    figure = go.Figure(trace)
    figure.update_layout(
        template="none", margin=dict(l=0, r=0, t=0, b=0), clickmode="event",
        map=dict(style="white-bg", center=centre, zoom=zoom, fitbounds=False,
                 uirevision=f"{region}-{zone}-{largeur}x{hauteur}"),
        hoverlabel=dict(bgcolor="#1c3049", font_color="white", align="left"),
    )
    return figure
