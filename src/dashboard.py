"""Affiche le marché des appartements à partir des résultats déjà préparés par le pipeline.

L'ordre de lecture est le suivant : charger_resultats lit MySQL au démarrage,
creer_application conserve les observations en mémoire, puis les callbacks mettent
à jour la page lorsqu'une personne change une date, un département ou un graphique.
"""

import os
from functools import lru_cache

import pandas as pd
from dash import ClientsideFunction, Dash, Input, Output, State, ctx, html, no_update
from dash.exceptions import PreventUpdate
from flask import Response, request
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from carte import URL_CONTOURS, contours_departements, figure_carte
from config import creer_moteur
from graphiques import figure_calendrier, figure_divergences, figures_marche, figures_periodes
from interface import ZONES_CARTE, creer_layout, option_filtre, tableau_periodes
from periodes import (
    classe_variation, lecture_comparaison, libelle_mois, lignes_comparaison, mois_precedent, montant, nombre_fr,
    periodes_initiales, pourcentage_annuel, variation_mensuelle,
)


def charger_resultats() -> pd.DataFrame:
    """Lit une fois la table préparée par le pipeline, à l'ouverture du serveur.

    read_sql convertit les lignes MySQL en DataFrame pandas. parse_dates interprète
    la colonne du mois comme une date. Le bloc finally libère la connexion même si
    la lecture échoue ; les interactions suivantes utilisent le DataFrame en mémoire.
    """
    moteur = creer_moteur()
    try:
        with moteur.connect() as connexion:
            return pd.read_sql(
                text("SELECT * FROM resultats_marche_mensuel ORDER BY date_mois, code_departement"),
                connexion, parse_dates=["date_mois"],
            )
    finally:
        moteur.dispose()


def indicateurs(observation, mois: str, comparaison: pd.DataFrame, regional: bool) -> tuple[str, ...]:
    """Prépare les quatre valeurs du bandeau et leurs points de comparaison.

    La vue SQL apparie le département avec le même mois de l'année précédente.
    On peut donc expliquer chaque taux par son montant de départ, même si ce
    mois se trouve en dehors de la plage visible. Le rang, lui, se lit parmi
    les départements disposant d'un nombre de ventes pour le mois sélectionné.
    """
    if observation is None:
        statut = f"Aucune observation DVF pour ce département en {libelle_mois(mois)}."
        return "—", "—", "", "—", "", "—", "", statut

    prix = observation.prix_median_m2_appartement
    ventes = observation.nb_ventes_appartement
    ancien_prix = observation.prix_median_m2_an_precedent
    anciennes_ventes = observation.nb_ventes_an_precedent
    reference = libelle_mois(str(pd.Timestamp(mois) - pd.DateOffset(years=1)))

    prix_affiche = montant(prix).removesuffix("/m²") if pd.notna(prix) else "—"
    ventes_affichees = nombre_fr(ventes) if pd.notna(ventes) else "—"
    prix_reference = f"{montant(ancien_prix)} en {reference}" if pd.notna(ancien_prix) else f"Prix indisponible en {reference}"
    if pd.notna(anciennes_ventes):
        unite = "ventes" if anciennes_ventes > 1 else "vente"
        ventes_reference = f"{nombre_fr(anciennes_ventes)} {unite} en {reference}"
    else:
        ventes_reference = f"Volume indisponible en {reference}"

    # Le pipeline conserve le même rang pour des volumes égaux. Diviser par
    # l'effectif réellement classé évite par exemple d'annoncer 97 départements
    # lorsqu'un département manque ce mois-là. La région et le mois ont déjà
    # été filtrés avant l'appel, exactement comme dans le graphique de classement.
    colonne_rang = "rang_ventes_regional" if regional else "rang_ventes_national"
    rangs = comparaison.loc[comparaison.nb_ventes_appartement.notna(), colonne_rang].dropna()
    rang = observation[colonne_rang]
    detail_rang = "Rang indisponible"
    if pd.notna(ventes) and pd.notna(rang):
        niveau = "régional" if regional else "national"
        ordinal = "1ᵉʳ" if rang == 1 else f"{int(rang)}ᵉ"
        egalite = " (ex æquo)" if rangs.eq(rang).sum() > 1 else ""
        detail_rang = f"Rang {niveau} : {ordinal} sur {len(rangs)}{egalite}"

    # Une vente comptée à zéro reste une observation. Si c'est la valeur de
    # départ qui vaut zéro, le pourcentage serait une division par zéro. Cette
    # limite concerne le taux en question et laisse l'autre comparaison lisible.
    limites = []
    if pd.isna(prix) or pd.isna(ventes):
        limites.append(f"Données incomplètes pour {libelle_mois(mois)}.")
    if pd.isna(ancien_prix) or pd.isna(anciennes_ventes):
        limites.append(f"Référence annuelle incomplète pour {reference}.")
    if (pd.notna(ancien_prix) and ancien_prix == 0) or (pd.notna(anciennes_ventes) and anciennes_ventes == 0):
        limites.append("Un taux annuel est indisponible lorsque sa valeur de départ est zéro.")

    return (
        prix_affiche, pourcentage_annuel(observation.variation_prix_annuelle_pct), prix_reference,
        ventes_affichees, detail_rang, pourcentage_annuel(observation.variation_ventes_annuelle_pct),
        ventes_reference, " ".join(limites),
    )


def compter_divergences(perimetre: pd.DataFrame, dates: list[str]) -> pd.DataFrame:
    """Compte les départements dont le prix et les ventes évoluent en sens opposés.

    Chaque ligne comparable fournit deux booléens. Dans le groupement par mois,
    pandas additionne les True comme des 1. Le nombre de lignes comparables sert
    de dénominateur, y compris si l'une des deux variations est nulle. Un mois sans
    comparaison annuelle reçoit un effectif de zéro, ce que le graphique signale.
    """
    comparables = perimetre.dropna(subset=["variation_prix_annuelle_pct", "variation_ventes_annuelle_pct"])
    prix = comparables["variation_prix_annuelle_pct"]
    ventes = comparables["variation_ventes_annuelle_pct"]
    sens = comparables.assign(
        prix_baisse_ventes_hausse=(prix < 0) & (ventes > 0),
        prix_hausse_ventes_baisse=(prix > 0) & (ventes < 0),
    )
    evolution = sens.groupby("date_mois").agg(
        nb_comparables=("code_departement", "size"),
        prix_baisse_ventes_hausse=("prix_baisse_ventes_hausse", "sum"),
        prix_hausse_ventes_baisse=("prix_hausse_ventes_baisse", "sum"),
    )
    return evolution.reindex(dates, fill_value=0).rename_axis("date_mois").reset_index()


def creer_application(donnees: pd.DataFrame) -> Dash:
    # Les dates ISO se trient dans l'ordre chronologique et s'échangent facilement
    # entre Python et le navigateur. Les libellés en français sont réservés à l'écran.
    if donnees.empty:
        raise ValueError("La table de résultats est vide. Lance d’abord python src/pipeline.py.")
    # Les noms DVF perdent parfois leurs accents. Pour afficher le même nom
    # dans la carte, le menu et les graphiques, on reprend celui des contours
    # locaux grâce au code INSEE. Si le code est absent, on garde le nom DVF.
    # Seul l'affichage change, sans modifier la table ni rappeler l'API.
    noms_carte = {
        forme["properties"]["code"]: forme["properties"]["nom"]
        for forme in contours_departements()["features"]
    }
    donnees = donnees.assign(
        date_mois=pd.to_datetime(donnees["date_mois"]).dt.strftime("%Y-%m-%d"),
        nom_departement=donnees["code_departement"].map(noms_carte).fillna(donnees["nom_departement"]),
    )
    mois = sorted(donnees["date_mois"].unique())
    options_mois = [option_filtre(libelle_mois(m), m) for m in mois]
    departements = donnees[["code_departement", "nom_departement", "code_region", "nom_region"]].drop_duplicates()
    departements = departements.sort_values("code_departement")
    # Les callbacks du comparateur et des historiques accèdent toujours à un
    # département entier. On regroupe une fois au démarrage puis on cherche les mois
    # dans l'index. Le couple département/mois est unique dans la table MySQL.
    historiques = {
        code: groupe.set_index("date_mois")
        for code, groupe in donnees.groupby("code_departement", sort=False)
    }
    noms = departements.set_index("code_departement")["nom_departement"]
    regions = departements[["code_region", "nom_region"]].drop_duplicates().sort_values("nom_region")
    options_regions = [option_filtre("Toutes les régions", "toutes")] + [
        option_filtre(r.nom_region, r.code_region) for r in regions.itertuples()
    ]

    def options_departements(region):
        selection = departements if region == "toutes" else departements[departements.code_region == region]
        return [option_filtre(f"{d.code_departement} · {d.nom_departement}", d.code_departement)
                for d in selection.itertuples()]

    # L'exemple du README est aussi le point d'entrée de l'exploration.
    initial = "33" if "33" in noms.index else noms.index[0]
    mois_initial = "2025-03-01" if "2025-03-01" in mois else mois[-1]
    app = Dash(__name__, title="Marché des appartements · DVF", update_title=None)
    app.index_string = app.index_string.replace("<html>", '<html lang="fr">')
    app.layout = creer_layout(options_regions, options_departements("toutes"), options_mois, initial,
                              mois_initial, periodes_initiales(mois_initial, mois))

    # Les limites géographiques sont identiques pour tous les mois. Dash les sert
    # depuis le projet une seule fois par version ; les callbacks échangent ensuite
    # les prix, les ventes et les codes des départements, sans répéter les polygones.
    contours_json = app.server.json.dumps(contours_departements(), separators=(",", ":")).encode()

    @app.server.get(URL_CONTOURS)
    def servir_contours():
        reponse = Response(contours_json, mimetype="application/geo+json")
        reponse.cache_control.private = True
        reponse.cache_control.max_age = 86400
        reponse.add_etag()
        return reponse.make_conditional(request)

    @app.callback(
        Output("zone-carte", "value"), Output("commandes-carte", "hidden"),
        Input("departement", "value"), Input("region", "value"),
    )
    def cadrer_selection(departement, region):
        # Choisir la Réunion dans le filtre général doit aussi la rendre visible.
        # Le menu de cadrage permet de parcourir l'outre-mer à l'échelle nationale.
        # Pour une région précise, la carte se cadre directement sur ses contours.
        zone = departement if departement in ZONES_CARTE else "metropole"
        return zone, region != "toutes"

    app.clientside_callback(
        ClientsideFunction(namespace="dvfCarte", function_name="mesurerCadre"),
        Output("taille-carte", "data"), Input("cadre-carte", "id"),
    )

    @app.callback(
        Output("carte-prix", "figure"), Output("lecture-carte", "children"),
        Input("region", "value"), Input("departement", "value"),
        Input("mois", "value"), Input("zone-carte", "value"),
        Input("taille-carte", "data"),
    )
    def afficher_carte(region, departement, date, zone, taille):
        if departement not in historiques or date not in mois or zone not in ZONES_CARTE:
            raise PreventUpdate
        if not isinstance(taille, list) or len(taille) != 2 or not all(
            isinstance(cote, int) and cote > 40 for cote in taille
        ):
            raise PreventUpdate
        comparaison = donnees[donnees.date_mois == date]
        if region != "toutes":
            comparaison = comparaison[comparaison.code_region == region]
            libelle_zone = regions.loc[regions.code_region == region, "nom_region"]
            if libelle_zone.empty:
                raise PreventUpdate
            lieu = libelle_zone.iloc[0]
        else:
            lieu = ZONES_CARTE.get(zone, "France métropolitaine")
        return figure_carte(comparaison, departement, date, region, zone, taille), f"{lieu} · {libelle_mois(date)}"

    @lru_cache(maxsize=len(regions) + 1)
    def divergences_du_perimetre(region):
        # À données identiques, ce comptage dépend uniquement de la région. Changer
        # le mois ou le département n'oblige donc pas à regrouper les mêmes milliers
        # de lignes. Le cache appartient à cette application et repart à zéro quand
        # le serveur recharge la table de résultats. Il contient au plus 18 périmètres
        # pour le jeu livré (17 régions et l'ensemble national).
        perimetre = donnees if region == "toutes" else donnees[donnees.code_region == region]
        return compter_divergences(perimetre, mois)

    @app.callback(
        Output("compar-a-debut", "value"), Output("compar-b-debut", "value"),
        Input("compar-a-fin", "value"), Input("compar-b-fin", "value"), State("compar-mode", "value"),
        prevent_initial_call=True,
    )
    def preparer_plages(mois_depart, mois_arrivee, mode):
        # Quand on choisit un mois, son début masqué le suit. Si on ouvre ensuite
        # les plages, on retrouve ce mois à la fois au début et à la fin.
        # Une plage définie manuellement reste en mémoire tant que son mois visible
        # n'est pas modifié en mode simple.
        if "plages" in (mode or []):
            raise PreventUpdate
        changements = ctx.triggered_prop_ids
        return (
            mois_depart if "compar-a-fin.value" in changements else no_update,
            mois_arrivee if "compar-b-fin.value" in changements else no_update,
        )

    @app.callback(
        Output("compar-tableau", "children"), Output("compar-contexte", "children"),
        Output("compar-prix", "figure"), Output("compar-ventes", "figure"),
        Output("compar-message", "children"), Output("compar-commandes", "className"),
        Input("departement", "value"), Input("compar-a-debut", "value"), Input("compar-a-fin", "value"),
        Input("compar-b-debut", "value"), Input("compar-b-fin", "value"), Input("compar-mode", "value"),
    )
    def comparer(departement, debut_depart, fin_depart, debut_arrivee, fin_arrivee, mode):
        """Calcule l'écart de l'arrivée par rapport au départ dans le mode choisi."""
        if departement not in historiques:
            raise PreventUpdate
        plages = "plages" in (mode or [])
        commandes = "compar-commandes mode-plages" if plages else "compar-commandes mode-mois"
        # En lecture mensuelle seuls les deux menus visibles déterminent le résultat.
        # Une plage couvre tous les mois entre ses bornes. Dans les deux modes,
        # le signe correspond à la seconde sélection moins la première.
        periodes = [(debut_depart if plages else fin_depart, fin_depart),
                    (debut_arrivee if plages else fin_arrivee, fin_arrivee)]
        for titre, (debut, fin) in zip(("Période de départ", "Période d’arrivée"), periodes):
            if debut not in mois or fin not in mois or debut > fin:
                # Pendant une modification, le début peut momentanément dépasser
                # la fin. Effacer l'ancien résultat évite d'afficher des chiffres qui
                # correspondraient encore au choix précédent.
                message = f"{titre} : choisissez un mois de fin égal ou postérieur au mois de début."
                return None, noms[departement], *figures_periodes([]), message, commandes
        lignes = lignes_comparaison(historiques[departement], periodes)
        # Chaque écart forme un bloc avec son intitulé. Sur mobile, le deuxième
        # bloc passe à la ligne sans éloigner le nombre de ce qu'il mesure.
        resume = [
            html.Span([f"{titre} : ", html.Strong(texte, className=classe)], className="mesure-comparaison")
            if titre else texte
            for titre, texte, classe in lecture_comparaison(lignes, plages)
        ]
        return tableau_periodes(lignes, plages=plages), noms[departement], *figures_periodes(lignes), resume, commandes

    @app.callback(
        Output("departement", "options"), Output("departement", "value"),
        Output("mois", "options"), Output("mois", "value"),
        inputs={
            "region": Input("region", "value"), "periode": Input("periode", "value"),
            "clics": {nom: Input(nom, "clickData") for nom in
                      ("prix", "ventes", "nuage", "classement", "divergences", "calendrier", "carte-prix")},
            "departement": State("departement", "value"), "date": State("mois", "value"),
            "anciens_mois": State("mois", "options"),
        },
        prevent_initial_call=True,
    )
    def synchroniser(region, periode, clics, departement, date, anciens_mois):
        # Les valeurs Input déclenchent ce callback ; State donne le contexte déjà
        # affiché sans déclencher un nouvel appel. triggered_id identifie le contrôle
        # qui vient de changer. no_update conserve les autres sélections à l'écran.
        origine = ctx.triggered_id
        if origine == "region":
            options = options_departements(region)
            codes = [option["value"] for option in options]
            return options, departement if departement in codes else codes[0], no_update, no_update
        debut, fin = periode
        if origine == "periode":
            # La poignée déplacée devient le mois de référence, même si la plage s'agrandit.
            if anciens_mois and mois[fin] != anciens_mois[-1]["value"]:
                date = mois[fin]
            elif anciens_mois and mois[debut] != anciens_mois[0]["value"]:
                date = mois[debut]
            else:
                date = min(max(date or mois[debut], mois[debut]), mois[fin])
            return no_update, no_update, options_mois[debut:fin + 1], date
        clic = clics.get(origine)
        if not clic or not clic.get("points"):
            raise PreventUpdate
        point = clic["points"][0]
        if origine == "carte-prix":
            # Un contour gris reste consultable au survol. Seuls les départements
            # présents dans le filtre courant peuvent devenir la sélection commune.
            code = point.get("location")
            if code != departement and code in {d["value"] for d in options_departements(region)}:
                return no_update, code, no_update, no_update
            raise PreventUpdate
        # Pour une cellule Plotly, les coordonnées identifient le mois et l'année.
        if origine == "calendrier":
            numero_mois, annee = point.get("x"), point.get("y")
            if isinstance(numero_mois, (int, float)) and isinstance(annee, (int, float)):
                date_case = f"{int(annee):04d}-{int(numero_mois):02d}-01"
                if date_case in mois[debut:fin + 1]:
                    return no_update, no_update, no_update, date_case
            raise PreventUpdate
        # Pour une barre ou un point, customdata contient la clé réelle (mois ou
        # code du département). On évite ainsi de déduire une date ou un identifiant
        # depuis le libellé de l'infobulle, qui n'est qu'un texte de présentation.
        detail = point.get("customdata")
        if not detail:
            raise PreventUpdate
        valeur = detail[0]
        if origine in ("prix", "ventes", "divergences") and valeur in mois[debut:fin + 1]:
            return no_update, no_update, no_update, valeur
        if origine in ("nuage", "classement") and valeur in {d["value"] for d in options_departements(region)}:
            return no_update, valeur, no_update, no_update
        raise PreventUpdate

    @app.callback(
        Output("contexte-departement", "children"), Output("contexte-mois", "children"),
        Output("contexte", "aria-label"), Output("kpi-prix", "children"),
        Output("kpi-prix-annuel", "children"), Output("kpi-prix-reference", "children"),
        Output("kpi-ventes", "children"), Output("kpi-rang", "children"),
        Output("kpi-variation", "children"), Output("kpi-ventes-reference", "children"),
        Output("statut", "children"), Output("periode-libelle", "children"),
        Output("prix", "figure"), Output("ventes", "figure"), Output("nuage", "figure"),
        Output("classement", "figure"), Output("divergences", "figure"), Output("calendrier-selection", "data"),
        Output("lecture-divergences", "children"), Output("lecture-calendrier", "children"),
        Output("kpi-prix-mensuel", "children"),
        Output("kpi-prix-annuel", "className"), Output("kpi-variation", "className"),
        Output("kpi-prix-mensuel", "className"),
        Input("region", "value"), Input("departement", "value"), Input("mois", "value"), Input("periode", "value"),
    )
    def afficher(region, departement, date, periode):
        debut, fin = periode
        if departement not in noms.index or date not in mois[debut:fin + 1]:
            raise PreventUpdate
        regional = region != "toutes"
        perimetre = donnees[donnees.code_region == region] if regional else donnees
        comparaison = perimetre[perimetre.date_mois == date]
        dates = mois[debut:fin + 1]
        # La variation mensuelle utilise l'historique complet, car le mois précédent
        # peut se trouver avant la limite gauche du curseur. Pour dessiner les courbes,
        # on restreint ensuite l'historique aux dates visibles. reindex laisse un vide
        # aux dates sans observation, au lieu de compter artificiellement zéro vente.
        historique = historiques[departement]
        evolution_mensuelle = variation_mensuelle(historique, date)
        prix = historique["prix_median_m2_appartement"]
        classe_mensuelle = classe_variation(prix.get(date), prix.get(mois_precedent(date)))
        historique = historique.reindex(dates).rename_axis("date_mois").reset_index()
        selection = comparaison[comparaison.code_departement == departement]
        ligne = selection.iloc[0] if not selection.empty else None
        nom = noms[departement]
        mois_affiche = libelle_mois(date)
        contexte = f"{nom} · {mois_affiche}"
        plage = f"{libelle_mois(mois[debut])} – {libelle_mois(mois[fin])}"
        figures = figures_marche(historique, comparaison, departement, date, regional)
        evolution = divergences_du_perimetre(region).iloc[debut:fin + 1]
        bilan = evolution.loc[evolution.date_mois == date].iloc[0]
        zone = perimetre.nom_region.iloc[0] if regional else "Tous les départements DVF"
        opposes = bilan.prix_baisse_ventes_hausse + bilan.prix_hausse_ventes_baisse
        if bilan.nb_comparables:
            resume = f"{opposes} sur {bilan.nb_comparables} en sens opposés"
        else:
            resume = "Comparaison annuelle indisponible"
        lecture_divergences = f"{zone} · {libelle_mois(date)} · {resume}."
        if ligne is None or pd.isna(ligne.nb_ventes_appartement):
            lecture_calendrier = f"{contexte} · Donnée indisponible."
        else:
            lecture_calendrier = f"{contexte} · {nombre_fr(ligne.nb_ventes_appartement)} ventes"
            if pd.notna(ligne.nb_ventes_an_precedent):
                lecture_calendrier += f", contre {nombre_fr(ligne.nb_ventes_an_precedent)} un an plus tôt"
            lecture_calendrier += "."
        return (
            nom, mois_affiche, f"{nom}, {mois_affiche}",
            *indicateurs(ligne, date, comparaison, regional), plage, *figures,
            figure_divergences(evolution, date), figure_calendrier(historique, date),
            lecture_divergences, lecture_calendrier, evolution_mensuelle,
            classe_variation(ligne.variation_prix_annuelle_pct if ligne is not None else None),
            classe_variation(ligne.variation_ventes_annuelle_pct if ligne is not None else None),
            f"detail-indicateur {classe_mensuelle}",
        )

    # Le survol du calendrier change seulement le contour d'une case. Le traiter
    # dans le navigateur rend ce mouvement immédiat et évite un aller-retour vers
    # Python à chaque passage de la souris. Un clic reste une sélection partagée.
    app.clientside_callback(
        ClientsideFunction(namespace="dvf", function_name="cadreCalendrier"),
        Output("calendrier", "figure"),
        Input("calendrier-selection", "data"), Input("calendrier", "hoverData"),
    )
    return app


if __name__ == "__main__":
    try:
        application = creer_application(charger_resultats())
    except (ValueError, SQLAlchemyError):
        raise SystemExit(
            "Impossible de charger le marché. Vérifie la connexion MySQL dans .env "
            "et exécute python src/pipeline.py pour préparer la table de résultats."
        ) from None
    application.run(host="127.0.0.1", port=int(os.environ.get("PORT", "8050")), debug=False)
