from getpass import getpass

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from comptes.models import Role, Utilisateur


class Command(BaseCommand):
    help = "Crée un compte pharmacien (premier lancement)."

    def handle(self, *args, **options):
        identifiant = input("Identifiant : ").strip().lower()
        if not identifiant or Utilisateur.objects.filter(identifiant=identifiant).exists():
            raise CommandError("Identifiant vide ou déjà utilisé.")
        prenom, nom = input("Prénom : ").strip(), input("Nom : ").strip()
        if not prenom or not nom:
            raise CommandError("Le prénom et le nom sont obligatoires.")
        mot_de_passe = getpass("Mot de passe (8 caractères minimum, saisie masquée) : ")
        try:
            validate_password(mot_de_passe)
        except ValidationError as erreur:
            raise CommandError(" ".join(erreur.messages))
        if getpass("Confirmez le mot de passe : ") != mot_de_passe:
            raise CommandError("Les deux mots de passe sont différents.")
        Utilisateur.objects.create_user(
            identifiant, mot_de_passe, prenom=prenom, nom=nom, role=Role.PHARMACIEN
        )
        self.stdout.write("Compte créé.")
