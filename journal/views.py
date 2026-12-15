from django import forms
from django.shortcuts import render

from comptes.models import Utilisateur
from config.commun import PeriodeForm, paginer, pharmacien_requis

from .models import JournalAction


class JournalForm(PeriodeForm):
    utilisateur = forms.ModelChoiceField(
        Utilisateur.objects.all(), required=False, empty_label="Tous"
    )


@pharmacien_requis
def journal(request):
    form = JournalForm(request.GET)
    actions = JournalAction.objects.select_related("utilisateur")
    if form.is_valid():
        actions = form.filtrer_periode(actions)
        if form.cleaned_data["utilisateur"]:
            actions = actions.filter(utilisateur=form.cleaned_data["utilisateur"])
    return render(request, "journal.html", {"form": form, "page": paginer(request, actions)})
