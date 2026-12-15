from django.urls import path

from . import views

urlpatterns = [
    path("entrees/nouvelle/", views.entree, name="entree"),
    path("sorties/nouvelle/", views.sortie, name="sortie"),
    path("mouvements/", views.mouvements, name="mouvements"),
    path("alertes/", views.alertes, name="alertes"),
]
