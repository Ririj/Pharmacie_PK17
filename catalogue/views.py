from django import forms
from django.contrib import messages
from django.db.models import Count, ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from config.commun import ErreurMetier, paginer, pharmacien_requis

from . import services
from .models import Categorie, Medicament


class MedicamentForm(forms.ModelForm):
    class Meta:
        model = Medicament
        fields = [
            "code", "nom_commercial", "dci", "forme", "dosage",
            "categorie", "prix_achat", "prix_vente", "seuil_alerte",
        ]  # fmt: skip

    def clean_code(self):
        return self.cleaned_data["code"].upper()


class CategorieForm(forms.ModelForm):
    class Meta:
        model = Categorie
        fields = ["libelle"]


class RechercheForm(forms.Form):
    q = forms.CharField(
        label="Recherche",
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Nom, code ou DCI", "type": "search"}),
    )
    categorie = forms.ModelChoiceField(
        Categorie.objects.all(), label="Catégorie", required=False, empty_label="Toutes"
    )


def liste(request):
    form = RechercheForm(request.GET)
    medicaments = Medicament.objects.avec_stock().select_related("categorie")
    if form.is_valid():
        medicaments = medicaments.rechercher(form.cleaned_data["q"])
        if form.cleaned_data["categorie"]:
            medicaments = medicaments.filter(categorie=form.cleaned_data["categorie"])
    contexte = {"form": form, "page": paginer(request, medicaments)}
    return render(request, "catalogue/liste.html", contexte)


def fiche(request, pk):
    medicament = get_object_or_404(
        Medicament.objects.avec_stock().select_related("categorie"), pk=pk
    )
    contexte = {
        "medicament": medicament,
        "lots": medicament.lots.order_by("date_peremption", "id"),
    }
    return render(request, "catalogue/fiche.html", contexte)


@pharmacien_requis
def nouveau(request):
    return _formulaire(request, None)


@pharmacien_requis
def modifier(request, pk):
    return _formulaire(request, get_object_or_404(Medicament, pk=pk))


def _formulaire(request, medicament):
    titre = f"Modifier {medicament}" if medicament else "Nouveau médicament"
    form = MedicamentForm(request.POST or None, instance=medicament)
    if form.is_valid():
        medicament = services.enregistrer(form, request.user)
        messages.success(request, "Médicament enregistré.")
        return redirect("medicament", medicament.pk)
    contexte = {
        "form": form,
        "titre": titre,
        "bouton": "Enregistrer",
        "retour": "medicaments",
    }
    return render(request, "formulaire.html", contexte)


@require_POST
@pharmacien_requis
def statut(request, pk):
    get_object_or_404(Medicament, pk=pk)
    medicament = services.basculer_statut(pk, request.user)
    messages.success(request, f"Médicament {'réactivé' if medicament.actif else 'désactivé'}.")
    return redirect("medicament", pk)


@require_POST
@pharmacien_requis
def supprimer(request, pk):
    get_object_or_404(Medicament, pk=pk)
    try:
        services.supprimer(pk, request.user)
    except ErreurMetier as erreur:
        messages.error(request, erreur.message)
        return redirect("medicament", pk)
    messages.success(request, "Médicament supprimé.")
    return redirect("medicaments")


@pharmacien_requis
def categories(request):
    form = CategorieForm(request.POST or None)
    if form.is_valid():
        form.save()
        messages.success(request, "Catégorie créée.")
        return redirect("categories")
    contexte = {
        "form": form,
        "categories": Categorie.objects.annotate(nombre=Count("medicaments")),
    }
    return render(request, "catalogue/categories.html", contexte)


@pharmacien_requis
def categorie_modifier(request, pk):
    form = CategorieForm(request.POST or None, instance=get_object_or_404(Categorie, pk=pk))
    if form.is_valid():
        form.save()
        messages.success(request, "Catégorie renommée.")
        return redirect("categories")
    contexte = {
        "form": form,
        "titre": "Renommer la catégorie",
        "bouton": "Renommer",
        "retour": "categories",
    }
    return render(request, "formulaire.html", contexte)


@require_POST
@pharmacien_requis
def categorie_supprimer(request, pk):
    try:
        get_object_or_404(Categorie, pk=pk).delete()
        messages.success(request, "Catégorie supprimée.")
    except ProtectedError:
        messages.error(
            request, "Suppression refusée : des médicaments sont rattachés à cette catégorie."
        )
    return redirect("categories")
