from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_not_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from config.commun import ErreurMetier, pharmacien_requis

from . import services
from .forms import ConnexionForm, MotDePasseForm, UtilisateurForm
from .models import Utilisateur


@login_not_required
def connexion(request):
    if request.user.is_authenticated:
        return redirect("accueil")
    form = ConnexionForm(request.POST or None)
    if form.is_valid():
        user = services.authentifier(**form.cleaned_data)
        if user:
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            return redirect("accueil")
        form.add_error(None, "Identifiant ou mot de passe incorrect")
    return render(request, "comptes/connexion.html", {"form": form})


@require_POST
def deconnexion(request):
    logout(request)
    return redirect("connexion")


@pharmacien_requis
def liste(request):
    return render(request, "comptes/liste.html", {"comptes": Utilisateur.objects.all()})


@pharmacien_requis
def nouveau(request):
    form = UtilisateurForm(request.POST or None)
    if form.is_valid():
        compte = services.creer_compte(request.user, **form.cleaned_data)
        messages.success(request, f"Compte « {compte.identifiant} » créé.")
        return redirect("utilisateurs")
    contexte = {
        "form": form,
        "titre": "Nouveau compte",
        "bouton": "Créer le compte",
        "retour": "utilisateurs",
    }
    return render(request, "formulaire.html", contexte)


@require_POST
@pharmacien_requis
def action(request, pk, action):
    compte = get_object_or_404(Utilisateur, pk=pk)
    simples = {
        "desactiver": (services.desactiver, "désactivé"),
        "reactiver": (services.reactiver, "réactivé"),
        "debloquer": (services.debloquer, "débloqué"),
    }
    if action in simples:
        service, resultat = simples[action]
        try:
            service(compte, request.user)
            messages.success(request, f"Compte « {compte.identifiant} » {resultat}.")
        except ErreurMetier as erreur:
            messages.error(request, erreur.message)
    elif action == "reinitialiser":
        form = MotDePasseForm(request.POST)
        if form.is_valid():
            services.reinitialiser(compte, request.user, form.cleaned_data["mot_de_passe"])
            if compte == request.user:
                update_session_auth_hash(request, compte)
            messages.success(request, f"Mot de passe de « {compte.identifiant} » modifié.")
        else:
            messages.error(request, " ".join(form.errors["mot_de_passe"]))
    else:
        raise Http404
    return redirect("utilisateurs")
