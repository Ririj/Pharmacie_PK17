from django import forms
from django.utils import timezone

from catalogue.models import Medicament
from config.commun import DateInput, PeriodeForm

from .models import Lot, MotifSortie, TypeMouvement

FILTRABLE = {"data-filtrable": ""}


class MedicamentField(forms.ModelChoiceField):
    def label_from_instance(self, medicament):
        return f"{medicament} - {medicament.code}"


class LotField(forms.ModelChoiceField):
    def label_from_instance(self, lot):
        return (
            f"{lot.medicament} - {lot.medicament.code} | lot {lot.numero_lot} | "
            f"{'périmé le' if lot.est_perime else 'péremption'} "
            f"{lot.date_peremption:%d/%m/%Y} | reste {lot.quantite_restante}"
        )


class EntreeForm(forms.Form):
    medicament = MedicamentField(
        Medicament.objects.filter(actif=True),
        label="Médicament",
        widget=forms.Select(attrs=FILTRABLE),
    )
    numero_lot = forms.CharField(label="N° de lot", max_length=50)
    date_peremption = forms.DateField(label="Date de péremption", widget=DateInput())
    quantite = forms.IntegerField(label="Quantité", min_value=1, max_value=1_000_000)
    date_reception = forms.DateField(
        label="Date de réception", initial=timezone.localdate, widget=DateInput()
    )
    fournisseur = forms.CharField(max_length=120, required=False, help_text="Facultatif.")
    ref_bon_livraison = forms.CharField(
        label="N° de bon de livraison", max_length=60, required=False, help_text="Facultatif."
    )


class SortieForm(forms.Form):
    lot = LotField(
        Lot.objects.filter(quantite_restante__gt=0)
        .select_related("medicament")
        .order_by("medicament__nom_commercial", "date_peremption"),
        label="Médicament et lot",
        widget=forms.Select(attrs=FILTRABLE),
    )
    quantite = forms.IntegerField(label="Quantité", min_value=1, max_value=1_000_000)
    motif = forms.ChoiceField(choices=[("", "---------"), *MotifSortie.choices])


class MouvementsForm(PeriodeForm):
    q = forms.CharField(
        label="Médicament",
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Nom, code ou DCI", "type": "search"}),
    )
    type = forms.ChoiceField(choices=[("", "Tous"), *TypeMouvement.choices], required=False)
    field_order = ["q", "type", "du", "au"]
