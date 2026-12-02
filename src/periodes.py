"""Calcule les évolutions affichées pour un département à partir des mesures mensuelles.

Une ligne DVF contient déjà une médiane et un nombre de ventes pour un mois.
Les nombres de ventes peuvent être additionnés. Pour comparer des prix entre
périodes, on prend la médiane de leur dernier mois : calculer la vraie médiane
trimestrielle exigerait les prix individuels de toutes les transactions.
"""

from decimal import Decimal, ROUND_HALF_UP

import pandas as pd


NOMS_MOIS = (
    "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
)


def libelle_mois(date_iso: str) -> str:
    date = pd.Timestamp(date_iso)
    return f"{NOMS_MOIS[date.month - 1]} {date.year}"


def nombre_fr(valeur, decimales=0, signe=False) -> str:
    # Le format numérique de Python sépare les milliers par une virgule et écrit
    # les décimales après un point. Une fois le calcul fini, on adapte uniquement
    # la présentation : 1942.5 devient par exemple « 1 942,50 ».
    format_nombre = f"{'+' if signe else ''},.{decimales}f"
    return format(valeur, format_nombre).replace(",", " ").replace(".", ",").replace("-", "−")


def montant(valeur, signe=False) -> str:
    decimales = 0 if round(float(valeur), 2).is_integer() else 2
    return f"{nombre_fr(valeur, decimales, signe)} €/m²"


def pourcentage_annuel(valeur, indisponible="—") -> str:
    """Affiche le taux calculé en SQL avec le même signe et le même arrondi dans toute l'interface."""
    if pd.isna(valeur):
        return indisponible
    return f"{nombre_fr(valeur, 2, signe=valeur != 0)} %"


def classe_variation(valeur, reference=0) -> str:
    """Choisit la couleur d'un écart à partir des nombres, avant leur mise en forme."""
    if pd.isna(valeur) or pd.isna(reference):
        return "variation-indisponible"
    if valeur < reference:
        return "variation-baisse"
    if valeur > reference:
        return "variation-hausse"
    return "variation-stable"


def ecart_prix(prix, reference) -> str:
    """Renvoie la différence en euros par m² et le taux de variation correspondant.

    Pour passer de 3 681 à 3 477 €/m², on calcule 3 477 − 3 681 = −204.
    Le taux vaut −204 / 3 681 × 100 = −5,54 %. Le dénominateur est donc
    toujours le prix de la période choisie comme référence.
    """
    if pd.isna(prix) or pd.isna(reference):
        return "—"
    prix, reference = Decimal(str(prix)), Decimal(str(reference))
    difference = prix - reference
    euros = montant(difference, signe=difference != 0)
    if reference == 0:
        return f"{euros} (% indisponible)"
    # Même règle d'arrondi que ROUND sur les valeurs DECIMAL de MySQL.
    taux = (100 * difference / reference).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    pourcentage = nombre_fr(taux, 2, signe=difference != 0)
    return f"{euros} ({pourcentage} %)"


def mois_precedent(date):
    # Soustraire un mois civil traite aussi bien janvier → décembre que mars → février.
    # Dans un historique incomplet, la dernière ligne disponible peut être plus
    # ancienne : elle ne doit pas servir de référence pour une évolution mensuelle.
    return (pd.Timestamp(date) - pd.DateOffset(months=1)).date().isoformat()


def variation_mensuelle(historique, date) -> str:
    precedent = mois_precedent(date)
    prix = historique["prix_median_m2_appartement"]
    if pd.isna(prix.get(date)):
        return "Prix du mois indisponible."
    if pd.isna(prix.get(precedent)):
        return f"Prix indisponible pour {libelle_mois(precedent)}."
    return f"{ecart_prix(prix[date], prix[precedent])} par rapport à {libelle_mois(precedent)}"


def periodes_initiales(date, mois):
    """Propose de comparer le mois étudié avec le même mois de l'année précédente.

    Cette comparaison tient compte de la saisonnalité. Si la série disponible est
    plus courte, le dernier mois antérieur sert de référence. Un jeu à un seul mois
    ouvre quand même les deux sélecteurs sur des valeurs valides.
    """
    an_precedent = (pd.Timestamp(date) - pd.DateOffset(years=1)).date().isoformat()
    reference = an_precedent if an_precedent in mois else max((m for m in mois if m < date), default=date)
    return [[reference, reference], [date, date]]


def lignes_comparaison(historique, periodes):
    """Calcule sur le même historique les chiffres du tableau et des deux graphiques.

    Les bornes sont inclusives. freq="MS" produit les premiers jours de mois,
    comme la clé date_mois en base. reindex ajoute une case vide si une date DVF
    manque : pandas peut alors compter les mois renseignés et les comparer à la
    durée attendue. Une période partielle garde sa couverture mais ne présente
    ni total ni moyenne des ventes, qui feraient paraître l'activité plus faible.
    """
    if not periodes:
        return []
    lignes = []
    prix_mensuels = historique["prix_median_m2_appartement"]
    reference = prix_mensuels.get(periodes[0][1])
    for debut, fin in periodes:
        dates = pd.date_range(debut, fin, freq="MS").strftime("%Y-%m-%d")
        ventes = historique["nb_ventes_appartement"].reindex(dates)
        couverts = ventes.count()
        prix_final = prix_mensuels.get(fin)
        periode = libelle_mois(debut)
        if debut != fin:
            periode += f" – {libelle_mois(fin)}"
        complet = couverts == len(dates)
        moyenne = ventes.mean() if complet else None
        # Les nombres bruts servent à placer les points et les barres. Les textes
        # formatés sont réservés au tableau et aux infobulles. Les deux graphiques
        # et le tableau sont donc construits à partir d'un seul calcul.
        lignes.append({
            "cle": f"{debut}/{fin}", "periode": periode, "nombre_mois": len(dates),
            "prix_valeur": float(prix_final) if pd.notna(prix_final) else None,
            "moyenne_valeur": moyenne,
            "prix": montant(prix_final) if pd.notna(prix_final) else "—",
            "ecart": "Départ" if not lignes else ecart_prix(prix_final, reference),
            "ventes": nombre_fr(ventes.sum()) if complet else "—",
            "moyenne": nombre_fr(moyenne, 2) if complet else "—",
            "couverture": f"{couverts}/{len(dates)} mois",
        })
    return lignes


def lecture_comparaison(lignes, plages):
    """Associe chaque texte à son sens de variation pour le résumé sous les dates."""
    depart, arrivee = lignes
    if depart["cle"] == arrivee["cle"]:
        texte = "Les deux périodes sont identiques." if plages else "Vous avez choisi le même mois."
        return [("", texte, None)]
    prix = arrivee["ecart"]
    titre_prix = "Écart du prix de fin de période" if plages else "Écart de prix"
    titre_ventes = "Écart des ventes par mois" if plages else "Écart des ventes"
    moyenne_depart, moyenne_arrivee = depart["moyenne_valeur"], arrivee["moyenne_valeur"]
    if pd.isna(moyenne_depart) or pd.isna(moyenne_arrivee):
        volume = "indisponible (données manquantes)"
        classe_volume = "variation-indisponible"
    else:
        difference = moyenne_arrivee - moyenne_depart
        volume = nombre_fr(difference, 2 if plages else 0, signe=difference != 0)
        classe_volume = classe_variation(difference)
    return [
        (titre_prix, prix if prix != "—" else "indisponible",
         classe_variation(arrivee["prix_valeur"], depart["prix_valeur"])),
        (titre_ventes, volume, classe_volume),
    ]
