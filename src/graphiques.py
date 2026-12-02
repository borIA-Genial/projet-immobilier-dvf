"""Transforme les données de l’observatoire en figures Plotly pour Dash.

Une trace représente une série de points, de barres ou de cases. Elle contient les
coordonnées que Plotly doit tracer (x, y et parfois z). Le dictionnaire layout
règle la présentation de l’ensemble, par exemple les axes et les annotations.
Chaque fonction renvoie sa figure au callback de dashboard.py. Les tris, rangs et
variations annuelles déjà disponibles dans MySQL sont repris tels quels.
"""

import pandas as pd
import plotly.graph_objects as go

from periodes import montant, nombre_fr, pourcentage_annuel


ENCRE = "#1c3049"
SELECTION = "#173d73"
BLEU = "#316eae"
PAIRS = "#90b5d9"
GRILLE = "#e1e8f0"
MOIS_COURTS = ("janv.", "févr.", "mars", "avr.", "mai", "juin",
               "juil.", "août", "sept.", "oct.", "nov.", "déc.")


def libelle_date(date_iso):
    """Convertit la date ISO lue en base, par exemple 2025-03-01, en « mars 2025 »."""
    date = pd.Timestamp(date_iso)
    return f"{MOIS_COURTS[date.month - 1]} {date.year}"


def figure_base():
    """Crée le cadre commun avant que chaque graphique y ajoute ses propres données."""
    # Chaque appel crée un nouvel objet : modifier l'axe du calendrier ne change donc
    # pas celui de l'historique. « fixedrange » immobilise les axes. Le clic
    # reste disponible pour la sélection d'un mois ou d'un département dans Dash.
    figure = go.Figure()
    figure.update_layout(
        template="none", height=265, margin=dict(l=58, r=18, t=18, b=44),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Arial, sans-serif", size=11, color=ENCRE),
        hoverlabel=dict(bgcolor=ENCRE, font_color="white", align="left"),
        separators=", ", showlegend=False, clickmode="event",
    )
    figure.update_xaxes(showgrid=False, zeroline=False, fixedrange=True)
    figure.update_yaxes(gridcolor=GRILLE, zeroline=False, fixedrange=True, nticks=5)
    return figure


def signaler(figure, message, centre=False):
    # Avec xref et yref réglés sur « paper », les coordonnées sont des fractions
    # de la surface du graphique. Le message reste lisible même si les données
    # manquent et que Plotly ne peut pas déterminer d'échelle à partir des valeurs.
    figure.add_annotation(
        xref="paper", yref="paper", x=0.5 if centre else 0, y=0.5 if centre else 1,
        xanchor="center" if centre else "left", showarrow=False, text=message,
        font=dict(size=11, color=ENCRE), bgcolor="rgba(255,255,255,0.92)",
    )


def historique_mensuel(historique, mois, colonne):
    """Trace une observation par mois pour le département et la plage de dates choisis."""
    figure = figure_base()
    if historique.empty:
        signaler(figure, "Aucune observation sur cette période", centre=True)
        return figure

    dates = historique["date_mois"].tolist()
    valeurs = historique[colonne]
    prix = colonne == "prix_median_m2_appartement"
    unite = "€/m²" if prix else "ventes"
    # L'infobulle rapproche la valeur du mois et son évolution depuis le même mois
    # un an plus tôt. Le taux vient de la vue SQL, y compris si le mois de référence
    # précède la plage affichée. La date ISO reste le premier élément de customdata :
    # le callback de sélection la lit quand on clique sur un point ou une barre.
    colonne_annuelle = "variation_prix_annuelle_pct" if prix else "variation_ventes_annuelle_pct"
    details = []
    for date, valeur, taux in zip(dates, valeurs, historique[colonne_annuelle]):
        libelle = "Indisponible"
        if pd.notna(valeur):
            libelle = montant(valeur) if prix else f"{nombre_fr(valeur)} {'ventes' if valeur > 1 else 'vente'}"
        details.append([date, pourcentage_annuel(taux, indisponible="Indisponible"), libelle])
    points = dict(
        x=dates, y=valeurs.tolist(), customdata=details,
        hovertext=[libelle_date(date) for date in dates],
        hovertemplate=("%{hovertext}<br><b>%{customdata[2]}</b>"
                       "<br>Variation sur un an : %{customdata[1]}<extra></extra>"),
    )
    if prix:
        figure.add_scatter(
            **points, mode="lines+markers", connectgaps=False,
            line=dict(color=BLEU, width=2.6),
            marker=dict(size=[11 if date == mois else 4 for date in dates],
                        symbol=["diamond" if date == mois else "circle" for date in dates],
                        color=[SELECTION if date == mois else BLEU for date in dates],
                        line=dict(color="white", width=[1.4 if date == mois else 0 for date in dates])),
        )
    else:
        figure.add_bar(
            **points, marker=dict(color=[SELECTION if date == mois else PAIRS for date in dates],
                                  line=dict(color=SELECTION, width=[2 if date == mois else 0 for date in dates])),
            width=1000 * 60 * 60 * 24 * 21,
        )
        figure.update_yaxes(rangemode="tozero")
    figure.add_shape(
        type="line", x0=mois, x1=mois, yref="paper", y0=0, y1=1, layer="below",
        line=dict(color=SELECTION, width=1, dash="dot"),
    )
    # Un mois manquant reste dans la chronologie car le callback a réindexé les données.
    # connectgaps=False interrompt la courbe au passage du trou. On s'appuie sur les
    # dates de la plage, et non sur les seules valeurs publiées, pour aligner les axes
    # du prix et des ventes. Au plus quatre repères évitent d'entasser 60 libellés.
    premier, dernier = pd.Timestamp(dates[0]), pd.Timestamp(dates[-1])
    marge = pd.Timedelta(days=17)
    indices = sorted({round(i * (len(dates) - 1) / 3) for i in range(4)})
    dates_repere = [dates[i] for i in indices]
    figure.update_xaxes(
        type="date", range=[premier - marge, dernier + marge], tickvals=dates_repere,
        ticktext=[libelle_date(date) for date in dates_repere], tickmode="array",
    )
    figure.update_yaxes(title_text=unite, title_standoff=6, tickformat=",.0f")
    if valeurs.isna().all():
        signaler(figure, "Aucune valeur disponible sur cette période", centre=True)
    elif historique.loc[historique["date_mois"] == mois, colonne].isna().any():
        signaler(figure, "Valeur indisponible pour le mois sélectionné")
    return figure


def variations_annuelles(comparaison, departement):
    """Compare les départements du périmètre pendant le même mois civil."""
    # Un point représente un département. L'abscisse est sa variation de prix depuis
    # le même mois un an plus tôt. L'ordonnée est la variation des ventes sur cette
    # même base. Il faut deux coordonnées connues. Une variation égale à zéro reste
    # exploitable, tandis qu'une valeur absente est écartée par dropna.
    figure = figure_base()
    prix = "variation_prix_annuelle_pct"
    ventes = "variation_ventes_annuelle_pct"
    comparables = comparaison.dropna(subset=[prix, ventes])
    figure.update_xaxes(title_text="Variation du prix sur un an (%)", title_standoff=7,
                        showgrid=True, gridcolor=GRILLE, zeroline=True, zerolinecolor=PAIRS,
                        rangemode="tozero")
    figure.update_yaxes(title_text="Variation des ventes (%)", title_standoff=6,
                        zeroline=True, zerolinecolor=PAIRS, rangemode="tozero")
    figure.update_layout(margin=dict(l=62, b=55))
    if comparables.empty:
        signaler(figure, "Comparaison annuelle indisponible<br>pour ce mois et ce périmètre", centre=True)
        figure.update_xaxes(showticklabels=False)
        figure.update_yaxes(showticklabels=False)
        return figure

    # Tracer le département choisi en dernier pour qu’il reste visible si deux points se superposent.
    selection = comparables["code_departement"] == departement
    for groupe, couleur, taille, symbole in (
        (comparables.loc[~selection], PAIRS, 8, "circle"),
        (comparables.loc[selection], SELECTION, 13, "diamond"),
    ):
        figure.add_scatter(
            x=groupe[prix].tolist(), y=groupe[ventes].tolist(), mode="markers",
            marker=dict(color=couleur, size=taille, symbol=symbole, line=dict(color="white", width=1)),
            customdata=groupe[["code_departement", "nom_departement"]].values.tolist(),
            hovertemplate=("<b>%{customdata[1]} (%{customdata[0]})</b>"
                           "<br>Prix sur un an : %{x:+,.2f} %"
                           "<br>Ventes sur un an : %{y:+,.2f} %<extra></extra>"),
        )
    if not selection.any():
        signaler(figure, "Département choisi sans comparaison annuelle")
    return figure


def classement_mensuel(comparaison, departement, regional):
    """Présente le classement par ventes préparé par le pipeline Python."""
    # Le rang régional sert uniquement quand le filtre de région est actif. Les
    # ex æquo gardent le rang calculé dans le pipeline. Trier aussi par code rend
    # l'ordre d'affichage stable entre deux départements ayant la même place.
    figure = figure_base()
    rang = "rang_ventes_regional" if regional else "rang_ventes_national"
    classes = comparaison.dropna(subset=[rang]).sort_values([rang, "code_departement"])
    if classes.empty:
        signaler(figure, "Aucun département classé pour ce mois", centre=True)
        return figure

    # Limiter à huit barres rend le classement lisible sur un téléphone. La ligne
    # du département sélectionné est ensuite ajoutée pour situer son véritable rang
    # même s'il est, par exemple, 16e. drop_duplicates le conserve une seule fois
    # s'il figure déjà parmi les huit premiers.
    premiers = classes.head(8)
    selection = classes.loc[classes["code_departement"] == departement]
    visibles = pd.concat([premiers, selection]).drop_duplicates("code_departement")
    etiquettes = []
    for place, nom in zip(visibles[rang], visibles["nom_departement"]):
        nom_court = nom if len(nom) <= 17 else nom[:16] + "…"
        etiquettes.append(f"{int(place)} · {nom_court}")
    figure.add_bar(
        x=visibles["nb_ventes_appartement"].tolist(), y=visibles["code_departement"].tolist(),
        orientation="h",
        marker=dict(
            color=[SELECTION if code == departement else PAIRS for code in visibles["code_departement"]],
            line=dict(color=SELECTION, width=[2 if code == departement else 0 for code in visibles["code_departement"]]),
        ),
        customdata=visibles[["code_departement", "nom_departement", rang]].values.tolist(),
        text=visibles["nb_ventes_appartement"].tolist(), texttemplate="%{text:,.0f}",
        textposition="outside", textfont_size=10, cliponaxis=False,
        hovertemplate=("<b>%{customdata[1]} (%{customdata[0]})</b><br>Rang %{customdata[2]}"
                       "<br>%{x:,.0f} ventes<extra></extra>"),
    )
    figure.update_yaxes(type="category", autorange="reversed", tickmode="array", showgrid=False,
                        tickvals=visibles["code_departement"].tolist(), ticktext=etiquettes)
    figure.update_xaxes(showticklabels=False, range=[0, max(1, visibles["nb_ventes_appartement"].max()) * 1.24])
    figure.update_layout(margin=dict(l=128, r=23, t=23, b=12), bargap=0.35)
    if selection.empty:
        signaler(figure, "Département choisi sans rang ce mois-ci")
    return figure


def figures_marche(historique, comparaison, departement, mois, regional):
    """Construit les deux historiques et les deux comparaisons du mois choisi."""
    return (
        historique_mensuel(historique, mois, "prix_median_m2_appartement"),
        historique_mensuel(historique, mois, "nb_ventes_appartement"),
        variations_annuelles(comparaison, departement),
        classement_mensuel(comparaison, departement, regional),
    )


def figure_divergences(evolution, mois):
    """Part des départements comparables dont les deux variations annuelles sont de signes opposés."""
    figure = figure_base()
    if evolution.empty:
        signaler(figure, "Aucun mois dans cette période", centre=True)
        return figure

    dates = evolution["date_mois"].tolist()
    totaux = evolution["nb_comparables"]
    # Le dénominateur est recalculé pour chaque mois et périmètre : seuls les
    # départements possédant les DEUX variations annuelles peuvent y entrer.
    # Si 29 départements sur 97 montrent un prix en baisse et des ventes en hausse,
    # la hauteur de cette barre vaut 100 × 29 / 97. where remplace un dénominateur
    # nul par une valeur manquante pour ne pas afficher un faux 0 %.
    for colonne, nom, detail, couleur in (
        ("prix_baisse_ventes_hausse", "Prix ↓ ventes ↑", "Prix en baisse, ventes en hausse", PAIRS),
        ("prix_hausse_ventes_baisse", "Prix ↑ ventes ↓", "Prix en hausse, ventes en baisse", SELECTION),
    ):
        effectifs = evolution[colonne]
        parts = (100 * effectifs / totaux.where(totaux > 0)).tolist()
        figure.add_bar(
            name=nom, x=dates, y=parts, width=21 * 86400000,
            marker=dict(color=couleur, line=dict(color=SELECTION, width=[1.5 if date == mois else 0 for date in dates])),
            customdata=[[date, libelle_date(date), int(n), int(total)]
                        for date, n, total in zip(dates, effectifs, totaux)],
            hovertemplate=("<b>%{customdata[1]}</b><br>" + detail
                           + "<br>%{customdata[2]} sur %{customdata[3]} comparables (%{y:.1f} %)<extra></extra>"),
        )

    # Deux situations seraient invisibles si l'on dessinait seulement des barres :
    # zéro département comparable (la part est inconnue), ou des départements
    # comparables mais aucun en évolution opposée (la part est bien de 0 %).
    # La croix et le cercle creux rendent cette distinction accessible au survol.
    colonnes = ["prix_baisse_ventes_hausse", "prix_hausse_ventes_baisse"]
    sans_divergence = (totaux > 0) & (evolution[colonnes].sum(axis=1) == 0)
    for masque, symbole, libelle in (
        (totaux == 0, "x", "Sans comparaison"),
        (sans_divergence, "circle-open", "Aucune évolution opposée"),
    ):
        lignes = evolution[masque]
        if not lignes.empty:
            figure.add_scatter(
                name=libelle, mode="markers", marker=dict(color=ENCRE, size=6, symbol=symbole),
                x=lignes["date_mois"].tolist(), y=[0] * len(lignes),
                customdata=[[d, libelle_date(d), int(n)] for d, n in zip(lignes["date_mois"], lignes["nb_comparables"])],
                hovertemplate=("<b>%{customdata[1]}</b><br>" + libelle
                               + "<br>Départements comparables : %{customdata[2]}<extra></extra>"),
                showlegend=False,
            )

    reperes = [dates[i] for i in sorted({round(k * (len(dates) - 1) / 3) for k in range(4)})]
    marge = pd.Timedelta(days=17)
    figure.update_xaxes(type="date", range=[pd.Timestamp(dates[0]) - marge, pd.Timestamp(dates[-1]) + marge],
                        tickvals=reperes, ticktext=[libelle_date(d) for d in reperes])
    figure.update_yaxes(range=[-4, 101], tickvals=[0, 25, 50, 75, 100],
                        ticktext=["0 %", "25 %", "50 %", "75 %", "100 %"])
    figure.update_layout(
        barmode="stack", showlegend=True, margin=dict(l=46, r=13, t=37, b=35),
        legend=dict(orientation="h", x=0, y=1.04, yanchor="bottom", font_size=10,
                    itemclick=False, itemdoubleclick=False),
    )
    figure.add_shape(type="line", x0=mois, x1=mois, yref="paper", y0=0, y1=1,
                     line=dict(color=ENCRE, width=1.3, dash="dot"), layer="above")
    if not totaux.any():
        signaler(figure, "Aucune comparaison annuelle disponible<br>sur cette période", centre=True)
    return figure


def figure_calendrier(historique, mois):
    """Volumes de ventes sur une grille où chaque colonne correspond au même mois de l'année."""
    figure = figure_base()
    if historique.empty:
        signaler(figure, "Aucun mois dans cette période", centre=True)
        return figure

    ventes = historique.set_index("date_mois")["nb_ventes_appartement"]
    annees = sorted({int(date[:4]) for date in ventes.index})
    numeros_mois = list(range(1, 13))
    # Une carte de chaleur attend une matrice z[année][mois] : ici chaque case
    # contient un nombre de ventes du département. La seconde matrice garde la date
    # de chaque case dans le même ordre. Un mois hors de la plage affichée n'a
    # aucune date cliquable. Un mois dans cette plage peut avoir une date mais
    # aucune valeur DVF. Il sera marqué d'une croix plus bas.
    niveaux, details = [], []
    for annee in annees:
        ligne, info = [], []
        for numero in numeros_mois:
            date = f"{annee}-{numero:02d}-01"
            nombre = ventes.get(date)
            ligne.append(int(nombre) if pd.notna(nombre) else None)
            info.append([date, libelle_date(date)] if date in ventes.index else [None, None])
        niveaux.append(ligne)
        details.append(info)

    # L'échelle des couleurs se lit pour le département et la plage actuellement
    # choisis. Sa borne haute apparaît sous le calendrier. Fixer la borne basse à 0
    # donne un sens au ton le plus clair et laisse les données absentes en blanc.
    maximum = int(ventes.max()) if ventes.notna().any() else 0
    figure.add_heatmap(
        x=numeros_mois, y=annees, z=niveaux, customdata=details, xgap=2, ygap=2,
        zmin=0, zmax=max(maximum, 1), colorscale=[[0, "#e1edf7"], [.5, PAIRS], [1, "#275b96"]],
        showscale=bool(ventes.notna().any()), hoverongaps=False,
        colorbar=dict(orientation="h", x=1, xanchor="right", y=-.17, yanchor="top", len=.51,
                      thickness=7, outlinewidth=0, tickvals=sorted({0, maximum}), tickformat=",.0f",
                      title=dict(text="Ventes", side="right", font_size=10), tickfont_size=9),
        hovertemplate="<b>%{customdata[1]}</b><br>%{z:,.0f} ventes<extra></extra>",
    )
    manquants = ventes[ventes.isna()].index
    if len(manquants):
        figure.add_scatter(
            x=[int(d[5:7]) for d in manquants], y=[int(d[:4]) for d in manquants],
            mode="markers", marker=dict(symbol="x", size=8, color="#52677f"),
            customdata=[[d, libelle_date(d)] for d in manquants],
            hovertemplate="<b>%{customdata[1]}</b><br>Donnée absente<extra></extra>",
        )
        figure.add_annotation(x=0, y=-.22, xref="paper", yref="paper", xanchor="left",
                              text="× Donnée absente", showarrow=False, font_size=10)

    # Ce cadre est ancré sur le mois sélectionné. Le navigateur en déplace une
    # copie pendant le survol. Au départ de la souris, la sélection revient ici
    # sans requête SQL ni nouveau calcul du nombre de ventes (assets/calendrier.js).
    mois_choisi = pd.Timestamp(mois)
    if mois in ventes.index:
        # Le liseré blanc au centre du contour bleu garde la sélection visible
        # sur les cases foncées comme sur les très claires. Les deux rectangles
        # superposés suivent ensuite la même case lors du survol.
        for couleur, epaisseur in ((SELECTION, 4), ("white", 1.3)):
            figure.add_shape(type="rect", x0=mois_choisi.month - .47, x1=mois_choisi.month + .47,
                             y0=mois_choisi.year - .47, y1=mois_choisi.year + .47,
                             line=dict(color=couleur, width=epaisseur))
    figure.update_xaxes(range=[.5, 12.5], tickmode="array", tickvals=numeros_mois,
                        ticktext=["jan", "fév", "mar", "avr", "mai", "juin", "juil", "aoû", "sep", "oct", "nov", "déc"],
                        tickangle=0, tickfont_size=10)
    figure.update_yaxes(range=[annees[-1] + .5, annees[0] - .5], tickmode="array",
                        tickvals=annees, ticktext=[str(a) for a in annees], showgrid=False)
    figure.update_layout(margin=dict(l=37, r=12, t=16, b=61))
    return figure


def figures_periodes(lignes):
    """Compare les périodes sur deux lignes dont les dates restent toujours visibles."""
    # Chaque intervalle occupe sa propre ligne, y compris si les deux sélections
    # portent sur les mêmes mois. Sur petit écran, on répartit les dates d'un
    # intervalle sur deux lignes. Le survol reprend leurs noms en entier.
    etiquettes = [ligne["periode"].replace(" – ", "<br>à ") for ligne in lignes]
    prix = figure_comparaison_periodes(lignes, etiquettes, prix=True)
    ventes = figure_comparaison_periodes(lignes, etiquettes, prix=False)
    return prix, ventes


def figure_comparaison_periodes(lignes, etiquettes, prix):
    """Affiche soit le prix du dernier mois, soit le nombre moyen de ventes par mois."""
    # La source publie un prix médian par mois. Pour deux premiers trimestres, on
    # peut comparer les médianes de mars, mais on ne peut pas retrouver la médiane
    # des transactions des trois mois. Pour les ventes, on dispose des effectifs :
    # leur moyenne mensuelle permet de comparer des intervalles de durées différentes.
    figure = figure_base()
    if not lignes:
        figure.update_xaxes(visible=False)
        figure.update_yaxes(visible=False)
        figure.update_layout(height=155)
        signaler(figure, "Vérifiez les dates des deux périodes", centre=True)
        return figure

    # Les coordonnées doivent être numériques pour que Plotly les positionne. Les
    # champs « prix » et « moyenne » sont des chaînes déjà formatées en français,
    # destinées aux étiquettes. None rend l'absence explicite et ne crée aucun point.
    cle_valeur = "prix_valeur" if prix else "moyenne_valeur"
    valeurs = [ligne[cle_valeur] for ligne in lignes]
    deux_mois_simples = all(ligne["nombre_mois"] == 1 for ligne in lignes)
    positions = list(range(len(lignes)))
    couleurs = [PAIRS] + [SELECTION] * (len(lignes) - 1)
    annotations = []
    details = []
    for position, ligne in enumerate(lignes):
        valeur = valeurs[position]
        volume_affiche = ligne["ventes"] if deux_mois_simples else ligne["moyenne"]
        etiquette = ligne["prix"] if prix else volume_affiche
        if valeur is None:
            etiquette = "Indisponible"
        # Une colonne alignée garde les chiffres lisibles, y compris au format mobile.
        annotations.append(dict(
            x=1, xref="paper", xanchor="left", xshift=7, y=position, yref="y",
            text=etiquette, showarrow=False,
            font=dict(size=11, color=ENCRE if valeur is not None else "#52677f"),
        ))
        ecart = "Prix de départ" if position == 0 else f"Écart avec le prix de départ : {ligne['ecart']}"
        ventes_mois = ligne["ventes"]
        if deux_mois_simples and ligne["moyenne_valeur"] is not None:
            unite = "ventes" if ligne["moyenne_valeur"] > 1 else "vente"
            ventes_mois += f" {unite}"
        details.append([ligne["periode"], ligne["prix"], ecart, ligne["moyenne"],
                        ligne["ventes"], ligne["couverture"], ventes_mois])

    points = dict(x=valeurs, y=positions, customdata=details)
    if prix:
        figure.add_scatter(
            **points, mode="markers", marker=dict(
                size=12, color=couleurs, symbol=["diamond"] + ["circle"] * (len(lignes) - 1),
                line=dict(color=SELECTION, width=1.2),
            ),
            hovertemplate=("<b>%{customdata[0]}</b><br>" + ("Prix médian : " if deux_mois_simples else "Prix du dernier mois : ")
                           + "%{customdata[1]}<br>%{customdata[2]}<extra></extra>"),
        )
        disponibles = [valeur for valeur in valeurs if valeur is not None]
        if disponibles:
            minimum, maximum = min(disponibles), max(disponibles)
            marge = max(1, (maximum - minimum) * .15, maximum * .015)
            figure.update_xaxes(range=[max(0, minimum - marge), maximum + marge])
        # Le point de la première période fixe le prix de départ. S'il manque,
        # le prix observé pour la seconde période garde sa place dans le graphique.
        if valeurs[0] is not None:
            figure.add_vline(x=valeurs[0], line=dict(color=BLEU, width=1.3, dash="dot"), layer="below")
    else:
        figure.add_bar(
            **points, orientation="h", width=.50,
            marker=dict(color=couleurs, line=dict(color=SELECTION, width=[.8] + [2] * (len(lignes) - 1))),
            hovertemplate=("<b>%{customdata[0]}</b><br>%{customdata[6]}<extra></extra>"
                           if deux_mois_simples else
                           "<b>%{customdata[0]}</b><br>%{customdata[3]} ventes par mois"
                           "<br>%{customdata[4]} ventes sur la période"
                           "<br>Mois renseignés : %{customdata[5]}<extra></extra>"),
        )
        # La longueur des barres représente un effectif moyen. L'axe commence à
        # zéro. Le survol fournit également le total et le nombre de mois renseignés.
        maximum = max((valeur for valeur in valeurs if valeur is not None), default=0)
        figure.update_xaxes(range=[0, max(1, maximum * 1.06)])
        if deux_mois_simples and maximum < 4:
            # Avec zéro ou une seule vente, des graduations automatiques au
            # demi-entier s'arrondiraient au même libellé de ventes entières.
            figure.update_xaxes(tickmode="array", tickvals=list(range(int(maximum) + 1)))

    figure.update_xaxes(
        title_text="€/m²" if prix else ("Ventes" if deux_mois_simples else "Ventes par mois"), title_standoff=5,
        tickformat=",.0f" if deux_mois_simples and not prix else ",.2~f", nticks=4, showgrid=True, gridcolor=GRILLE,
        showticklabels=any(valeur is not None for valeur in valeurs),
    )
    figure.update_yaxes(
        type="linear", tickmode="array", tickvals=positions, ticktext=etiquettes,
        showgrid=False, range=[len(lignes) - .5, -.5], tickfont_size=10,
    )
    figure.update_layout(
        annotations=annotations, height=max(175, 55 + 53 * len(lignes)),
        margin=dict(l=94, r=85, t=10, b=42),
    )
    return figure
