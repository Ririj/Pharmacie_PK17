from django.conf import settings
from django.db import models
from django.utils import timezone

from config.commun import InsertionSeule


class Action(models.TextChoices):
    CONNEXION = "CONNEXION", "Connexion"
    ECHEC_CONNEXION = "ECHEC_CONNEXION", "Échec de connexion"
    CREATION_COMPTE = "CREATION_COMPTE", "Création de compte"
    DESACTIVATION_COMPTE = "DESACTIVATION_COMPTE", "Désactivation de compte"
    REACTIVATION_COMPTE = "REACTIVATION_COMPTE", "Réactivation de compte"
    BLOCAGE_COMPTE = "BLOCAGE_COMPTE", "Blocage de compte"
    DEBLOCAGE_COMPTE = "DEBLOCAGE_COMPTE", "Déblocage de compte"
    REINITIALISATION_MDP = "REINITIALISATION_MDP", "Réinitialisation de mot de passe"
    CREATION_MEDICAMENT = "CREATION_MEDICAMENT", "Création de médicament"
    MODIFICATION_MEDICAMENT = "MODIFICATION_MEDICAMENT", "Modification de médicament"
    DESACTIVATION_MEDICAMENT = "DESACTIVATION_MEDICAMENT", "Désactivation de médicament"
    REACTIVATION_MEDICAMENT = "REACTIVATION_MEDICAMENT", "Réactivation de médicament"
    SUPPRESSION_MEDICAMENT = "SUPPRESSION_MEDICAMENT", "Suppression de médicament"
    SORTIE_MANUELLE = "SORTIE_MANUELLE", "Sortie manuelle"
    ANNULATION_VENTE = "ANNULATION_VENTE", "Annulation de vente"


class JournalAction(InsertionSeule):
    date_heure = models.DateTimeField(default=timezone.now, db_index=True)
    utilisateur = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="actions"
    )
    action = models.CharField(max_length=30, choices=Action.choices)
    objet = models.CharField(max_length=200)
    detail = models.TextField(blank=True)

    class Meta:
        ordering = ["-date_heure", "-id"]
