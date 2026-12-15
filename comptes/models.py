from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models

MAX_ECHECS = 5


class Role(models.TextChoices):
    PHARMACIEN = "PHARMACIEN", "Pharmacien"
    VENDEUR = "VENDEUR", "Vendeur"


class UtilisateurManager(BaseUserManager):
    def create_user(self, identifiant, password, **champs):
        user = self.model(identifiant=identifiant.strip().lower(), **champs)
        user.set_password(password)
        user.save(using=self._db)
        return user


class Utilisateur(AbstractBaseUser):
    identifiant = models.CharField(max_length=50, unique=True)
    nom = models.CharField(max_length=80)
    prenom = models.CharField("prénom", max_length=80)
    role = models.CharField("rôle", max_length=10, choices=Role.choices, default=Role.VENDEUR)
    actif = models.BooleanField(default=True)
    echecs_connexion = models.PositiveSmallIntegerField(default=0)

    USERNAME_FIELD = "identifiant"
    REQUIRED_FIELDS = ["nom", "prenom"]
    objects = UtilisateurManager()

    class Meta:
        ordering = ["nom", "prenom"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(role__in=Role.values), name="utilisateur_role_valide"
            ),
            models.CheckConstraint(
                condition=models.Q(echecs_connexion__lte=MAX_ECHECS),
                name="utilisateur_echecs_valides",
            ),
        ]

    def __str__(self):
        return f"{self.prenom} {self.nom}".strip()

    @property
    def is_active(self):
        """Nom attendu par l'authentification de Django."""
        return self.actif

    @property
    def est_pharmacien(self):
        return self.role == Role.PHARMACIEN

    @property
    def bloque(self):
        return self.echecs_connexion >= MAX_ECHECS
