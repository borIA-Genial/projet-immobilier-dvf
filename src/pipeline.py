"""De la vue SQL à la table publiée : enrichissement géographique et classement des ventes."""

import pandas as pd
import requests
from sqlalchemy import Date, Integer, Numeric, String, inspect, text
from sqlalchemy.engine import Connection

from config import creer_moteur


def lire_marche_mensuel(connexion: Connection) -> pd.DataFrame:
    """Lit les observations et les variations annuelles préparées par MySQL."""
    # Une ligne représente un département pour un mois. La vue a déjà rapproché
    # ce mois du même mois un an plus tôt et calculé les deux variations annuelles.
    # On les sélectionne ici telles quelles pour que SQL et Dash partagent les mêmes chiffres.
    requete = text("""
        SELECT code_departement, nom_departement, date_mois,
               prix_median_m2_appartement, nb_ventes_appartement,
               prix_median_m2_an_precedent, nb_ventes_an_precedent,
               variation_prix_annuelle_pct, variation_ventes_annuelle_pct
        FROM vue_marche_mensuel
        ORDER BY code_departement, date_mois
    """)
    # read_sql transforme le résultat en DataFrame, un tableau pandas. On garde le
    # code département en texte (« 01 », « 2A »), la date comme date et les ventes
    # passées en entier nullable. Les premiers mois n'ont pas d'historique annuel.
    return pd.read_sql(
        requete,
        connexion,
        parse_dates=["date_mois"],
        dtype={"code_departement": "string", "nb_ventes_an_precedent": "Int64"},
    )


def enrichir_regions(marche: pd.DataFrame) -> pd.DataFrame:
    """Ajoute à chaque observation DVF le code et le nom de sa région."""
    # L'API nationale fournit un référentiel avec une entrée par département.
    # fields limite la réponse aux informations utiles. Un seul appel suffit pour
    # rattacher toutes les observations de ventes à leur région, sur les cinq ans.
    reponse = requests.get(
        "https://geo.api.gouv.fr/departements",
        params={"fields": "code,region"},
        timeout=10,
    )
    # Une réponse HTTP en erreur interrompt le traitement avant publication.
    # Dans le JSON reçu, « region » contient un objet avec son code et son nom.
    # json_normalize transforme cet objet en colonnes « region.code » et « region.nom ».
    reponse.raise_for_status()
    regions = pd.json_normalize(reponse.json()).rename(
        columns={
            "code": "code_departement",
            "region.code": "code_region",
            "region.nom": "nom_region",
        }
    )
    regions = regions[["code_departement", "code_region", "nom_region"]].astype("string")

    # La jointure à gauche conserve toutes les observations de ventes. La règle
    # « many_to_one » exige une seule entrée géographique par département : deux
    # entrées dans le référentiel multiplieraient artificiellement les observations.
    # On recherche ensuite les codes et noms manquants avant tout classement régional.
    enrichi = marche.merge(regions, on="code_departement", how="left", validate="many_to_one")
    sans_region = enrichi[["code_region", "nom_region"]].isna().any(axis=1)
    if sans_region.any():
        codes = sorted(enrichi.loc[sans_region, "code_departement"].unique())
        raise ValueError(f"Région manquante pour les départements suivants : {', '.join(codes)}")
    return enrichi


def classer_departements(marche: pd.DataFrame) -> pd.DataFrame:
    """Ajoute les rangs de ventes du mois, au niveau national et régional."""
    # Pour un réseau d'agences, le rang situe l'activité du département face à ses
    # voisins et à l'ensemble des marchés couverts. Chaque mois a son propre
    # classement car les volumes de ventes varient aussi avec la saison.
    # Les groupby forment les groupes de comparaison tout en gardant les lignes
    # d'origine. On peut ainsi attribuer à chaque observation ses deux rangs.
    resultats = marche.copy()
    ventes_du_mois = marche.groupby("date_mois")["nb_ventes_appartement"]
    ventes_par_region = marche.groupby(["date_mois", "code_region"])["nb_ventes_appartement"]

    # ascending=False place le plus grand volume au rang 1. method="min" attribue
    # la meilleure place commune aux volumes égaux : 90, 75, 75 et 40 ventes
    # donnent les rangs 1, 2, 2 et 4. Int64 conserve des entiers, même en présence
    # d'une valeur manquante. Un département absent du mois ne reçoit aucun rang.
    resultats["rang_ventes_national"] = ventes_du_mois.rank(ascending=False, method="min").astype("Int64")
    resultats["rang_ventes_regional"] = ventes_par_region.rank(ascending=False, method="min").astype("Int64")
    return resultats


def enregistrer_resultats(resultats: pd.DataFrame, connexion: Connection) -> None:
    """Remplace les résultats du tableau de bord après avoir chargé toutes les lignes."""
    if resultats.empty:
        raise ValueError("Aucun résultat à publier. Vérifie le chargement de sql/data.sql.")

    # Ces types fixent le schéma MySQL créé par pandas. Les codes restent du
    # texte, les ventes et les rangs sont entiers, les prix et les pourcentages
    # conservent deux décimales. Date() conserve uniquement le jour du calendrier.
    types_sql = {
        "code_departement": String(3),
        "nom_departement": String(100),
        "date_mois": Date(),
        "prix_median_m2_appartement": Numeric(10, 2),
        "nb_ventes_appartement": Integer(),
        "prix_median_m2_an_precedent": Numeric(10, 2),
        "nb_ventes_an_precedent": Integer(),
        "variation_prix_annuelle_pct": Numeric(24, 2),
        "variation_ventes_annuelle_pct": Numeric(24, 2),
        "code_region": String(2),
        "nom_region": String(100),
        "rang_ventes_national": Integer(),
        "rang_ventes_regional": Integer(),
    }

    # Deux exécutions peuvent lire et classer les données en parallèle. Au moment
    # d'écrire, GET_LOCK leur fait prendre le tour pendant 30 secondes au maximum.
    # Une seule connexion manipule ainsi la table de préparation à la fois.
    verrou = connexion.scalar(text("SELECT GET_LOCK('dvf.publication_marche_mensuel', 30)"))
    if verrou != 1:
        raise RuntimeError("La publication des résultats est occupée. Relance le pipeline.")
    try:
        # On remplace la table de préparation, puis on la contrôle avant de la
        # publier. chunksize envoie les lignes par lots de 1 000 et index=False
        # évite de copier l'index technique de pandas parmi les colonnes métier.
        resultats.to_sql(
            "resultats_marche_preparation", connexion, if_exists="replace",
            index=False, dtype=types_sql, chunksize=1000,
        )
        # La clé primaire composée valide l'unicité de chaque couple département/mois.
        # Si ce contrôle ou le comptage échoue, l'erreur se produit avant le renommage :
        # les lecteurs peuvent continuer à utiliser les derniers résultats publiés.
        connexion.execute(text(
            "ALTER TABLE resultats_marche_preparation ADD PRIMARY KEY (code_departement, date_mois)"
        ))
        nb_lignes = connexion.scalar(text("SELECT COUNT(*) FROM resultats_marche_preparation"))
        if nb_lignes != len(resultats):
            raise ValueError("Le nombre de lignes enregistrées diffère du résultat du pipeline.")

        # Au premier passage, il suffit de donner à la préparation son nom public.
        # Aux passages suivants, les deux renommages se font dans une même instruction
        # MySQL : une lecture simultanée trouve l'ancienne ou la nouvelle table entière.
        # Une fois le remplacement réalisé, la copie précédente peut être supprimée.
        if inspect(connexion).has_table("resultats_marche_mensuel"):
            connexion.execute(text("DROP TABLE IF EXISTS resultats_marche_precedents"))
            connexion.execute(text(
                "RENAME TABLE resultats_marche_mensuel TO resultats_marche_precedents, "
                "resultats_marche_preparation TO resultats_marche_mensuel"
            ))
            connexion.execute(text("DROP TABLE resultats_marche_precedents"))
        else:
            connexion.execute(text("RENAME TABLE resultats_marche_preparation TO resultats_marche_mensuel"))
    finally:
        # finally s'exécute aussi si un contrôle échoue. La prochaine exécution
        # peut alors reprendre le verrou et reconstruire sa table de préparation.
        connexion.execute(text("SELECT RELEASE_LOCK('dvf.publication_marche_mensuel')"))


def main() -> None:
    """Exécute successivement la lecture SQL, l'appel à l'API, le classement et la publication."""
    # Les contextes « with » gèrent l'ouverture et la libération des connexions.
    # La première connexion est rendue dès que la vue est en mémoire. L'appel
    # HTTP et les calculs pandas peuvent donc s'exécuter sans monopoliser MySQL.
    moteur = creer_moteur()
    try:
        with moteur.connect() as connexion:
            marche = lire_marche_mensuel(connexion)
        print(
            f"{len(marche)} observations lues pour "
            f"{marche['code_departement'].nunique()} départements "
            f"et {marche['date_mois'].nunique()} mois."
        )
        marche_enrichi = enrichir_regions(marche)
        print(
            f"{len(marche_enrichi)} observations associées à "
            f"{marche_enrichi['code_region'].nunique()} régions."
        )
        resultats = classer_departements(marche_enrichi)
        print(f"Classements national et régional calculés pour {resultats['date_mois'].nunique()} mois.")
        # On ouvre une seconde connexion pour écrire les résultats issus des deux
        # sources. La publication en une seule bascule est assurée par le RENAME
        # dans enregistrer_resultats, car MySQL valide implicitement les instructions DDL.
        with moteur.begin() as connexion:
            enregistrer_resultats(resultats, connexion)
        print(f"{len(resultats)} observations enregistrées dans resultats_marche_mensuel.")
    finally:
        moteur.dispose()


# Le pipeline s'exécute lorsque l'on lance ce fichier depuis le terminal. Importer
# l'une de ses fonctions pour l'étudier ou la tester ne déclenche aucun appel à l'API.
if __name__ == "__main__":
    main()
