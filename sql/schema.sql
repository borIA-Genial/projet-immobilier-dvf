-- À exécuter en premier dans MySQL. CREATE DATABASE crée la base si elle manque.
-- USE sélectionne ensuite la base dans laquelle les trois tables seront créées.
-- utf8mb4 permet de conserver les caractères accentués des noms géographiques.
CREATE DATABASE IF NOT EXISTS projet_immobilier_dvf CHARACTER SET utf8mb4;
USE projet_immobilier_dvf;

-- Une ligne identifie un département. Sa clé primaire est son code officiel.
-- VARCHAR conserve les zéros initiaux de '01' et les lettres de '2A' et '2B'.
-- NOT NULL oblige à fournir le code et le nom lors de chaque insertion.
CREATE TABLE IF NOT EXISTS departements (
    code_departement VARCHAR(3) NOT NULL,
    nom_departement VARCHAR(100) NOT NULL,
    PRIMARY KEY (code_departement)
) ENGINE = InnoDB;

-- Une ligne identifie un mois civil. Par convention, le 1er mars 2025 désigne
-- tout le mois de mars. La contrainte CHECK impose le premier jour et vérifie
-- que les deux colonnes pratiques pour les regroupements correspondent à la date.
CREATE TABLE IF NOT EXISTS mois (
    date_mois DATE NOT NULL,
    annee SMALLINT NOT NULL,
    numero_mois TINYINT NOT NULL,
    PRIMARY KEY (date_mois),
    CONSTRAINT ck_mois_calendrier CHECK (
        DAYOFMONTH(date_mois) = 1
        AND annee = YEAR(date_mois)
        AND numero_mois = MONTH(date_mois)
    )
) ENGINE = InnoDB;

-- Cette table de liaison porte les deux mesures. Un département est observé
-- pendant plusieurs mois et chaque mois contient plusieurs départements.
-- La clé primaire composée rend unique chaque couple (département, mois).
-- Par exemple, toutes les ventes de la Gironde en mars 2025 forment une seule ligne.
CREATE TABLE IF NOT EXISTS statistiques_mensuelles (
    code_departement VARCHAR(3) NOT NULL,
    date_mois DATE NOT NULL,
    -- DECIMAL conserve un prix au m² avec deux décimales. Le prix peut être NULL
    -- quand le producteur ne fournit pas de médiane. Le volume est un nombre entier.
    prix_median_m2_appartement DECIMAL(10,2),
    nb_ventes_appartement INT NOT NULL,
    PRIMARY KEY (code_departement, date_mois),
    -- Les deux clés étrangères exigent un département et un mois déjà enregistrés.
    -- Les contraintes CHECK rejettent les prix ou les nombres de ventes négatifs.
    CONSTRAINT fk_stats_departement FOREIGN KEY (code_departement)
        REFERENCES departements (code_departement),
    CONSTRAINT fk_stats_mois FOREIGN KEY (date_mois)
        REFERENCES mois (date_mois),
    CONSTRAINT ck_stats_prix CHECK (prix_median_m2_appartement >= 0),
    CONSTRAINT ck_stats_ventes CHECK (nb_ventes_appartement >= 0)
) ENGINE = InnoDB;
