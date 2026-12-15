"""Éléments partagés par tous les modules."""

import datetime
import unicodedata
from functools import wraps

from django import forms
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import models
from django.utils import timezone

PAGE_SIZE = 25


class ErreurMetier(Exception):
    """Règle de gestion non respectée. `champ` désigne le champ en cause."""

    def __init__(self, message, champ=None):
        super().__init__(message)
        self.message = message
        self.champ = champ


class InsertionSeuleQuerySet(models.QuerySet):
    def _refuser(self, *args, **kwargs):
        raise ErreurMetier("Cet enregistrement n'est ni modifiable ni supprimable.")

    update = delete = bulk_update = _refuser


class InsertionSeule(models.Model):
    """Enregistrement jamais modifié ni supprimé (RG-05, RG-25)."""

    objects = InsertionSeuleQuerySet.as_manager()

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise ErreurMetier("Cet enregistrement n'est pas modifiable.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ErreurMetier("Cet enregistrement n'est pas supprimable.")


def pharmacien_requis(view):
    """Répond 403 à un vendeur. La connexion est contrôlée par le middleware."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.est_pharmacien:
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return wrapper


def exiger_pharmacien(utilisateur):
    if not (utilisateur.actif and utilisateur.est_pharmacien):
        raise ErreurMetier("Cette opération est réservée au pharmacien.")


def normaliser(texte):
    """Minuscules sans accents, pour que « paracetamol » trouve « Paracétamol »."""
    decompose = unicodedata.normalize("NFKD", texte or "")
    return "".join(c for c in decompose if not unicodedata.combining(c)).lower().strip()


def paginer(request, queryset):
    return Paginator(queryset, PAGE_SIZE).get_page(request.GET.get("page"))


class DateInput(forms.DateInput):
    input_type = "date"

    def __init__(self, **kwargs):
        super().__init__(format="%Y-%m-%d", **kwargs)


class PeriodeForm(forms.Form):
    du = forms.DateField(label="Du", required=False, widget=DateInput())
    au = forms.DateField(label="Au", required=False, widget=DateInput())

    def clean(self):
        data = super().clean()
        if data.get("du") and data.get("au") and data["du"] > data["au"]:
            self.add_error("au", "La date de fin doit suivre la date de début.")
        return data

    def filtrer_periode(self, queryset):
        data = self.cleaned_data
        if data.get("du"):
            queryset = queryset.filter(date_heure__gte=debut_du_jour(data["du"]))
        if data.get("au") and data["au"] < datetime.date.max:
            lendemain = data["au"] + datetime.timedelta(days=1)
            queryset = queryset.filter(date_heure__lt=debut_du_jour(lendemain))
        return queryset


def debut_du_jour(jour):
    return timezone.make_aware(datetime.datetime.combine(jour, datetime.time.min))


def pharmacie(request):
    return {
        "PHARMACIE_NOM": settings.PHARMACIE_NOM,
        "PHARMACIE_ADRESSE": settings.PHARMACIE_ADRESSE,
        "SESSION_SECONDES": settings.SESSION_COOKIE_AGE,
    }
