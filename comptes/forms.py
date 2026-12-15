from django import forms
from django.contrib.auth.password_validation import validate_password

from .models import Utilisateur


class ConnexionForm(forms.Form):
    identifiant = forms.CharField(
        max_length=50, widget=forms.TextInput(attrs={"autofocus": True, "autocomplete": "username"})
    )
    mot_de_passe = forms.CharField(
        max_length=128,
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )


class MotDePasseForm(forms.Form):
    mot_de_passe = forms.CharField(
        max_length=128,
        strip=False,
        help_text="8 caractères au minimum.",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        validators=[validate_password],
    )


class UtilisateurForm(MotDePasseForm, forms.ModelForm):
    field_order = ["identifiant", "prenom", "nom", "role", "mot_de_passe"]

    class Meta:
        model = Utilisateur
        fields = ["identifiant", "prenom", "nom", "role"]

    def clean_identifiant(self):
        return self.cleaned_data["identifiant"].lower()
