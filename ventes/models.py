from django.conf import settings
from django.db import models
from django.db.models import F, Q, Sum
from django.utils import timezone

from catalogue.models import Medicament


class ModePaiement(models.TextChoices):
    ESPECES = "ESPECES", "Espèces"
    MOBILE_MONEY = "MOBILE_MONEY", "Mobile Money"


class StatutVente(models.TextChoices):
    VALIDEE = "VALIDEE", "Validée"
    ANNULEE = "ANNULEE", "Annulée"


class VenteQuerySet(models.QuerySet):
    def visibles_par(self, utilisateur):
        return self if utilisateur.est_pharmacien else self.filter(vendeur=utilisateur)

    def avec_total(self):
        montant = Sum(F("lignes__quantite") * F("lignes__prix_unitaire"))
        # Un calcul groupé ignore le tri par défaut : il est redemandé ici.
        return self.annotate(montant=montant).order_by(*self.model._meta.ordering)

    def bilan(self):
        """Nombre et montant, ventes annulées exclues (RG-20)."""
        validees = self.filter(statut=StatutVente.VALIDEE)
        lignes = LigneVente.objects.filter(vente__in=validees)
        montant = lignes.aggregate(m=Sum(F("quantite") * F("prix_unitaire")))["m"]
        return {"nombre": validees.count(), "montant": montant or 0}


class Vente(models.Model):
    numero = models.CharField(max_length=13, unique=True)
    date_heure = models.DateTimeField(default=timezone.now, db_index=True)
    vendeur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="ventes"
    )
    mode_paiement = models.CharField(max_length=12, choices=ModePaiement.choices)
    montant_recu = models.PositiveIntegerField(null=True, blank=True)
    statut = models.CharField(
        max_length=8, choices=StatutVente.choices, default=StatutVente.VALIDEE
    )
    motif_annulation = models.CharField(max_length=250, blank=True)
    date_annulation = models.DateTimeField(null=True, blank=True)
    annulee_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="ventes_annulees",
    )

    objects = VenteQuerySet.as_manager()

    class Meta:
        ordering = ["-date_heure", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(mode_paiement__in=ModePaiement.values), name="vente_paiement_valide"
            ),
            models.CheckConstraint(
                condition=Q(statut="VALIDEE")
                | (
                    Q(statut="ANNULEE", date_annulation__isnull=False, annulee_par__isnull=False)
                    & ~Q(motif_annulation="")
                ),
                name="vente_annulation_complete",
            ),
        ]

    def __str__(self):
        return self.numero

    @property
    def annulee(self):
        return self.statut == StatutVente.ANNULEE

    @property
    def total(self):
        return sum(ligne.sous_total for ligne in self.lignes.all())

    @property
    def monnaie(self):
        return None if self.montant_recu is None else self.montant_recu - self.total


class LigneVente(models.Model):
    vente = models.ForeignKey(Vente, on_delete=models.PROTECT, related_name="lignes")
    medicament = models.ForeignKey(Medicament, on_delete=models.PROTECT, related_name="lignes")
    quantite = models.PositiveIntegerField()
    prix_unitaire = models.PositiveIntegerField()

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(fields=["vente", "medicament"], name="ligne_unique"),
            models.CheckConstraint(
                condition=Q(quantite__gt=0, prix_unitaire__gt=0), name="ligne_valide"
            ),
        ]

    @property
    def sous_total(self):
        return self.quantite * self.prix_unitaire


class CompteurVente(models.Model):
    """Dernier numéro attribué par année ; garantit une suite sans trou (RG-17)."""

    annee = models.PositiveSmallIntegerField(primary_key=True)
    dernier = models.PositiveIntegerField(default=0)
