from django import forms

from comptes.models import Utilisateur
from config.commun import PeriodeForm

from .models import ModePaiement


class PaiementForm(forms.Form):
    mode_paiement = forms.ChoiceField(
        choices=ModePaiement.choices,
        error_messages={"required": "Choisissez un mode de paiement."},
    )
    montant_recu = forms.IntegerField(
        label="Montant reçu", required=False, min_value=0, max_value=100_000_000
    )
    total_affiche = forms.IntegerField(required=False)


class AnnulationForm(forms.Form):
    motif = forms.CharField(
        label="Motif de l'annulation", max_length=250, widget=forms.Textarea(attrs={"rows": 3})
    )


class HistoriqueForm(PeriodeForm):
    numero = forms.CharField(
        label="N° de vente",
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "ex. 000125", "type": "search"}),
    )
    vendeur = forms.ModelChoiceField(
        Utilisateur.objects.all(), required=False, empty_label="Tous"
    )
    field_order = ["numero", "du", "au", "vendeur"]

    def __init__(self, *args, utilisateur, **kwargs):
        super().__init__(*args, **kwargs)
        if not utilisateur.est_pharmacien:
            del self.fields["vendeur"]
