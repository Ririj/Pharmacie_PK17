from django.db import transaction

from config.commun import ErreurMetier, exiger_pharmacien
from journal.models import Action
from journal.services import journaliser

from .models import Medicament


@transaction.atomic
def enregistrer(form, auteur):
    """Crée ou modifie un médicament à partir d'un formulaire valide."""
    exiger_pharmacien(auteur)
    creation = form.instance.pk is None
    changements = []
    if not creation:
        ancien = Medicament.objects.select_for_update().get(pk=form.instance.pk)
        for nom in form.fields:
            avant, apres = getattr(ancien, nom), form.cleaned_data[nom]
            if avant != apres:
                libelle = Medicament._meta.get_field(nom).verbose_name
                changements.append(f"{libelle} : {avant or 'vide'} → {apres or 'vide'}")
        form.instance.actif = ancien.actif
    medicament = form.save()
    if creation:
        detail = f"prix d'achat : {medicament.prix_achat} ; prix de vente : {medicament.prix_vente}"
        journaliser(auteur, Action.CREATION_MEDICAMENT, _objet(medicament), detail)
    elif changements:
        journaliser(
            auteur, Action.MODIFICATION_MEDICAMENT, _objet(medicament), " ; ".join(changements)
        )
    return medicament


@transaction.atomic
def basculer_statut(pk, auteur):
    exiger_pharmacien(auteur)
    medicament = Medicament.objects.select_for_update().get(pk=pk)
    medicament.actif = not medicament.actif
    medicament.save(update_fields=["actif"])
    action = Action.REACTIVATION_MEDICAMENT if medicament.actif else Action.DESACTIVATION_MEDICAMENT
    journaliser(auteur, action, _objet(medicament))
    return medicament


@transaction.atomic
def supprimer(pk, auteur):
    """RG-12. Un lot est toujours créé avec un mouvement : pas de lot, pas de mouvement."""
    exiger_pharmacien(auteur)
    medicament = Medicament.objects.select_for_update().get(pk=pk)
    if medicament.lots.exists():
        raise ErreurMetier(
            "Suppression refusée : ce médicament a des mouvements de stock. "
            "Vous pouvez le désactiver."
        )
    journaliser(auteur, Action.SUPPRESSION_MEDICAMENT, _objet(medicament))
    medicament.delete()


def _objet(medicament):
    return f"{medicament.code} - {medicament.nom_commercial}"
