import os
import sqlite3
import subprocess
import time
from contextlib import closing
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.utils import timezone

CONSERVATION_JOURS = 30


class Command(BaseCommand):
    help = "Sauvegarde la base et supprime les sauvegardes de plus de 30 jours."

    def add_arguments(self, parser):
        parser.add_argument("dossier", nargs="?", default=settings.BASE_DIR / "sauvegardes")

    def handle(self, *args, dossier, **options):
        dossier = Path(dossier)
        dossier.mkdir(parents=True, exist_ok=True)
        base = settings.DATABASES["default"]
        postgresql = connection.vendor == "postgresql"
        horodatage = timezone.localtime().strftime("%Y%m%d-%H%M%S")
        cible = dossier / f"pharmacie-{horodatage}.{'dump' if postgresql else 'sqlite3'}"
        if postgresql:
            commande = [
                os.environ.get("PG_DUMP", "pg_dump"), "-Fc", "-h", base["HOST"],
                "-p", str(base["PORT"]), "-U", base["USER"], "-f", str(cible), base["NAME"],
            ]  # fmt: skip
            env = {**os.environ, "PGPASSWORD": base["PASSWORD"]}
            try:
                subprocess.run(commande, env=env, check=True)
            except (OSError, subprocess.CalledProcessError) as erreur:
                cible.unlink(missing_ok=True)
                raise CommandError(f"Échec de pg_dump : {erreur}")
        else:
            with closing(sqlite3.connect(base["NAME"])) as source:
                with closing(sqlite3.connect(cible)) as copie:
                    source.backup(copie)
        limite = time.time() - CONSERVATION_JOURS * 86400
        for ancien in dossier.glob("pharmacie-*-*.*"):
            if ancien.suffix in (".dump", ".sqlite3") and ancien.stat().st_mtime < limite:
                ancien.unlink()
        self.stdout.write(f"Sauvegarde créée : {cible}")
