"""Seul endroit où la quantité d'un lot change. Chaque changement crée un mouvement.

Ordre de verrouillage commun à toutes les opérations : médicaments, puis lots.
"""

from django.db import transaction
from django.utils import timezone

from catalogue.models import Medicament
from config.commun import ErreurMetier, exiger_pharmacien
from journal.models import Action
from journal.services import journaliser

from .models import DELAI_PEREMPTION, Lot, MotifSortie, MouvementStock, TypeMouvement


def _exiger_quantite(quantite):
    if not isinstance(quantite, int) or quantite <= 0:
        raise ErreurMetier("La quantité doit être un entier strictement positif.", "quantite")


def verrouiller_medicaments(ids):
    """Verrouille dans l'ordre des id, pour éviter tout interblocage."""
    return {
        m.pk: m for m in Medicament.objects.select_for_update().filter(pk__in=ids).order_by("pk")
    }


def _appliquer(lot, type_mouvement, quantite, utilisateur, vente=None, motif=""):
    mouvement = MouvementStock(
        lot=lot,
        type=type_mouvement,
        quantite=quantite,
        utilisateur=utilisateur,
        vente=vente,
        motif=motif[:250],
    )
    lot.quantite_restante += mouvement.variation
    lot.save(update_fields=["quantite_restante"])
    mouvement.save()
    return mouvement


@transaction.atomic
def enregistrer_entree(
    medicament, numero_lot, date_peremption, quantite, date_reception, auteur,
    fournisseur="", ref_bon_livraison="",
):  # fmt: skip
    """RG-07 : crée le lot, ou complète le lot de même numéro."""
    _exiger_quantite(quantite)
    numero_lot = numero_lot.strip().upper()
    if not numero_lot:
        raise ErreurMetier("Le numéro de lot est obligatoire.", "numero_lot")
    if date_reception > timezone.localdate():
        raise ErreurMetier("La date de réception ne peut pas être future.", "date_reception")
    if date_peremption <= date_reception:
        raise ErreurMetier(
            "La date de péremption doit être postérieure à la date de réception.",
            "date_peremption",
        )
    medicament = verrouiller_medicaments([medicament.pk])[medicament.pk]
    if not medicament.actif:
        raise ErreurMetier("Ce médicament est désactivé.", "medicament")

    lot = Lot.objects.select_for_update().filter(medicament=medicament, numero_lot=numero_lot).first()
    if lot is None:
        lot = Lot.objects.create(
            medicament=medicament,
            numero_lot=numero_lot,
            date_peremption=date_peremption,
            quantite_initiale=quantite,
            quantite_restante=0,
            date_reception=date_reception,
            fournisseur=fournisseur,
            ref_bon_livraison=ref_bon_livraison,
        )
    elif lot.date_peremption != date_peremption:
        raise ErreurMetier(
            f"Le lot {numero_lot} existe déjà avec la date de péremption "
            f"{lot.date_peremption:%d/%m/%Y}. Saisissez la même date ou vérifiez le numéro.",
            "date_peremption",
        )
    # Conservé sur le mouvement : un lot complété peut avoir plusieurs livraisons.
    details = []
    if fournisseur:
        details.append(f"Fournisseur : {fournisseur}")
    if ref_bon_livraison:
        details.append(f"Bon : {ref_bon_livraison}")
    _appliquer(lot, TypeMouvement.ENTREE, quantite, auteur, motif=" ; ".join(details))
    return lot


@transaction.atomic
def enregistrer_sortie(lot, quantite, motif, auteur):
    """RG-11."""
    exiger_pharmacien(auteur)
    _exiger_quantite(quantite)
    if motif not in MotifSortie.values:
        raise ErreurMetier("Choisissez un motif dans la liste.", "motif")
    verrouiller_medicaments([lot.medicament_id])
    lot = Lot.objects.select_for_update().get(pk=lot.pk)
    if quantite > lot.quantite_restante:
        raise ErreurMetier(
            f"Quantité trop élevée : il reste {lot.quantite_restante} unité(s) dans ce lot.",
            "quantite",
        )
    mouvement = _appliquer(lot, TypeMouvement.SORTIE_MANUELLE, quantite, auteur, motif=motif)
    journaliser(
        auteur,
        Action.SORTIE_MANUELLE,
        f"{lot.medicament.code} - lot {lot.numero_lot}",
        f"{quantite} unité(s), motif : {mouvement.motif_affiche}",
    )
    return mouvement


def prelever_fefo(medicament, quantite, vente, auteur):
    """RG-15 : premier périmé, premier sorti.

    À appeler dans la transaction de la vente, médicament déjà verrouillé.
    """
    _exiger_quantite(quantite)
    lots = list(
        Lot.objects.select_for_update()
        .filter(
            medicament=medicament,
            quantite_restante__gt=0,
            date_peremption__gte=timezone.localdate(),
        )
        .order_by("date_peremption", "id")
    )
    disponible = sum(lot.quantite_restante for lot in lots)
    if quantite > disponible:
        raise ErreurMetier(
            f"{medicament} - Stock insuffisant : {disponible} unité(s) disponible(s)"
        )
    for lot in lots:
        pris = min(quantite, lot.quantite_restante)
        _appliquer(lot, TypeMouvement.VENTE, pris, auteur, vente=vente)
        quantite -= pris
        if quantite == 0:
            break


def reintegrer(vente, auteur):
    """RG-19 : remet les quantités dans les lots d'origine."""
    prelevements = list(
        vente.mouvements.filter(type=TypeMouvement.VENTE).select_related("lot").order_by("lot_id")
    )
    verrouiller_medicaments({m.lot.medicament_id for m in prelevements})
    for prelevement in prelevements:
        lot = Lot.objects.select_for_update().get(pk=prelevement.lot_id)
        _appliquer(
            lot, TypeMouvement.ANNULATION_VENTE, prelevement.quantite, auteur,
            vente=vente, motif=vente.motif_annulation,
        )  # fmt: skip


def lots_a_surveiller():
    """RG-10 : lots non épuisés, périmés ou périmant dans les 60 jours."""
    return (
        Lot.objects.filter(
            quantite_restante__gt=0,
            date_peremption__lte=timezone.localdate() + DELAI_PEREMPTION,
        )
        .select_related("medicament")
        .order_by("date_peremption", "id")
    )
