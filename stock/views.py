from django.contrib import messages
from django.shortcuts import redirect, render

from catalogue.models import Medicament
from config.commun import ErreurMetier, paginer, pharmacien_requis

from . import services
from .forms import EntreeForm, MouvementsForm, SortieForm
from .models import MouvementStock


def entree(request):
    form = EntreeForm(request.POST or None, initial={"medicament": request.GET.get("medicament")})
    if form.is_valid():
        try:
            lot = services.enregistrer_entree(auteur=request.user, **form.cleaned_data)
        except ErreurMetier as erreur:
            form.add_error(erreur.champ, erreur.message)
        else:
            messages.success(
                request,
                f"Entrée enregistrée : lot {lot.numero_lot}, {lot.quantite_restante} unité(s) en stock.",
            )
            return redirect("medicament", lot.medicament_id)
    return _formulaire(request, form, "Entrée de stock", "Enregistrer l'entrée")


@pharmacien_requis
def sortie(request):
    form = SortieForm(request.POST or None, initial={"lot": request.GET.get("lot")})
    if form.is_valid():
        lot = form.cleaned_data["lot"]
        try:
            services.enregistrer_sortie(auteur=request.user, **form.cleaned_data)
        except ErreurMetier as erreur:
            form.add_error(erreur.champ, erreur.message)
        else:
            messages.success(request, f"Sortie enregistrée sur le lot {lot.numero_lot}.")
            return redirect("medicament", lot.medicament_id)
    return _formulaire(
        request, form, "Sortie manuelle", "Enregistrer la sortie",
        confirmation="Enregistrer cette sortie ? Un mouvement de stock ne peut pas être supprimé.",
    )  # fmt: skip


def _formulaire(request, form, titre, bouton, confirmation=""):
    contexte = {
        "form": form,
        "titre": titre,
        "bouton": bouton,
        "retour": "alertes",
        "confirmation": confirmation,
    }
    return render(request, "formulaire.html", contexte)


@pharmacien_requis
def mouvements(request):
    form = MouvementsForm(request.GET)
    liste = MouvementStock.objects.select_related("lot__medicament", "utilisateur", "vente")
    if form.is_valid():
        data = form.cleaned_data
        liste = form.filtrer_periode(liste)
        if data["q"]:
            liste = liste.filter(lot__medicament__in=Medicament.objects.rechercher(data["q"]))
        if data["type"]:
            liste = liste.filter(type=data["type"])
    return render(
        request, "stock/mouvements.html", {"form": form, "page": paginer(request, liste)}
    )


def alertes(request):
    contexte = {
        "medicaments": Medicament.objects.en_alerte(),
        "lots": services.lots_a_surveiller(),
    }
    return render(request, "stock/alertes.html", contexte)
