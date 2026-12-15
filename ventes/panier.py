"""Panier conservé dans la session, sous la forme {"id": quantité}."""

from catalogue.models import Medicament
from config.commun import ErreurMetier

CLE = "panier"


def lire(session):
    return {int(pk): quantite for pk, quantite in session.get(CLE, {}).items()}


def _ecrire(session, panier):
    session[CLE] = {str(pk): quantite for pk, quantite in panier.items()}


def vider(session):
    _ecrire(session, {})


def modifier(session, action, medicament_id, quantite):
    """Applique une action ; contrôle le stock à chaque ajout ou changement (V-03)."""
    if action == "vider":
        return vider(session)
    panier = lire(session)
    try:
        pk = int(medicament_id)
    except (TypeError, ValueError):
        raise ErreurMetier("Médicament inconnu.")
    if action == "retirer":
        panier.pop(pk, None)
        return _ecrire(session, panier)
    if action not in ("ajouter", "modifier"):
        raise ErreurMetier("Action inconnue.")

    try:
        quantite = int(quantite)
    except (TypeError, ValueError):
        quantite = 0
    if quantite <= 0:
        raise ErreurMetier("La quantité doit être un entier strictement positif.")
    if action == "ajouter":
        quantite += panier.get(pk, 0)
    medicament = Medicament.objects.avec_stock().filter(pk=pk, actif=True).first()
    if medicament is None:
        raise ErreurMetier("Ce médicament n'est plus en vente.")
    if quantite > medicament.disponible:
        raise ErreurMetier(f"Stock insuffisant : {medicament.disponible} unité(s) disponible(s)")
    panier[pk] = quantite
    _ecrire(session, panier)


def contenu(session):
    """Panier prêt à afficher, avec sous-totaux et total (V-04)."""
    panier = lire(session)
    medicaments = Medicament.objects.avec_stock().in_bulk(panier)
    lignes = [
        {
            "id": pk,
            "nom": medicaments[pk].nom_commercial,
            "detail": f"{medicaments[pk].forme}, {medicaments[pk].dosage}",
            "prix": medicaments[pk].prix_vente,
            "quantite": quantite,
            "disponible": medicaments[pk].disponible,
            "sous_total": medicaments[pk].prix_vente * quantite,
        }
        for pk, quantite in panier.items()
        if pk in medicaments
    ]
    return {"lignes": lignes, "total": sum(ligne["sous_total"] for ligne in lignes)}
