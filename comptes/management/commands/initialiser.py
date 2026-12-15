import os
import secrets

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from comptes.models import Role, Utilisateur


class Command(BaseCommand):
    help = "Démarrage en ligne : met la base à jour et crée les premiers comptes, sans question."

    def handle(self, *args, **options):
        # Tout dans un seul processus : charger Django est long sur un petit serveur.
        self.stdout.write("Mise à jour de la base...")
        call_command("migrate", interactive=False)
        call_command("clearsessions")
        bloque = os.environ.get("DEBLOQUER_COMPTE", "").strip()
        if bloque:
            call_command("debloquer_compte", bloque)
        if Utilisateur.objects.exists():
            return

        mot_de_passe = os.environ.get("MOT_DE_PASSE_INITIAL", "")
        if not mot_de_passe:
            # Lisible seulement dans les journaux du service, réservés à son propriétaire.
            mot_de_passe = secrets.token_urlsafe(9)
            self.stdout.write(f"MOT_DE_PASSE_INITIAL absent. Mot de passe créé : {mot_de_passe}")
        try:
            validate_password(mot_de_passe)
        except ValidationError as erreur:
            raise CommandError("MOT_DE_PASSE_INITIAL refusé. " + " ".join(erreur.messages))

        if os.environ.get("DONNEES_DEMO", "0") == "1":
            call_command("charger_demo", mot_de_passe=mot_de_passe)
            return
        identifiant = os.environ.get("IDENTIFIANT_INITIAL", "").strip() or "pharmacien1"
        Utilisateur.objects.create_user(
            identifiant, mot_de_passe, prenom="Pharmacien", nom="Titulaire", role=Role.PHARMACIEN
        )
        self.stdout.write("Compte du pharmacien créé.")
