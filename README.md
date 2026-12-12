# Marché des appartements en France · Projet DVF

**De juillet 2021 à juin 2026, quel lien observe-t-on entre l’évolution du prix médian au m² des appartements et celle du nombre de ventes dans les départements couverts par DVF ?**

## Tableau de bord

La capture présente le tableau de bord complet en **Gironde, en mars 2025**. La carte des prix se trouve dans « Comparaison des départements », entre les graphiques d’évolution et le classement. Sur GitHub, la capture est fixe. Pour utiliser les filtres et cliquer sur la carte, il faut lancer Dash sur son ordinateur.

[Agrandir la capture complète](docs/dashboard.png) · [Lancer le tableau de bord interactif](#lancer-le-projet-sur-son-ordinateur)

![Tableau de bord complet en Gironde en mars 2025, avec les quatre indicateurs, l’évolution des prix et des ventes, la carte des prix par département et la comparaison des périodes.](https://raw.githubusercontent.com/borIA-Genial/projet-immobilier-dvf/01c6810c228b740715f6ea28c05f996ae20f2540/docs/dashboard.png)

## Ce que montrent les résultats

Ce projet de géomarketing aide un réseau d’agences à repérer les marchés où l’activité reprend et à situer un département par rapport à ses voisins. En Gironde, par exemple, les ventes ont augmenté de **22,47 %** entre mars 2024 et mars 2025, tandis que le prix médian au m² a baissé de **5,54 %**. Le classement situe alors la Gironde au 1er rang de Nouvelle-Aquitaine et au 16e rang des départements couverts, avec 665 ventes.

Sur les **4 654 couples département–mois** pour lesquels les deux variations annuelles sont calculables, les prix et les ventes évoluent dans le même sens dans 2 397 cas. Ils évoluent en sens opposés dans 2 158 cas. Dans les 99 autres, au moins un indicateur est stable. Chaque couple compte une fois, quel que soit le volume vendu. Ces résultats décrivent une relation qui varie selon les marchés et les dates. Ils ne permettent pas d’attribuer les décisions d’achat à une variation de prix.

## Lancer le projet sur son ordinateur

**Prérequis.** Un serveur MySQL 8.0.29 ou ultérieur, un client MySQL et Python 3.11 ou ultérieur. Les scripts SQL créent la base locale `projet_immobilier_dvf`. Le compte utilisé pour l’installation doit pouvoir créer cette base, ses tables, sa fonction et sa vue. La préparation des résultats en Python requiert aussi des droits d’écriture dans cette base. Le projet a été testé avec MySQL 8.0.46 sur Mac.

1. **Préparer Python.** Ouvrir un terminal dans le dossier `projet-immobilier-dvf`. Sur macOS ou Linux, exécuter les commandes suivantes.

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install -r requirements.txt
   cp -n .env.example .env
   ```

   Sous Windows PowerShell, créer l’environnement avec `py -m venv .venv`, puis l’activer avec `.\.venv\Scripts\Activate.ps1`. À la première installation, copier le modèle avec `Copy-Item .env.example .env`. La commande d’installation des dépendances est la même.

2. **Configurer la connexion.** Dans le fichier local `.env`, renseigner `MYSQL_USER` et `MYSQL_PASSWORD`. Par défaut, les scripts se connectent à `127.0.0.1`, sur le port `3306`, à la base `projet_immobilier_dvf`. Le modèle prévoit aussi un hôte, un port ou un socket Unix personnalisés. `.gitignore` exclut le mot de passe, l’environnement virtuel et le cache Python.

3. **Créer et remplir la base.** Démarrer MySQL. Ouvrir dans un client MySQL, par exemple la connexion MySQL de VS Code, et exécuter **chaque fichier entier**, dans cet ordre. Il n’y a aucun CSV supplémentaire à télécharger.

   | Ordre | Fichier à exécuter | Résultat attendu |
   |---|---|---|
   | 1 | [sql/schema.sql](sql/schema.sql) | La base et les trois tables du modèle sont créées. |
   | 2 | [sql/data.sql](sql/data.sql) | 97 départements, 60 mois et 5 818 observations mensuelles sont chargés. |
   | 3 | [sql/vues.sql](sql/vues.sql) | La fonction `variation_pourcent` et la vue `vue_marche_mensuel` préparent les données pour Python. |

4. **Préparer les résultats.** Dans le terminal du projet, lancer `python src/pipeline.py`. Le script lit la vue, appelle l’API géographique, ajoute les rangs de ventes et enregistre la table `resultats_marche_mensuel`. Cette étape nécessite Internet pour joindre l’API. Le résultat attendu est de 5 818 observations rattachées à 17 régions.

5. **Ouvrir le tableau de bord.** Lancer `python src/dashboard.py`, puis ouvrir [le tableau de bord local](http://127.0.0.1:8050/). Laisser le terminal ouvert pendant la consultation. Pour arrêter Dash, utiliser **Ctrl+C**. Aux lancements suivants, si les données sont déjà préparées, il suffit de démarrer MySQL, d’activer l’environnement Python et de relancer Dash. Après une actualisation des données, relancer le pipeline puis Dash.

Le fichier [sql/analyses.sql](sql/analyses.sql) s’exécute aussi dans le client MySQL. Il contient les cinq questions métier et leurs réponses sous forme de requêtes. Il est indépendant du lancement de l’application.

## Lire le tableau de bord

Le tableau de bord s’ouvre sur **Gironde · mars 2025**. Les quatre indicateurs du bandeau décrivent le département et le mois sélectionnés.

Les filtres acceptent les recherches avec ou sans accents. Par exemple, « Rhône », « Rhone » et « 69 » permettent de retrouver le même département. Les libellés de la carte locale fournissent l’orthographe accentuée des départements à partir de leur code INSEE.

| Indicateur | Valeur en mars 2025 | Repère pour l’interpréter |
|---|---:|---|
| Prix médian au m² | 3 477 €/m² | En février 2025, il était de 3 509 €/m². La baisse sur un mois est donc de 32 €/m² (−0,91 %). |
| Variation annuelle du prix | −5,54 % | Le même mois un an plus tôt, en mars 2024, le prix médian était de 3 681 €/m². |
| Ventes du mois | 665 | La Gironde est 16ᵉ sur 97 départements renseignés. Choisir la Nouvelle-Aquitaine affiche son rang régional. |
| Variation annuelle des ventes | +22,47 % | En mars 2024, le département comptait 543 ventes. |

En Gironde, les appartements vendus en mars 2025 affichaient donc un prix médian au m² plus bas qu’un an auparavant, et davantage de ventes ont été enregistrées. Ces deux observations décrivent le marché. Il faudrait d’autres informations pour attribuer la hausse du nombre de ventes à la baisse du prix. Les variations chiffrées portent un signe et une couleur. Une baisse apparaît en rouge, une hausse en vert et une valeur stable en bleu. Le prix, le volume et les sélections utilisent des nuances de bleu. Les repères mensuels et annuels utilisent les mois civils correspondants, même si ces mois se situent avant le début de la plage affichée. Un tiret indique qu’une valeur ou sa référence manque.

| Section | Comment l’utiliser |
|---|---|
| Évolution mensuelle | La courbe donne le prix médian et les barres donnent le nombre de ventes. Le survol indique la valeur du mois et sa variation annuelle. Cliquer sur un mois actualise les indicateurs. Les poignées du curseur délimitent l’historique. |
| Comparaison des départements | La carte colore chaque département selon son prix médian au m² pour le mois choisi. Survoler un département affiche son prix et son nombre de ventes. Un clic sur un département couvert par DVF le sélectionne aussi dans les autres graphiques. Le menu « Territoire affiché » permet d’explorer la métropole et les cinq départements d’outre-mer. Choisir une région dans les filtres généraux cadre directement la carte sur cette région. Le nuage de points compare les variations annuelles de prix et de ventes. Le classement situe le département parmi les marchés les plus actifs. |
| Calendrier et tendances annuelles | Les barres empilées mesurent, chaque mois, la part des départements comparables dont les prix et les ventes ont évolué en sens opposés. Le calendrier permet de repérer la saisonnalité des ventes d’un département. Survoler une case déplace le cadre et cliquer sélectionne le mois. |
| Comparer des périodes | Tout en bas, choisir un **mois de départ** et un **mois d’arrivée** pour comparer les prix et les ventes du même département. Les deux graphiques affichent les dates choisies. L’écart se calcule en soustrayant la valeur de départ à la valeur d’arrivée. |

### Exemple de comparaison directe

À l’ouverture, la comparaison porte sur **mars 2024 et mars 2025**. En Gironde, cela donne 543 et 665 ventes, soit **122 ventes de plus**. Il suffit de changer l’un des deux mois pour actualiser les graphiques.

Pour comparer deux trimestres, cocher **« Comparer des plages de dates »**. Choisir **janvier à mars 2024** dans « Période de départ », puis **janvier à mars 2025** dans « Période d’arrivée ». Les dates choisies peuvent porter sur les cinq ans, indépendamment du curseur des historiques. Elles restent en place quand on change de département ou de mois en haut de page.

| Indicateur | Janvier à mars 2024 | Janvier à mars 2025 |
|---|---:|---:|
| Prix médian au m² du dernier mois (mars) | 3 681 €/m² | 3 477 €/m² |
| Ventes par mois en moyenne | 524,67 | 647,33 |
| Total des ventes sur les trois mois | 1 574 | 1 942 |

Le premier graphique compare **le prix de mars** dans les deux années, soit une baisse de 204 €/m² (−5,54 %). Le second compare le **rythme des ventes** sur toute la période. Dans cet exemple, cela représente **122,67 ventes de plus par mois** en moyenne, écart calculé avant l’arrondi de chaque moyenne. Une moyenne mensuelle permet de comparer des durées différentes. Le volet **Voir les chiffres** indique aussi les totaux et le nombre de mois disponibles.

## Données, modèle et limites

Les prix et volumes proviennent du fichier public **Statistiques mensuelles DVF** de data.gouv.fr, mis à jour le 21 octobre 2026 et diffusé sous Licence Ouverte 2.0. Le fichier SQL livre un extrait reproductible pour les appartements à l’échelle départementale. Une ligne correspond à **un département et un mois**. [Fichier mensuel et licence](https://www.data.gouv.fr/datasets/statistiques-dvf?resource_id=03fba98d-885b-43c0-8986-d299cabc29da)

**Carte des prix.** Les [contours livrés avec le projet](data/contours-departements-2026.geojson) proviennent du jeu « Contours administratifs » de data.gouv.fr, millésime 2026, simplifié à 1 000 m (licence ODbL). Ce fichier fournit les formes des territoires. Dash les associe aux mesures DVF du mois par code départemental et les affiche sur un fond local. Les cinq classes de prix gardent les mêmes seuils dans le temps. Le gris indique un prix indisponible et le contour foncé identifie la sélection. Le chargement de la carte, le zoom et les clics fonctionnent sans clé et sans appel à un service cartographique externe. L’API Découpage administratif intervient lors de la préparation des régions par le pipeline. [Source des contours](https://www.data.gouv.fr/datasets/contours-administratifs) · [Licence ODbL](https://opendatacommons.org/licenses/odbl/1-0/)

![Schéma des trois tables. Les statistiques mensuelles relient les départements aux mois par deux clés étrangères.](docs/schema.png)

| Table ou vue | Contenu et choix de modélisation |
|---|---|
| `departements` | 97 codes et noms. Le code est du texte pour conserver le zéro de `01` et les lettres de `2A` ou `2B`. |
| `mois` | 60 dates, chacune représentée par le premier jour du mois, ainsi que l’année et le numéro du mois. |
| `statistiques_mensuelles` | Table de liaison entre départements et mois. Chaque département peut apparaître pendant plusieurs mois et chaque mois concerne plusieurs départements. Les deux clés étrangères garantissent que les références existent. La clé primaire composée garantit une seule ligne par couple. |
| `vue_marche_mensuel` | Associe à chaque observation les valeurs du même mois un an plus tôt et les deux variations annuelles. Les premières comparaisons sont possibles en juillet 2022. |
| `resultats_marche_mensuel` | Table produite par Python et lue par Dash. Elle ajoute aux mesures et variations les informations régionales et les rangs national et régional des ventes. |

Le [modèle DBML](docs/schema.dbml) décrit les tables et leurs relations. [Voir le schéma sur dbdiagram.io](https://dbdiagram.io/embed#c=pako%3AeJyNkkFrg0AQhe%2F%2BijkakGLSW0BBSEsvTSB4CSHoxp2SJetqdQ0pJf%2B9o8a60TT0pvPevud8bsj2EoFjzgqNKSpdwrcFkGQcI2MKJ1YkB1bYzxPY5kcHVKZBVVLuyKyy9K536rrk7p0XywqbujQTbQ1nGqPmrX4aJzOlEKFMmZSCgrc3rVWKRdae1kJ9DQz1EgdMjm0RQLwINqvX99UyfLN%2FayfgwRSC5eLa5MHmJVibeq2ZTR4MI2KKv%2FS7lZppUWrxWWEZEY6yQinxH1TN3YZcTC0vxJmCuWAqSmcRy%2Fs4jokgVgTemVFis%2F8c4gcnfA%2FcuKG5j040oG825RumDnSB983XLAoTiuMZO%2FL2cG0HDMD0z3cdwTV%2BzP8C%2BDSC599c25H%2BOK0n7DfXsR9YP0wmEnY%3D).

**Couverture.** La Moselle, le Bas-Rhin, le Haut-Rhin et Mayotte sont absents de l’extrait. La Haute-Marne manque en mai et juin 2026. Pour une période incomplète, le comparateur indique les mois renseignés et affiche le volume total et la moyenne uniquement si tous les mois sont présents. Un mois absent est distinct d’un mois qui compte zéro vente.

**Interprétation du prix.** Le prix médian est la valeur centrale des prix au m² des appartements vendus dans le mois. Les données mensuelles agrégées ne permettent pas de reconstituer la médiane de toutes les ventes d’un trimestre. La méthode du producteur retient les ventes, y compris en l’état futur d’achèvement, et les adjudications portant sur un seul bien hors dépendances. Elle écarte les mutations au prix au m² incalculable ou supérieur à 100 000 €. La taille et la localisation des biens vendus peuvent aussi changer entre deux mois. [Méthode du producteur](https://www.data.gouv.fr/datasets/statistiques-dvf)

## Comment suivre une donnée dans le code

Pour retrouver les **665 ventes de la Gironde en mars 2025**, suivre cette valeur depuis la base jusqu’à l’écran.

| Fichier | Ce qu’il faut y repérer |
|---|---|
| [sql/data.sql](sql/data.sql) | Le couple département `33`, mois `2025-03-01`, porte le prix de 3 477 €/m² et les 665 ventes. |
| [sql/vues.sql](sql/vues.sql) | La jointure retrouve les 543 ventes de mars 2024. La fonction stockée calcule `(665 − 543) / 543 × 100`, soit +22,47 %. Une référence nulle ou absente donne une variation SQL `NULL`. |
| [src/config.py](src/config.py) | Les deux scripts Python utilisent la même fonction de connexion à MySQL. Les identifiants sont lus dans le fichier local `.env`. |
| [src/pipeline.py](src/pipeline.py) | `read_sql` lit la vue. L’API publique Découpage administratif fournit la région par code départemental. La jointure pandas rattache la Gironde à la Nouvelle-Aquitaine. Le classement identifie les marchés les plus actifs pour le réseau d’agences. À volume égal, deux départements partagent le même rang. [Réponse de l’API utilisée](https://geo.api.gouv.fr/departements?fields=code,region) |
| [src/dashboard.py](src/dashboard.py) | Dash lit la table de résultats au démarrage. Un *callback* est une fonction qui se déclenche quand une sélection change. Il retrouve la ligne du département et du mois, puis actualise les indicateurs et les graphiques concernés. |
| [src/carte.py](src/carte.py) | Associe les prix du mois aux contours locaux par code départemental. Le code est conservé comme texte pour reconnaître l’Ain (`01`), la Corse (`2A`, `2B`) et les départements d’outre-mer. |
| [src/periodes.py](src/periodes.py) | Les calculs distinguent le mois civil précédent, le dernier mois de chaque période et le volume sur l’intervalle entier. |
| [src/graphiques.py](src/graphiques.py) et [src/interface.py](src/interface.py) | Le premier fichier transforme les valeurs en figures Plotly. Le second place à l’écran les filtres, les indicateurs et les graphiques. |

La préparation écrit les résultats avec `to_sql(..., if_exists="replace")` dans une table intermédiaire. Elle vérifie la clé et le nombre de lignes, puis MySQL renomme la table en une seule opération. Une seconde exécution remplace la version publiée sans accumuler de doublons. Les interactions dans Dash réutilisent les résultats en mémoire.

## Les cinq questions métier en SQL

| Question | Résultat dans les données DVF |
|---|---|
| 1. Comment les prix et les ventes ont-ils évolué en Gironde entre mars 2024 et mars 2025 ? | Le prix médian des appartements est passé de 3 681 à 3 477 €/m² (−5,54 %). Les ventes sont passées de 543 à 665 (+22,47 %). |
| 2. Dans combien de départements les prix ont-ils baissé alors que les ventes augmentaient entre mars 2024 et mars 2025 ? | Dans 29 départements sur 97 (29,9 %), le prix médian a baissé et les ventes ont augmenté. |
| 3. Quels départements ont enregistré le plus de ventes d’appartements sur cinq ans ? | Paris (150 726), les Alpes-Maritimes (107 173), les Bouches-du-Rhône (91 538), les Hauts-de-Seine (89 409) et le Rhône (88 216) arrivent en tête. |
| 4. Comment les ventes ont-elles évolué d’une période de douze mois à la suivante ? | De juillet à juin, les totaux successifs sont de 483 014 ventes en 2021–2022, 429 603 en 2022–2023, 330 655 en 2023–2024, 353 622 en 2024–2025 et 362 659 en 2025–2026. |
| 5. Dans quels départements le prix médian et les ventes ont-ils le plus souvent évolué en sens opposés sur un an ? | Sur 48 mois comparables, l’Yonne arrive en tête (33 mois), suivie du Pas-de-Calais et de la Guadeloupe (32 chacun), des Alpes-de-Haute-Provence (31) et des Côtes-d’Armor (30). |

**Pourquoi le graphique indique-t-il 33 départements alors que la question 2 en compte 29 ?** En mars 2025, sur les 97 départements comparables, 29 cumulent une baisse des prix et une hausse des ventes. Dans 4 autres, les prix augmentent et les ventes baissent. Les deux couleurs de la barre représentent ces deux situations, soit 33 départements au total.

Les questions 3 à 5 comparent des départements sur une durée commune. Pour les questions 3 et 4, cela représente 96 départements renseignés sur 60 mois. La question 5 exige 48 comparaisons annuelles exploitables.

Pour expliquer une requête à l’oral, commencer par **ce qu’une ligne du résultat représente**. Dans la question 3, par exemple, une ligne représente un département. `WHERE` retient les dates, `GROUP BY` regroupe ses mois, `HAVING COUNT(*) = 60` garde les historiques complets et `ORDER BY … LIMIT 5` renvoie les cinq plus gros volumes. Les commentaires des cinq requêtes détaillent leur raisonnement. [sql/analyses.sql](sql/analyses.sql)

## Vérifier son installation

Après le pipeline, exécuter cette requête dans MySQL. Elle doit renvoyer **5 818 observations, 97 départements, 60 mois et 17 régions**.

```sql
SELECT COUNT(*) AS observations,
       COUNT(DISTINCT code_departement) AS departements,
       COUNT(DISTINCT date_mois) AS mois,
       COUNT(DISTINCT code_region) AS regions
FROM projet_immobilier_dvf.resultats_marche_mensuel;
```

Dans Dash, choisir ensuite la Gironde en mars 2025 et retrouver les 665 ventes. Dans le comparateur, reprendre les deux trimestres de l’exemple ci-dessus. Pour vérifier le traitement des données manquantes, choisir la Haute-Marne et la période d’avril à juin 2026. Le détail doit signaler **1 mois renseigné sur 3**.

Sur la carte, la Gironde passe de **3 477 €/m² en mars 2025** à **3 636 €/m² en avril**, ce qui franchit le seuil de couleur de 3 500 €/m². Le prix de la Haute-Marne est indisponible en juin 2026. Les tests de la carte vérifient les 101 contours servis en local, les sélections autorisées, les prix mensuels et la distinction entre zéro vente et un prix inconnu.

Les tests automatisés couvrent le classement, les erreurs de l’API, les filtres, les indicateurs, la carte et les deux graphiques du comparateur. Ils vérifient aussi les prix de fin de période, les moyennes sur des durées différentes, les dates inversées et la distinction entre mois absent et zéro vente. Ils utilisent des données d’exemple et fonctionnent sans connexion à MySQL ni à l’API. Depuis la racine du projet, avec l’environnement Python activé, exécuter la commande suivante.

```bash
python -m unittest discover -s tests -v
```

Le 12 décembre 2026, les **29 tests automatisés** ont réussi. Un contrôle séparé a permis d’exécuter les scripts d’installation et les cinq requêtes métier dans une base MySQL de test. Deux exécutions du pipeline avec l’API géographique ont produit les mêmes 5 818 lignes sur 13 colonnes, sans doublons. Les prix et les volumes transmis à la carte concordent avec les observations de la base sur les 60 mois.

Dans le navigateur, le tableau de bord affiche quatre indicateurs et neuf graphiques, carte comprise. Le redimensionnement a été vérifié sur sept largeurs de 320 à 1 600 pixels. En mars 2025, le filtre « Nouvelle-Aquitaine » fait passer le rang de la Gironde de 16ᵉ sur 97 à 1ᵉʳ sur 12. Le clic sur un département de la carte change la sélection et conserve le mois. Le comparateur retrouve les totaux de 1 574 et 1 942 ventes pour les deux trimestres de l’exemple. La sélection de la Haute-Marne en juin 2026 signale l’absence d’observation.
