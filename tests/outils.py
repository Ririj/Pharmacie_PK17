import datetime

from django.utils import timezone

from catalogue.models import Categorie, Medicament
from comptes.models import Role, Utilisateur
from stock.models import Lot
from stock.services import enregistrer_entree

MDP = "Essai-PK17"


def jour(decalage=0):
    return timezone.localdate() + datetime.timedelta(days=decalage)


class Donnees:
    """Jeu de données commun. Reprend l'exemple de l'annexe L du cahier des charges."""

    def setUp(self):
        self.pharmacien = Utilisateur.objects.create_user(
            "pharmacien1", MDP, nom="Titulaire", prenom="Pharmacien", role=Role.PHARMACIEN
        )
        self.vendeur = Utilisateur.objects.create_user("vendeur1", MDP, nom="Un", prenom="Vendeur")
        self.vendeur2 = Utilisateur.objects.create_user("vendeur2", MDP, nom="Deux", prenom="Vendeur")
        self.categorie = Categorie.objects.create(libelle="Antalgiques")
        self.para = self.medicament("PARA500", "Paracétamol", 500, seuil=20)
        self.entree(self.para, "PA2602", 400, 40)
        self.entree(self.para, "PA2601", 100, 10)

    def medicament(self, code, nom, prix, seuil=5):
        return Medicament.objects.create(
            code=code, nom_commercial=nom, forme="Comprimé", dosage="500 mg",
            categorie=self.categorie, prix_achat=351, prix_vente=prix, seuil_alerte=seuil,
        )  # fmt: skip

    def entree(self, medicament, numero, peremption, quantite):
        return enregistrer_entree(
            medicament, numero, jour(peremption), quantite, jour(-200), self.vendeur
        )

    def reste(self, numero):
        return Lot.objects.get(numero_lot=numero).quantite_restante

    def verifier_coherence(self):
        """S-08 : chaque lot est égal au cumul de ses mouvements."""
        for lot in Lot.objects.all():
            self.assertEqual(lot.quantite_restante, sum(m.variation for m in lot.mouvements.all()))
