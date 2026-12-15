from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q, Sum
from django.db.models.functions import Coalesce, Lower
from django.utils import timezone

from config.commun import normaliser

PRIX_MAX = MaxValueValidator(10_000_000)


class Categorie(models.Model):
    libelle = models.CharField("libellé", max_length=80)

    class Meta:
        ordering = ["libelle"]
        constraints = [
            models.UniqueConstraint(
                Lower("libelle"),
                name="categorie_libelle_unique",
                violation_error_message="Cette catégorie existe déjà.",
            )
        ]

    def __str__(self):
        return self.libelle


class MedicamentQuerySet(models.QuerySet):
    def avec_stock(self, jour=None):
        """Ajoute `disponible` (lots non périmés) et `perime` (RG-04, RG-08)."""
        jour = jour or timezone.localdate()
        reste = "lots__quantite_restante"
        return self.annotate(
            disponible=Coalesce(Sum(reste, filter=Q(lots__date_peremption__gte=jour)), 0),
            perime=Coalesce(Sum(reste, filter=Q(lots__date_peremption__lt=jour)), 0),
        ).order_by(*self.model._meta.ordering)  # un calcul groupé ignore le tri par défaut

    def vendables(self):
        return self.avec_stock().filter(actif=True, disponible__gt=0)

    def en_alerte(self):
        """RG-09 : actif et stock disponible inférieur ou égal au seuil."""
        return self.avec_stock().filter(actif=True, disponible__lte=F("seuil_alerte"))

    def rechercher(self, texte):
        for mot in normaliser(texte).split():
            self = self.filter(texte_recherche__contains=mot)
        return self


class Medicament(models.Model):
    code = models.CharField(
        max_length=30, unique=True, error_messages={"unique": "Ce code est déjà utilisé."}
    )
    nom_commercial = models.CharField(max_length=120, db_index=True)
    dci = models.CharField("DCI", max_length=120, blank=True, help_text="Facultative.")
    forme = models.CharField(max_length=60)
    dosage = models.CharField(max_length=60)
    categorie = models.ForeignKey(
        Categorie, on_delete=models.PROTECT, related_name="medicaments", verbose_name="catégorie"
    )
    prix_achat = models.PositiveIntegerField("prix d'achat (FCFA)", validators=[PRIX_MAX])
    prix_vente = models.PositiveIntegerField(
        "prix de vente (FCFA)", validators=[MinValueValidator(1), PRIX_MAX]
    )
    seuil_alerte = models.PositiveIntegerField("seuil d'alerte")
    actif = models.BooleanField(default=True)
    # Nom, code et DCI sans accents ni majuscules ; calculé à l'enregistrement.
    texte_recherche = models.TextField(editable=False)

    objects = MedicamentQuerySet.as_manager()

    class Meta:
        ordering = ["nom_commercial", "dosage", "id"]
        constraints = [
            models.CheckConstraint(condition=Q(prix_vente__gt=0), name="medicament_prix_vente_positif"),
            models.CheckConstraint(condition=Q(prix_achat__gte=0), name="medicament_prix_achat_valide"),
            models.CheckConstraint(condition=Q(seuil_alerte__gte=0), name="medicament_seuil_valide"),
        ]

    def __str__(self):
        return f"{self.nom_commercial} {self.dosage} ({self.forme})"

    def save(self, *args, **kwargs):
        self.texte_recherche = normaliser("\n".join([self.nom_commercial, self.code, self.dci]))
        super().save(*args, **kwargs)

    @property
    def en_alerte(self):
        """Utilisable après avec_stock()."""
        return self.actif and self.disponible <= self.seuil_alerte
