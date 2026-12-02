"""Configuration partagée par le pipeline qui écrit les résultats et le tableau de bord qui les lit."""

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import URL, create_engine
from sqlalchemy.engine import Engine


def creer_moteur() -> Engine:
    """Prépare la connexion à la base MySQL du projet."""
    # __file__ désigne src/config.py. En remontant de deux niveaux, on retrouve la
    # racine du projet, même si Python a été lancé depuis un autre répertoire.
    # Les variables déjà définies dans l'environnement ont priorité. interpolate=False
    # préserve les caractères littéraux du mot de passe, par exemple ${...}.
    load_dotenv(Path(__file__).resolve().parents[1] / ".env", interpolate=False)
    utilisateur = os.getenv("MYSQL_USER")
    mot_de_passe = os.getenv("MYSQL_PASSWORD")
    # Un mot de passe absent indique une configuration incomplète. Une chaîne vide
    # reste une valeur possible si l'instance MySQL locale a été configurée ainsi.
    if not utilisateur or mot_de_passe is None:
        raise ValueError("Renseigne MYSQL_USER et MYSQL_PASSWORD dans le .env du projet.")

    # utf8mb4 conserve les accents des noms français. Par défaut, on se connecte
    # à un hôte et à un port. Un socket Unix est une autre façon, sur le même
    # ordinateur, de joindre le serveur MySQL via un fichier de communication.
    options = {"charset": "utf8mb4"}
    socket_mysql = os.getenv("MYSQL_UNIX_SOCKET")
    if socket_mysql:
        options["unix_socket"] = socket_mysql

    # SQLAlchemy reçoit chaque élément séparément : un @ ou un / dans le mot de
    # passe reste une partie du mot de passe. PyMySQL sera le pilote chargé de
    # dialoguer avec MySQL lorsque l'appelant ouvrira effectivement une connexion.
    url = URL.create(
        "mysql+pymysql",
        username=utilisateur,
        password=mot_de_passe,
        host=os.getenv("MYSQL_HOST") or "127.0.0.1",
        port=int(os.getenv("MYSQL_PORT") or "3306"),
        database=os.getenv("MYSQL_DATABASE") or "projet_immobilier_dvf",
        query=options,
    )
    return create_engine(url)
