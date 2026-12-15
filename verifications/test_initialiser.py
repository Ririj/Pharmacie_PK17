import os
import re
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase

from comptes.models import MAX_ECHECS, Utilisateur
from comptes.services import authentifier

from .outils import Donnees


class InitialiserTests(Donnees, TestCase):
    def lancer(self, demande):
        sortie = StringIO()
        with patch.dict(os.environ, {"REINITIALISER_COMPTES": demande, "DEBLOQUER_COMPTE": ""}):
            call_command("initialiser", stdout=sortie)
        return dict(re.findall(r"Nouvel accès : (\S+) / (\S+)", sortie.getvalue()))

    def test_reinitialisation_une_seule_fois_par_demande(self):
        Utilisateur.objects.filter(pk=self.pharmacien.pk).update(echecs_connexion=MAX_ECHECS)
        acces = self.lancer("1")
        self.assertEqual(set(acces), {"pharmacien1", "vendeur1", "vendeur2"})
        for identifiant, mot_de_passe in acces.items():
            self.assertIsNotNone(authentifier(identifiant, mot_de_passe))
        self.assertEqual(self.lancer("1"), {})
        self.assertIsNotNone(authentifier("pharmacien1", acces["pharmacien1"]))
        self.assertEqual(len(self.lancer("2")), 3)
