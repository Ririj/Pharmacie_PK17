"""Prépare la base si nécessaire, puis lance l'application avec Waitress."""

import os
import secrets
import sys
import threading
import webbrowser
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def creer_env():
    env = BASE_DIR / ".env"
    if not env.exists():
        modele = (BASE_DIR / ".env.exemple").read_text(encoding="utf-8")
        cle = secrets.token_urlsafe(60)
        env.write_text(
            modele.replace("a-remplacer-par-une-longue-chaine-aleatoire", cle), encoding="utf-8"
        )


def main():
    os.chdir(BASE_DIR)
    creer_env()
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django
    from django.core.management import CommandError, call_command

    django.setup()
    call_command("migrate", verbosity=0)
    call_command("clearsessions")

    from comptes.models import Utilisateur

    service = "--service" in sys.argv  # démarrage automatique, sans question ni navigateur
    while not service and not Utilisateur.objects.exists():
        print("Aucun compte n'existe encore.")
        print("  1. Créer le compte du pharmacien")
        print("  2. Charger les données de démonstration (comptes indiqués dans README.md)")
        choix = input("Votre choix : ").strip()
        try:
            if choix == "1":
                call_command("creer_pharmacien")
            elif choix == "2":
                call_command("charger_demo")
        except CommandError as erreur:
            print(erreur)

    from waitress import serve

    from config.wsgi import application

    hote, port = os.environ.get("ECOUTE", "127.0.0.1"), int(os.environ.get("PORT", "8000"))
    adresse = f"http://localhost:{port}/"
    print(f"Application disponible : {adresse}")
    print("Laissez cette fenêtre ouverte. Ctrl+C pour arrêter.")
    if not service:
        threading.Timer(1.5, webbrowser.open, [adresse]).start()
    serve(application, host=hote, port=port, threads=8)


if __name__ == "__main__":
    main()
