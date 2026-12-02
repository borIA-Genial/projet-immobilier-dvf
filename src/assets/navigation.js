// Un lien comme /#comparaison-periodes désigne une section située en fin de page.
// Lors du premier chargement, le navigateur essaie d'y aller avant que Dash ait
// inséré les graphiques. Cette fonction rétablit le positionnement du lien direct
// quand le tableau de bord a acquis sa hauteur. Sans fragment, la page s'ouvre en haut.
(() => {
    if (!window.location.hash) return;

    function rejoindreSection() {
        const navigation = document.querySelector(".navigation-sections");
        if (!navigation) return false;

        // Seuls les liens présents dans la navigation correspondent à une section
        // du tableau de bord. Un fragment inconnu termine simplement l'observation.
        const lien = Array.from(navigation.querySelectorAll("a"))
            .find(ancre => ancre.hash === window.location.hash);
        const section = lien && document.getElementById(lien.hash.slice(1));
        if (!section) return true;

        // Les chiffres et les figures chargés par les callbacks donnent aux sections leur hauteur finale.
        if (!document.getElementById("compar-contexte")?.textContent ||
            !document.getElementById("lecture-calendrier")?.textContent) return false;
        const graphiques = document.querySelectorAll("main .graphique");
        if (Array.from(graphiques).some(graphique => !graphique.querySelector("svg.main-svg"))) return false;

        // Le prochain rendu du navigateur tient compte de la hauteur des graphiques :
        // la section visée se place au même endroit qu'avec le raccourci de navigation.
        requestAnimationFrame(() => section.scrollIntoView({block: "start"}));
        return true;
    }

    if (rejoindreSection()) return;
    // Dash ajoute ses éléments progressivement. L'observateur reçoit ces insertions
    // et se déconnecte dès que la section est prête : changer de filtre plus tard ne
    // provoquera aucun saut de page. Les clics suivants utilisent les liens HTML.
    const chargement = new MutationObserver(() => {
        if (rejoindreSection()) chargement.disconnect();
    });
    chargement.observe(document.documentElement, {childList: true, subtree: true});
})();
