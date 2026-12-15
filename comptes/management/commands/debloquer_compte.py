from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from comptes.models import Utilisateur
from journal.models import Action
from journal.services import journaliser


class Command(BaseCommand):
    help = "Débloque un compte depuis le poste serveur (unique pharmacien bloqué)."

    def add_arguments(self, parser):
        parser.add_argument("identifiant")

    @transaction.atomic
    def handle(self, *args, identifiant, **options):
        user = Utilisateur.objects.filter(identifiant=identifiant.lower()).first()
        if user is None:
            raise CommandError("Compte inconnu.")
        user.echecs_connexion = 0
        user.save(update_fields=["echecs_connexion"])
        journaliser(user, Action.DEBLOCAGE_COMPTE, user.identifiant, "Depuis le poste serveur")
        self.stdout.write("Compte débloqué.")
