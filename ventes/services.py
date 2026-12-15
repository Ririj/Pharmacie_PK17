"""Validation et annulation d'une vente."""

from django.db import transaction
from django.utils import timezone

from config.commun import ErreurMetier, exiger_pharmacien
from journal.models import Action
from journal.services import journaliser
from stock.services import prelever_fefo, reintegrer, verrouiller_medicaments

from .models import CompteurVente, LigneVente, ModePaiement, StatutVente, Vente


def _prochain_numero():
    annee = timezone.localdate().year
    CompteurVente.objects.get_or_create(annee=annee)
    compteur = CompteurVente.objects.select_for_update().get(annee=annee)
    compteur.dernier += 1
    compteur.save()
    return f"V-{annee}-{compteur.dernier:06d}"


@transaction.atomic
def valider_vente(panier, mode_paiement, vendeur, montant_recu=None, total_affiche=None):
    """Enregistre la vente et diminue le stock, entièrement ou pas du tout (RG-16).

    `panier` : {id du médicament: quantité}. `total_affiche` : total vu par le
    vendeur ; la vente est refusée si un prix a changé entre-temps.
    """
    if not panier:
        raise ErreurMetier("Le panier est vide : ajoutez au moins un médicament.")
    if mode_paiement not in ModePaiement.values:
        raise ErreurMetier("Choisissez un mode de paiement.", "mode_paiement")

    medicaments = verrouiller_medicaments(panier)
    for pk in panier:
        if pk not in medicaments or not medicaments[pk].actif:
            nom = medicaments.get(pk, "Un médicament du panier")
            raise ErreurMetier(f"{nom} n'est plus en vente : retirez-le du panier.")

    total = sum(medicaments[pk].prix_vente * quantite for pk, quantite in panier.items())
    if total_affiche is not None and total_affiche != total:
        raise ErreurMetier(
            "Le total a changé (prix ou panier modifié). Vérifiez le panier puis validez de nouveau."
        )
    if mode_paiement != ModePaiement.ESPECES:
        montant_recu = None
    if montant_recu is not None and montant_recu < total:
        raise ErreurMetier("Le montant reçu est inférieur au total.", "montant_recu")

    vente = Vente.objects.create(
        numero=_prochain_numero(),
        vendeur=vendeur,
        mode_paiement=mode_paiement,
        montant_recu=montant_recu,
    )
    for pk, quantite in panier.items():
        prelever_fefo(medicaments[pk], quantite, vente, vendeur)
        LigneVente.objects.create(
            vente=vente,
            medicament=medicaments[pk],
            quantite=quantite,
            prix_unitaire=medicaments[pk].prix_vente,
        )
    return vente


@transaction.atomic
def annuler_vente(vente, motif, pharmacien):
    """RG-19 : annulation entière, avec retour des quantités dans leurs lots."""
    exiger_pharmacien(pharmacien)
    motif = motif.strip()
    if not motif:
        raise ErreurMetier("Le motif d'annulation est obligatoire.", "motif")
    vente = Vente.objects.select_for_update().get(pk=vente.pk)
    if vente.annulee:
        raise ErreurMetier("Cette vente est déjà annulée.")
    vente.statut = StatutVente.ANNULEE
    vente.motif_annulation = motif
    vente.date_annulation = timezone.now()
    vente.annulee_par = pharmacien
    vente.save()
    reintegrer(vente, pharmacien)
    journaliser(pharmacien, Action.ANNULATION_VENTE, vente.numero, motif)
    return vente
