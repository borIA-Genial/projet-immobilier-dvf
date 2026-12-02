USE projet_immobilier_dvf;

-- La fonction stockée sera utilisée deux fois dans la vue, pour les prix et les ventes.
-- On soustrait la valeur de départ à la valeur actuelle, puis on divise l’écart par
-- la valeur de départ. Le facteur 100 exprime le résultat en pourcentage.
-- Par exemple, passer de 100 à 120 ventes donne 100 × (120 − 100) / 100 = +20 %.
-- NULLIF remplace un dénominateur nul par NULL. Un taux impossible à calculer
-- reste ainsi une valeur manquante, distincte d’une variation mesurée de 0 %.
CREATE FUNCTION IF NOT EXISTS projet_immobilier_dvf.variation_pourcent(
    valeur_actuelle DECIMAL(18, 2),
    valeur_precedente DECIMAL(18, 2)
)
-- RETURNS fixe le format du résultat. DETERMINISTIC indique que les mêmes entrées
-- donnent la même réponse. NO SQL précise que cette fonction ne consulte aucune table.
RETURNS DECIMAL(24, 2)
DETERMINISTIC
NO SQL
SQL SECURITY INVOKER
-- La multiplication utilise un décimal exact et ROUND arrondit le taux final à deux décimales.
RETURN ROUND(
    100.0000000000 * (valeur_actuelle - valeur_precedente) / NULLIF(valeur_precedente, 0), 2
);

-- La vue fournit au pipeline Python une ligne par observation, avec les mesures
-- actuelles, les mesures du même mois un an plus tôt et les deux variations.
-- CREATE OR REPLACE permet de redéfinir la vue lors d’une nouvelle exécution.
-- SQL SECURITY INVOKER applique les droits du compte qui appelle la vue ou la fonction.
CREATE OR REPLACE SQL SECURITY INVOKER VIEW projet_immobilier_dvf.vue_marche_mensuel AS
SELECT
    actuel.code_departement,
    d.nom_departement,
    actuel.date_mois,
    actuel.prix_median_m2_appartement,
    actuel.nb_ventes_appartement,
    precedent.prix_median_m2_appartement AS prix_median_m2_an_precedent,
    precedent.nb_ventes_appartement AS nb_ventes_an_precedent,
    projet_immobilier_dvf.variation_pourcent(
        actuel.prix_median_m2_appartement, precedent.prix_median_m2_appartement
    ) AS variation_prix_annuelle_pct,
    projet_immobilier_dvf.variation_pourcent(
        actuel.nb_ventes_appartement, precedent.nb_ventes_appartement
    ) AS variation_ventes_annuelle_pct
-- Les alias 'actuel' et 'precedent' donnent deux rôles à la même table.
-- La première jointure fournit le nom du département. La seconde retrouve ses mesures
-- à la date exacte située un an auparavant. Avec LEFT JOIN, une observation actuelle
-- reste dans le résultat si son mois de comparaison manque : ses variations valent NULL.
FROM projet_immobilier_dvf.statistiques_mensuelles AS actuel
JOIN projet_immobilier_dvf.departements AS d
    ON d.code_departement = actuel.code_departement
LEFT JOIN projet_immobilier_dvf.statistiques_mensuelles AS precedent
    ON precedent.code_departement = actuel.code_departement
   AND precedent.date_mois = DATE_SUB(actuel.date_mois, INTERVAL 1 YEAR);
