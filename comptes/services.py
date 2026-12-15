"""Connexion et cycle de vie des comptes (RG-22, RG-24)."""

from django.contrib.auth.hashers import make_password
from django.db import transaction

from config.commun import ErreurMetier, exiger_pharmacien
from journal.models import Action
from journal.services import journaliser

from .models import MAX_ECHECS, Role, Utilisateur


def authentifier(identifiant, mot_de_passe):
    """Renvoie l'utilisateur, ou None sans préciser la cause du refus."""
    identifiant = identifiant.strip().lower()
    user = Utilisateur.objects.filter(identifiant=identifiant).first()
    if user is None:
        make_password(mot_de_passe)  # même durée que pour un compte existant
        return None
    correct = user.check_password(mot_de_passe)

    with transaction.atomic():
        user = Utilisateur.objects.select_for_update().get(pk=user.pk)
        if not user.actif or user.bloque:
            etat = "bloqué" if user.actif else "désactivé"
            journaliser(user, Action.ECHEC_CONNEXION, user.identifiant, f"Compte {etat}")
            return None
        if correct:
            user.echecs_connexion = 0
            user.save(update_fields=["echecs_connexion"])
            journaliser(user, Action.CONNEXION, user.identifiant)
            return user
        user.echecs_connexion += 1
        user.save(update_fields=["echecs_connexion"])
        journaliser(
            user,
            Action.ECHEC_CONNEXION,
            user.identifiant,
            f"Mot de passe incorrect ({user.echecs_connexion}/{MAX_ECHECS})",
        )
        if user.bloque:
            journaliser(user, Action.BLOCAGE_COMPTE, user.identifiant, "5 échecs consécutifs")
        return None


@transaction.atomic
def creer_compte(auteur, mot_de_passe, **champs):
    exiger_pharmacien(auteur)
    user = Utilisateur.objects.create_user(password=mot_de_passe, **champs)
    journaliser(auteur, Action.CREATION_COMPTE, user.identifiant, user.get_role_display())
    return user


@transaction.atomic
def desactiver(compte, auteur):
    exiger_pharmacien(auteur)
    # Verrouille tous les pharmaciens : deux désactivations croisées ne
    # peuvent pas laisser la pharmacie sans administrateur.
    pharmaciens = list(
        Utilisateur.objects.select_for_update().filter(role=Role.PHARMACIEN).order_by("pk")
    )
    if compte.est_pharmacien and not any(
        p.actif and not p.bloque and p.pk != compte.pk for p in pharmaciens
    ):
        raise ErreurMetier(
            "Désactivation refusée : il doit toujours rester au moins un pharmacien actif."
        )
    _changer(compte, auteur, Action.DESACTIVATION_COMPTE, actif=False)


@transaction.atomic
def reactiver(compte, auteur):
    exiger_pharmacien(auteur)
    _changer(compte, auteur, Action.REACTIVATION_COMPTE, actif=True, echecs_connexion=0)


@transaction.atomic
def debloquer(compte, auteur):
    exiger_pharmacien(auteur)
    _changer(compte, auteur, Action.DEBLOCAGE_COMPTE, echecs_connexion=0)


@transaction.atomic
def reinitialiser(compte, auteur, mot_de_passe):
    exiger_pharmacien(auteur)
    compte.set_password(mot_de_passe)
    compte.save(update_fields=["password"])
    journaliser(auteur, Action.REINITIALISATION_MDP, compte.identifiant)


def _changer(compte, auteur, action, **champs):
    for nom, valeur in champs.items():
        setattr(compte, nom, valeur)
    compte.save(update_fields=list(champs))
    journaliser(auteur, action, compte.identifiant)
