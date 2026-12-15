from django.shortcuts import render
from django.utils import timezone

from catalogue.models import Medicament
from config.commun import debut_du_jour
from stock.services import lots_a_surveiller
from ventes.models import Vente


def accueil(request):
    jour = timezone.localdate()
    ventes = Vente.objects.visibles_par(request.user).filter(date_heure__gte=debut_du_jour(jour))
    lots = lots_a_surveiller()
    contexte = {
        "jour": jour,
        "bilan": ventes.bilan(),
        "stock_faible": Medicament.objects.en_alerte().count(),
        "lots_proches": lots.filter(date_peremption__gte=jour).count(),
        "lots_perimes": lots.filter(date_peremption__lt=jour).count(),
        "dernieres": ventes.avec_total().select_related("vendeur")[:8],
    }
    return render(request, "accueil.html", contexte)
