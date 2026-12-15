from django.urls import path

from . import views

urlpatterns = [
    path("medicaments/", views.liste, name="medicaments"),
    path("medicaments/nouveau/", views.nouveau, name="medicament_nouveau"),
    path("medicaments/<int:pk>/", views.fiche, name="medicament"),
    path("medicaments/<int:pk>/modifier/", views.modifier, name="medicament_modifier"),
    path("medicaments/<int:pk>/statut/", views.statut, name="medicament_statut"),
    path("medicaments/<int:pk>/supprimer/", views.supprimer, name="medicament_supprimer"),
    path("categories/", views.categories, name="categories"),
    path("categories/<int:pk>/modifier/", views.categorie_modifier, name="categorie_modifier"),
    path("categories/<int:pk>/supprimer/", views.categorie_supprimer, name="categorie_supprimer"),
]
