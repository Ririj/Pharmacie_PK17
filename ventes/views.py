from django.contrib import messages
from django.contrib.sessions.models import Session
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from catalogue.models import Medicament
from config.commun import ErreurMetier, paginer, pharmacien_requis

from . import panier, services
from .forms import AnnulationForm, HistoriqueForm, PaiementForm
from .models import Vente

MAX_RESULTATS = 20


@require_GET
def nouvelle(request):
    return _ecran_vente(request)


def _ecran_vente(request, form=None):
    contexte = {"panier": panier.contenu(request.session), "form": form}
    return render(request, "ventes/nouvelle.html", contexte)


@require_GET
def recherche(request):
    texte = request.GET.get("q", "").strip()
    medicaments = Medicament.objects.vendables().rechercher(texte)[:MAX_RESULTATS] if texte else []
    resultats = [
        {
            "id": m.pk,
            "code": m.code,
            "nom": m.nom_commercial,
            "forme": m.forme,
            "dosage": m.dosage,
            "prix_vente": m.prix_vente,
            "stock_disponible": m.disponible,
        }
        for m in medicaments
    ]
    return JsonResponse(resultats, safe=False)


@require_POST
def modifier_panier(request):
    erreur = None
    try:
        panier.modifier(
            request.session,
            request.POST.get("action"),
            request.POST.get("medicament"),
            request.POST.get("quantite", 1),
        )
    except ErreurMetier as exc:
        erreur = exc.message
    donnees = {**panier.contenu(request.session), "erreur": erreur}
    return JsonResponse(donnees, status=400 if erreur else 200)


@require_POST
def valider(request):
    form = PaiementForm(request.POST)
    if form.is_valid():
        try:
            vente = _valider_une_seule_fois(request, form.cleaned_data)
        except ErreurMetier as erreur:
            form.add_error(erreur.champ, erreur.message)
        else:
            return redirect(f"{reverse('vente', args=[vente.pk])}?confirmation=1")
    return _ecran_vente(request, form)


@transaction.atomic
def _valider_une_seule_fois(request, paiement):
    """Un double clic envoie deux fois le même panier. La session est verrouillée
    et relue : la seconde requête trouve un panier vide et ne vend rien."""
    Session.objects.select_for_update().filter(pk=request.session.session_key).first()
    contenu = panier.lire(request.session.load())
    vente = services.valider_vente(contenu, vendeur=request.user, **paiement)
    panier.vider(request.session)
    request.session.save()
    return vente


def historique(request):
    form = HistoriqueForm(request.GET, utilisateur=request.user)
    ventes = Vente.objects.visibles_par(request.user)
    if form.is_valid():
        data = form.cleaned_data
        ventes = form.filtrer_periode(ventes)
        if data["numero"]:
            ventes = ventes.filter(numero__icontains=data["numero"])
        if data.get("vendeur"):
            ventes = ventes.filter(vendeur=data["vendeur"])
    contexte = {
        "form": form,
        "bilan": ventes.bilan(),
        "page": paginer(request, ventes.avec_total().select_related("vendeur")),
    }
    return render(request, "ventes/historique.html", contexte)


def _vente_visible(request, pk):
    vente = get_object_or_404(
        Vente.objects.select_related("vendeur", "annulee_par").prefetch_related(
            "lignes__medicament"
        ),
        pk=pk,
    )
    if not request.user.est_pharmacien and vente.vendeur_id != request.user.pk:
        raise PermissionDenied
    return vente


def detail(request, pk):
    contexte = {
        "vente": _vente_visible(request, pk),
        "confirmation": "confirmation" in request.GET,
    }
    return render(request, "ventes/detail.html", contexte)


def recu(request, pk):
    return render(request, "ventes/recu.html", {"vente": _vente_visible(request, pk)})


@pharmacien_requis
def annuler(request, pk):
    vente = _vente_visible(request, pk)
    if vente.annulee:
        messages.error(request, "Cette vente est déjà annulée.")
        return redirect("vente", pk)
    form = AnnulationForm(request.POST or None)
    if form.is_valid():
        try:
            services.annuler_vente(vente, form.cleaned_data["motif"], request.user)
            messages.success(request, "Vente annulée : les quantités sont revenues en stock.")
        except ErreurMetier as erreur:
            messages.error(request, erreur.message)
        return redirect("vente", pk)
    return render(request, "ventes/annuler.html", {"vente": vente, "form": form})
