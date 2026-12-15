from django.urls import path

from . import views

urlpatterns = [
    path("", views.historique, name="historique"),
    path("nouvelle/", views.nouvelle, name="vente_nouvelle"),
    path("recherche/", views.recherche, name="vente_recherche"),
    path("panier/", views.modifier_panier, name="vente_panier"),
    path("valider/", views.valider, name="vente_valider"),
    path("<int:pk>/", views.detail, name="vente"),
    path("<int:pk>/recu/", views.recu, name="vente_recu"),
    path("<int:pk>/annuler/", views.annuler, name="vente_annuler"),
]
