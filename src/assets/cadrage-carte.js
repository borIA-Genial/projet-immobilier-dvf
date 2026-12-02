// Le cadre a une hauteur CSS avant même que Plotly dessine la France. Mesurer
// ce cadre (et non le canevas créé par Plotly) évite une boucle de redimensionnement.
window.dash_clientside = window.dash_clientside || {};
window.dash_clientside.dvfCarte = {
    mesurerCadre: function (id) {
        const cadre = document.getElementById(id);
        const mesurer = () => [cadre.clientWidth, cadre.clientHeight];
        let derniereTaille = mesurer();
        let minuterie;
        const observateur = new ResizeObserver(() => {
            // Pendant la rotation du téléphone ou le déplacement d'un bord de
            // fenêtre, transmettre uniquement les dernières dimensions stabilisées.
            clearTimeout(minuterie);
            minuterie = setTimeout(() => {
                const taille = mesurer();
                if (taille[0] === derniereTaille[0] && taille[1] === derniereTaille[1]) return;
                derniereTaille = taille;
                window.dash_clientside.set_props("taille-carte", {data: taille});
            }, 100);
        });
        observateur.observe(cadre);
        return derniereTaille;
    }
};
