from django.urls import include, path

from tableau_de_bord.views import accueil

urlpatterns = [
    path("", accueil, name="accueil"),
    path("", include("comptes.urls")),
    path("", include("catalogue.urls")),
    path("stock/", include("stock.urls")),
    path("ventes/", include("ventes.urls")),
    path("journal/", include("journal.urls")),
]
