from django.urls import path

from . import views

urlpatterns = [
    path("connexion/", views.connexion, name="connexion"),
    path("deconnexion/", views.deconnexion, name="deconnexion"),
    path("utilisateurs/", views.liste, name="utilisateurs"),
    path("utilisateurs/nouveau/", views.nouveau, name="utilisateur_nouveau"),
    path("utilisateurs/<int:pk>/<slug:action>/", views.action, name="utilisateur_action"),
]
