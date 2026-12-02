// Dash appelle cette fonction côté navigateur avec deux entrées : la dernière figure
// calculée en Python et le point survolé dans Plotly. Un simple passage de souris
// peut produire beaucoup d'événements. Déplacer le cadre ici évite un aller-retour
// vers Python pour chacun d'eux. Le clic, lui, sélectionne le mois dans dashboard.py.
window.dash_clientside = window.dash_clientside || {};
window.dash_clientside.dvf = {
    cadreCalendrier: function (figure, survol) {
        if (!figure) return window.dash_clientside.no_update;
        const point = survol?.points?.[0];
        const contours = figure.layout.shapes;
        // À la sortie de la souris, hoverData est vide. Lorsqu'un filtre change,
        // c'est la figure de base qui déclenche le callback. Dans les deux cas, on
        // repart du cadre du mois sélectionné, même si le dernier survol est connu.
        if (!contours?.length || !point || window.dash_clientside.callback_context.triggered_id !== "calendrier") {
            return figure;
        }

        // Plotly fournit x = numéro du mois et y = année, alors que la matrice se
        // parcourt par indices de ligne et de colonne. customdata contient la date
        // ISO des cases de la plage choisie. Les autres cases restent inactives.
        const grille = figure.data[0];
        const colonne = grille.x.indexOf(point.x);
        const ligne = grille.y.indexOf(point.y);
        if (!grille.customdata?.[ligne]?.[colonne]?.[0]) return figure;

        // Les deux traits (bleu et blanc) suivent le même mois, quelle que soit
        // la teinte de la case. On copie chaque contour : la figure d'origine
        // garde ainsi ses coordonnées pour le retour au mois sélectionné.
        const contoursSurvoles = contours.map((contour) => {
            const demiLargeur = (contour.x1 - contour.x0) / 2;
            const demiHauteur = (contour.y1 - contour.y0) / 2;
            return {
                ...contour,
                x0: point.x - demiLargeur, x1: point.x + demiLargeur,
                y0: point.y - demiHauteur, y1: point.y + demiHauteur
            };
        });
        return {...figure, layout: {...figure.layout, shapes: contoursSurvoles}};
    }
};
