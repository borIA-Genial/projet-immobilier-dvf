-- Ces cinq requêtes peuvent être exécutées séparément après schema.sql et data.sql.
-- Les noms de tables commencent par le nom de la base pour indiquer à MySQL où les lire.

-- 1. En Gironde, comment le prix médian au m² et le nombre de ventes d’appartements
-- ont-ils évolué entre mars 2024 et mars 2025 ?
SELECT
    -- Une ligne est déjà la synthèse d’un département pour un mois. Sélectionner les deux
    -- dates suffit pour lire les niveaux de départ et d’arrivée. La date de mars est
    -- enregistrée au premier du mois selon la convention de la table 'mois'.
    date_mois,
    prix_median_m2_appartement,
    nb_ventes_appartement
FROM projet_immobilier_dvf.statistiques_mensuelles
WHERE code_departement = '33'
  AND date_mois IN ('2024-03-01', '2025-03-01')
-- Le tri chronologique présente d’abord mars 2024. La différence se lit de la première
-- ligne vers la seconde : 3 681 à 3 477 €/m² (−204), et 543 à 665 ventes (+122).
ORDER BY date_mois;

-- 2. Entre mars 2024 et mars 2025, dans combien de départements le prix médian
-- au m² des appartements a-t-il baissé alors que le nombre de ventes a augmenté ?
SELECT
    -- La jointure produit une paire par département présent aux deux dates. COUNT(*)
    -- compte toutes les paires dont le prix est renseigné dans les deux observations.
    -- CASE renvoie 1 quand les deux conditions sont vraies, sinon NULL. COUNT(expression)
    -- ignore ces NULL : on obtient 29 départements sur 97 comparables en mars.
    COUNT(*) AS departements_comparables,
    COUNT(CASE WHEN actuel.prix_median_m2_appartement < precedent.prix_median_m2_appartement
                    AND actuel.nb_ventes_appartement > precedent.nb_ventes_appartement
               THEN 1 END) AS departements_prix_en_baisse_et_ventes_en_hausse
FROM projet_immobilier_dvf.statistiques_mensuelles AS actuel
JOIN projet_immobilier_dvf.statistiques_mensuelles AS precedent
    ON precedent.code_departement = actuel.code_departement
WHERE actuel.date_mois = '2025-03-01'
  AND precedent.date_mois = '2024-03-01'
  AND actuel.prix_median_m2_appartement IS NOT NULL
  AND precedent.prix_median_m2_appartement IS NOT NULL;

-- 3. Parmi les départements renseignés pendant les 60 mois, quels sont les cinq
-- qui ont enregistré le plus de ventes d’appartements de juillet 2021 à juin 2026 ?
SELECT
    d.code_departement,
    d.nom_departement,
    -- SUM additionne les volumes mensuels. Les trois tables ont des rôles distincts :
    -- s fournit les ventes, d le nom du département et m le mois utilisé pour le filtre.
    SUM(s.nb_ventes_appartement) AS total_ventes
FROM projet_immobilier_dvf.statistiques_mensuelles AS s
JOIN projet_immobilier_dvf.departements AS d ON d.code_departement = s.code_departement
JOIN projet_immobilier_dvf.mois AS m ON m.date_mois = s.date_mois
WHERE m.date_mois BETWEEN '2021-07-01' AND '2026-06-01'
-- WHERE choisit les lignes avant le regroupement. GROUP BY réunit celles d’un
-- département. HAVING filtre ces groupes après le comptage. Grâce à la clé composée,
-- 60 lignes sur cette fenêtre signifient 60 mois distincts de ventes observées.
GROUP BY d.code_departement, d.nom_departement
HAVING COUNT(*) = 60
-- On trie le total du plus grand au plus petit. À égalité, le code départage les
-- départements. LIMIT garde les cinq premiers du classement, dont Paris en tête.
ORDER BY total_ventes DESC, d.code_departement
LIMIT 5;

-- 4. Comment le nombre de ventes d’appartements a-t-il évolué sur les cinq
-- périodes de juillet à juin, en suivant les mêmes départements chaque année ?
WITH departements_complets AS (
    -- WITH nomme un résultat intermédiaire (CTE), valable uniquement pour cette requête.
    -- On y retient les 96 départements présents pendant les 60 mois. Les totaux annuels
    -- porteront ainsi sur le même territoire, malgré deux mois manquants en Haute-Marne.
    SELECT code_departement
    FROM projet_immobilier_dvf.statistiques_mensuelles
    WHERE date_mois BETWEEN '2021-07-01' AND '2026-06-01'
    GROUP BY code_departement
    HAVING COUNT(*) = 60
)
SELECT
    -- Une période commence en juillet. Décembre 2024 et janvier 2025 se rangent tous
    -- deux dans la période '2024', qui se termine en juin 2025. COUNT(DISTINCT ...)
    -- compte chaque département une seule fois, même s’il contribue douze mois.
    CASE WHEN m.numero_mois >= 7 THEN m.annee ELSE m.annee - 1 END AS annee_debut_juillet,
    COUNT(DISTINCT s.code_departement) AS nombre_departements,
    SUM(s.nb_ventes_appartement) AS total_ventes
FROM projet_immobilier_dvf.statistiques_mensuelles AS s
JOIN departements_complets AS d ON d.code_departement = s.code_departement
JOIN projet_immobilier_dvf.mois AS m ON m.date_mois = s.date_mois
WHERE m.date_mois BETWEEN '2021-07-01' AND '2026-06-01'
GROUP BY annee_debut_juillet
ORDER BY annee_debut_juillet;

-- 5. Dans quels cinq départements le prix médian au m² et le nombre de ventes
-- ont-ils le plus souvent évolué en sens opposés par rapport au même mois un an plus tôt ?
WITH comparaisons_annuelles AS (
    -- Pour chaque département et chaque mois courant, DATE_SUB retrouve le même mois
    -- un an plus tôt. Une différence positive signifie une hausse, une différence
    -- négative une baisse. Le signe suffit pour répondre à la question.
    SELECT
        actuel.code_departement,
        actuel.prix_median_m2_appartement - precedent.prix_median_m2_appartement AS ecart_prix,
        actuel.nb_ventes_appartement - precedent.nb_ventes_appartement AS ecart_ventes
    FROM projet_immobilier_dvf.statistiques_mensuelles AS actuel
    JOIN projet_immobilier_dvf.statistiques_mensuelles AS precedent
        ON precedent.code_departement = actuel.code_departement
       AND precedent.date_mois = DATE_SUB(actuel.date_mois, INTERVAL 1 YEAR)
    WHERE actuel.date_mois BETWEEN '2022-07-01' AND '2026-06-01'
      AND actuel.prix_median_m2_appartement IS NOT NULL
      AND precedent.prix_median_m2_appartement IS NOT NULL
)
SELECT
    d.code_departement,
    d.nom_departement,
    -- COUNT(*) donne le nombre de comparaisons annuelles disponibles. Le second
    -- COUNT compte les mois où un indicateur monte pendant que l’autre baisse.
    -- Si l’un des écarts est nul, le mois reste comparable sans entrer dans ce compte.
    COUNT(*) AS mois_comparables,
    COUNT(CASE WHEN (c.ecart_prix < 0 AND c.ecart_ventes > 0)
                 OR (c.ecart_prix > 0 AND c.ecart_ventes < 0)
               THEN 1 END) AS mois_en_sens_opposes
FROM comparaisons_annuelles AS c
JOIN projet_immobilier_dvf.departements AS d ON d.code_departement = c.code_departement
GROUP BY d.code_departement, d.nom_departement
-- Les douze premiers mois fournissent les références de l’année suivante. De juillet
-- 2022 à juin 2026, il reste 48 comparaisons possibles. On exige les 48 pour donner
-- à chaque département le même nombre d’occasions, puis on trie le nombre obtenu.
-- L’Yonne arrive ici en tête avec 33 mois sur 48. Le code départage les ex æquo.
HAVING COUNT(*) = 48
ORDER BY mois_en_sens_opposes DESC, d.code_departement
LIMIT 5;
