import datetime

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from catalogue.models import Medicament
from config.commun import InsertionSeule

DELAI_PEREMPTION = datetime.timedelta(days=60)


class TypeMouvement(models.TextChoices):
    ENTREE = "ENTREE", "Entrée"
    VENTE = "VENTE", "Vente"
    SORTIE_MANUELLE = "SORTIE_MANUELLE", "Sortie manuelle"
    ANNULATION_VENTE = "ANNULATION_VENTE", "Annulation de vente"


class MotifSortie(models.TextChoices):
    PERIME = "PERIME", "Périmé"
    CASSE = "CASSE", "Cassé ou détérioré"
    PERDU = "PERDU", "Perdu"
    CORRECTION = "CORRECTION", "Correction d'inventaire"


class Lot(models.Model):
    medicament = models.ForeignKey(Medicament, on_delete=models.PROTECT, related_name="lots")
    numero_lot = models.CharField(max_length=50)
    date_peremption = models.DateField()
    quantite_initiale = models.PositiveIntegerField()
    quantite_restante = models.PositiveIntegerField()
    date_reception = models.DateField()
    fournisseur = models.CharField(max_length=120, blank=True)
    ref_bon_livraison = models.CharField(max_length=60, blank=True)

    class Meta:
        indexes = [models.Index(fields=["medicament", "date_peremption"], name="lot_fefo")]
        constraints = [
            models.UniqueConstraint(fields=["medicament", "numero_lot"], name="lot_unique"),
            models.CheckConstraint(condition=Q(quantite_restante__gte=0), name="lot_reste_positif"),
            models.CheckConstraint(
                condition=Q(date_peremption__gt=F("date_reception")), name="lot_dates_coherentes"
            ),
        ]

    def __str__(self):
        return self.numero_lot

    @property
    def est_perime(self):
        return self.date_peremption < timezone.localdate()

    @property
    def est_proche_peremption(self):
        jour = timezone.localdate()
        return (
            self.quantite_restante > 0
            and jour <= self.date_peremption <= jour + DELAI_PEREMPTION
        )


class MouvementStock(InsertionSeule):
    lot = models.ForeignKey(Lot, on_delete=models.PROTECT, related_name="mouvements")
    type = models.CharField(max_length=20, choices=TypeMouvement.choices)
    quantite = models.PositiveIntegerField()
    date_heure = models.DateTimeField(default=timezone.now)
    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="mouvements"
    )
    vente = models.ForeignKey(
        "ventes.Vente", on_delete=models.PROTECT, null=True, blank=True, related_name="mouvements"
    )
    motif = models.CharField(max_length=250, blank=True)

    class Meta:
        ordering = ["-date_heure", "-id"]
        indexes = [
            models.Index(fields=["lot", "date_heure"], name="mouvement_lot_date"),
            models.Index(fields=["date_heure"], name="mouvement_date"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(quantite__gt=0), name="mouvement_quantite_positive"),
            models.CheckConstraint(
                condition=Q(type__in=TypeMouvement.values), name="mouvement_type_valide"
            ),
            models.CheckConstraint(
                condition=~Q(type="SORTIE_MANUELLE") | Q(motif__in=MotifSortie.values),
                name="mouvement_sortie_motivee",
            ),
            models.CheckConstraint(
                condition=~Q(type__in=["VENTE", "ANNULATION_VENTE"]) | Q(vente__isnull=False),
                name="mouvement_vente_rattachee",
            ),
        ]

    @property
    def variation(self):
        entree = self.type in (TypeMouvement.ENTREE, TypeMouvement.ANNULATION_VENTE)
        return self.quantite if entree else -self.quantite

    @property
    def motif_affiche(self):
        return dict(MotifSortie.choices).get(self.motif, self.motif)
