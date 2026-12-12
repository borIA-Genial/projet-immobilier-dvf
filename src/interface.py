"""Structure de la page Dash : filtres, indicateurs, graphiques et comparaison finale.

Les composants décrivent ce que le navigateur affiche. Un identifiant relie chaque
zone de la page à une entrée ou à une sortie des callbacks de dashboard.py.
"""

from unicodedata import combining, normalize

from dash import dcc, html

from carte import CLASSES_PRIX, SANS_PRIX
from periodes import classe_variation

ZONES_CARTE = {
    "metropole": "France métropolitaine", "971": "Guadeloupe", "972": "Martinique",
    "973": "Guyane", "974": "La Réunion", "976": "Mayotte",
}


def option_filtre(libelle, valeur):
    """Permet de rechercher un libellé avec ou sans accents sans changer sa valeur."""
    # Dash recherche déjà dans le libellé affiché. On complète son index avec
    # une version sans accents. NFD sépare chaque lettre de son accent et
    # combining identifie les marques à ignorer. Le code de la base reste intact.
    # Ainsi « 69 », « Rhône » et « Rhone » désignent le même département.
    sans_accents = "".join(c for c in normalize("NFD", libelle) if not combining(c))
    return {"label": libelle, "value": valeur, "search": sans_accents}


def carte_des_prix():
    """Affiche les prix avec une échelle identique d'un mois et d'une région à l'autre."""
    legende = [
        html.Li([html.Span(className="pastille-carte", style={"backgroundColor": couleur}), texte])
        for _, couleur, texte in CLASSES_PRIX
    ]
    legende.append(html.Li([
        html.Span(className="pastille-carte", style={"backgroundColor": SANS_PRIX}), "Prix indisponible",
    ]))
    return html.Article([
        html.Div([
            html.Div([html.H3("Prix médian au m² par département"), html.P(id="lecture-carte")]),
            html.Div(filtre("zone-carte", "Territoire affiché", [
                option_filtre(nom, code) for code, nom in ZONES_CARTE.items()
            ], "metropole"), id="commandes-carte"),
        ], className="entete-carte"),
        dcc.Store(id="taille-carte"),
        # Dash donne une hauteur de 100 % au graphique responsive. Le cadre en
        # dessous du titre lui réserve sa propre hauteur, même au premier rendu.
        html.Div(dcc.Graph(id="carte-prix", className="graphique", responsive=True, config={
            "displayModeBar": True, "displaylogo": False, "scrollZoom": False,
            "modeBarButtons": [["zoomInMap", "zoomOutMap", "resetViewMap"]],
        }), id="cadre-carte"),
        html.Ul(legende, className="legende-carte", **{"aria-label": "Prix médian en euros par mètre carré"}),
        html.P("Le contour foncé indique le département sélectionné. Survolez un département pour lire son prix et ses ventes.",
               className="aide-carte"),
        html.P([html.A("Contours administratifs · data.gouv.fr",
                       href="https://www.data.gouv.fr/datasets/contours-administratifs"), " · ",
                html.A("ODbL", href="https://opendatacommons.org/licenses/odbl/1-0/")], className="source-carte"),
    ], className="carte-geographique")


def filtre(identifiant, libelle, options, valeur):
    """Associe un libellé et une liste déroulante grâce au même identifiant.

    Chaque option a un texte destiné au lecteur (par exemple « mars 2025 ») et une
    valeur pour Python (« 2025-03-01 »). Le callback peut donc retrouver les données
    de mars et trier les mois sans avoir à interpréter le nom du mois en français.
    """
    return html.Div(
        [
            html.Label(libelle, id=f"libelle-{identifiant}", htmlFor=identifiant),
            dcc.Dropdown(
                id=identifiant,
                options=options,
                value=valeur,
                clearable=False,
                searchable=True,
                className="select-dvf",
                labels={
                    "search": "Rechercher",
                    "clear_search": "Effacer la recherche",
                    "no_options_found": "Aucun résultat",
                },
            ),
        ],
        # Le bouton Dash annonce la valeur choisie. Le groupe qui l'entoure
        # fournit son intitulé au lecteur d'écran, même si deux mois sont égaux.
        className="filtre", role="group", **{"aria-labelledby": f"libelle-{identifiant}"},
    )


def indicateur(identifiant, libelle, id_detail=None):
    """Crée un couple intitulé/valeur que le callback remplit après le choix du mois."""
    contenu = [html.Dt(libelle), html.Dd("…", id=identifiant)]
    if id_detail:
        contenu.append(html.Dd(id=id_detail, className="detail-indicateur"))
    return html.Div(contenu, className="indicateur")


def tableau_periodes(lignes, plages=False):
    """Présente les valeurs exactes utilisées dans les deux graphiques.

    Un même intitulé sert d'en-tête de colonne sur ordinateur et de libellé à
    côté de la valeur sur mobile. Les deux présentations lisent la même donnée.
    """
    colonnes = [
        ("prix", "Prix médian au m² en fin de période" if plages else "Prix médian au m²"),
        ("ecart", "Écart de prix depuis le départ"),
        ("ventes", "Ventes sur la période" if plages else "Nombre de ventes"),
    ]
    if plages:
        colonnes.extend([("moyenne", "Ventes par mois"), ("couverture", "Mois renseignés")])
    entetes = [html.Th("Période" if plages else "Mois", scope="col")]
    entetes.extend(html.Th(titre, scope="col") for _, titre in colonnes)
    corps = []
    for repere, ligne in zip(("Départ", "Arrivée"), lignes):
        cellules = [html.Th(f"{repere} · {ligne['periode']}", scope="row")]
        # Le sens de l’écart se déduit des deux valeurs brutes. Le signe
        # dans le texte permet aussi de le lire en impression monochrome.
        classe = classe_variation(ligne["prix_valeur"], lignes[0]["prix_valeur"]) if repere == "Arrivée" else ""
        for cle, titre in colonnes:
            cellules.append(html.Td(ligne[cle], className=classe if cle == "ecart" else "",
                                    **{"data-libelle": titre}))
        corps.append(html.Tr(cellules))
    return html.Table([html.Thead(html.Tr(entetes)), html.Tbody(corps)], className="tableau-periodes",
                      **{"aria-label": "Comparaison des deux périodes"})


def comparateur(options_mois, periodes):
    """Compare deux mois, ou deux plages lorsque l'option correspondante est cochée.

    Les mêmes menus conservent leurs valeurs lors d'un changement de mode. Pour
    comparer des mois, seuls les deux menus de fin sont visibles et le callback
    utilise chaque date comme début et fin. En mode plages, les légendes des
    fieldsets identifient les deux groupes de champs, y compris au clavier.
    """
    groupes = []
    for code, complement, (debut, fin) in zip(("a", "b"), ("de départ", "d’arrivée"), periodes):
        libelle = [
            html.Span(f"Mois {complement}", className="libelle-mois"),
            html.Span("Fin", className="libelle-plages"),
        ]
        groupes.append(html.Fieldset([
            html.Legend(f"Période {complement}"),
            html.Div([
                filtre(f"compar-{code}-debut", "Début", options_mois, debut),
                filtre(f"compar-{code}-fin", libelle, options_mois, fin),
            ], className="compar-bornes"),
        ], className="compar-periode"))

    return html.Section(
        [
            html.Div([
                html.H2("Comparer des périodes", id="compar-titre"),
                html.P(id="compar-contexte", className="compar-contexte"),
            ], className="entete-section"),
            dcc.Checklist(
                id="compar-mode",
                options=[{"label": "Comparer des plages de dates", "value": "plages"}], value=[],
                className="option-plages", labelClassName="libelle-option-plages",
            ),
            html.Div(groupes, id="compar-commandes", className="compar-commandes mode-mois"),
            html.P(id="compar-message", role="status"),
            html.Div([
                carte_graphique("compar-prix", [
                    html.Span("Prix médian au m²", className="libelle-mois"),
                    html.Span("Prix médian au m² en fin de période", className="libelle-plages"),
                ], description="Chaque point indique le prix du dernier mois de sa période."),
                carte_graphique("compar-ventes", [
                    html.Span("Nombre de ventes", className="libelle-mois"),
                    html.Span("Ventes par mois en moyenne", className="libelle-plages"),
                ], description="La moyenne mensuelle permet de comparer des durées différentes."),
            ], className="grille-graphiques"),
            html.Details([
                html.Summary("Voir les chiffres"),
                html.Div(id="compar-tableau"),
            ], className="compar-details"),
        ],
        id="comparaison-periodes", className="comparateur", **{"aria-labelledby": "compar-titre"},
    )


def carte_graphique(identifiant, titre, id_lecture=None, description=None):
    # La sélection d'une case du calendrier persiste après un clic. Le survol est
    # temporaire : clear_on_unhover transmet sa fin au callback JavaScript, qui peut
    # alors remettre le cadre sur le mois sélectionné, sans interroger le serveur.
    entete = html.H3(titre)
    if id_lecture or description:
        attributs = {"id": id_lecture} if id_lecture else {}
        entete = html.Div([entete, html.P(description, className="lecture-graphique", **attributs)])
    return html.Article(
        [
            entete,
            dcc.Graph(
                id=identifiant,
                # La grille CSS réserve une ligne pour le dessin, y compris pour
                # les comparaisons. Dash ajuste la figure à cet espace après un
                # changement de largeur ou une rotation du téléphone.
                responsive=True,
                clear_on_unhover=identifiant == "calendrier",
                config={
                    "responsive": True,
                    "displayModeBar": False,
                    "scrollZoom": False,
                    "doubleClick": False,
                },
                className="graphique",
            ),
        ],
        className="carte-graphique",
    )


def section_graphiques(identifiant, titre, instruction, cartes):
    return html.Section(
        [
            html.Div([html.H2(titre), html.P(instruction)], className="entete-section"),
            html.Div(cartes, className="grille-graphiques"),
        ],
        id=identifiant, className="section-graphiques",
    )


def creer_layout(options_regions, options_departements, options_mois, departement_initial, mois_initial, periodes):
    """Construit les filtres et les emplacements mis à jour par les callbacks."""
    # Le curseur manipule des positions entières : la position 0 désigne le premier
    # mois disponible. Le callback convertit ces positions en vraies dates. Les
    # repères affichent seulement quelques années pour rester lisibles sur mobile.
    dernier = len(options_mois) - 1
    debut = options_mois[0]["label"]
    fin = options_mois[dernier]["label"]
    periode_complete = f"{debut} – {fin}"
    reperes = {0: options_mois[0]["value"][:4], dernier: options_mois[dernier]["value"][:4]}
    if dernier >= 24:
        milieu = dernier // 2
        reperes[milieu] = options_mois[milieu]["value"][:4]

    return html.Div(
        [
            dcc.Store(id="calendrier-selection"),
            html.Header(
                html.Div(
                    [
                        html.Div(
                            [
                                html.Span(className="marque-signe", **{"aria-hidden": "true"}),
                                html.Span("Observatoire DVF"),
                            ],
                            className="marque",
                        ),
                        html.Span(periode_complete, className="couverture"),
                    ],
                    className="conteneur barre-marque",
                ),
                className="bandeau",
            ),
            html.Main(
                [
                    html.Div(
                        [
                            html.H1("Marché des appartements"),
                            html.P("Comment le prix au m² et le nombre de ventes évoluent-ils dans votre département ?"),
                        ],
                        className="titre-page",
                    ),
                    html.Section(
                        [
                            filtre("region", "Région", options_regions, "toutes"),
                            filtre("departement", "Département", options_departements, departement_initial),
                            filtre("mois", "Mois de référence", options_mois, mois_initial),
                            html.Div(
                                [
                                    html.Span("Période de l’historique", className="libelle-filtre", id="libelle-periode"),
                                    html.Span(periode_complete, id="periode-libelle"),
                                    dcc.RangeSlider(
                                        id="periode",
                                        min=0,
                                        max=dernier,
                                        step=1,
                                        value=[0, dernier],
                                        marks=reperes,
                                        allowCross=False,
                                        allow_direct_input=False,
                                        updatemode="drag",
                                        className="curseur-periode",
                                    ),
                                ],
                                className="filtre filtre-periode", role="group",
                                **{"aria-labelledby": "libelle-periode"},
                            ),
                        ],
                        className="filtres",
                        **{"aria-label": "Filtres du marché immobilier"},
                    ),
                    html.Section(
                        [
                            html.H2(
                                html.Span([
                                    html.Span(id="contexte-departement"),
                                    " ",
                                    html.Span(id="contexte-mois"),
                                ], className="contexte-libelle"),
                                id="contexte",
                            ),
                            html.Dl(
                                [
                                    indicateur("kpi-prix", "Prix médian au m²", "kpi-prix-mensuel"),
                                    indicateur("kpi-prix-annuel", "Évolution du prix sur un an", "kpi-prix-reference"),
                                    indicateur("kpi-ventes", "Ventes d’appartements", "kpi-rang"),
                                    indicateur("kpi-variation", "Évolution des ventes sur un an", "kpi-ventes-reference"),
                                ],
                                className="indicateurs",
                            ),
                            html.P(id="statut", role="status"),
                        ],
                        className="synthese",
                        **{"aria-labelledby": "contexte"},
                    ),
                    html.Nav([
                        html.A("Évolution mensuelle", href="#evolution-mensuelle"),
                        html.A("Départements", href="#comparaison-departements"),
                        html.A("Calendrier et tendances", href="#calendrier-tendances"),
                        html.A("Comparer des périodes", href="#comparaison-periodes"),
                    ], className="navigation-sections", **{"aria-label": "Sections du tableau de bord"}),
                    section_graphiques(
                        "evolution-mensuelle", "Évolution mensuelle",
                        "Cliquez sur un mois pour le sélectionner.",
                        [
                            carte_graphique(
                                "prix", "Prix médian au m²",
                                description="La médiane partage les ventes du mois en deux moitiés selon leur prix au m².",
                            ),
                            carte_graphique(
                                "ventes", "Nombre de ventes",
                                description="Chaque barre représente les ventes d’appartements du mois dans le département.",
                            ),
                        ],
                    ),
                    section_graphiques(
                        "comparaison-departements", "Comparaison des départements",
                        "Cliquez sur un département pour explorer son marché.",
                        [
                            carte_des_prix(),
                            carte_graphique(
                                "nuage", "Évolution des prix et des ventes sur un an",
                                description="Un point par département comparable. Le losange situe votre sélection.",
                            ),
                            carte_graphique(
                                "classement", "Classement par nombre de ventes",
                                description="Les huit premiers du mois et le département sélectionné lorsqu’il est classé.",
                            ),
                        ],
                    ),
                    section_graphiques(
                        "calendrier-tendances", "Calendrier et tendances annuelles",
                        "Cliquez sur une barre ou une case pour sélectionner le mois.",
                        [
                            carte_graphique("divergences", "Départements où prix et ventes évoluent en sens opposés",
                                            "lecture-divergences"),
                            carte_graphique("calendrier", "Calendrier des ventes du département", "lecture-calendrier"),
                        ],
                    ),
                    comparateur(options_mois, periodes),
                ],
                className="conteneur",
            ),
            html.Footer(
                html.Div(
                    [
                        html.Span("Sources"),
                        html.A("Statistiques DVF", href="https://www.data.gouv.fr/datasets/statistiques-dvf"),
                        html.A("Découpage administratif", href="https://geo.api.gouv.fr/decoupage-administratif"),
                    ],
                    className="conteneur sources",
                )
            ),
        ],
        className="observatoire",
    )
