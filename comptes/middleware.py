from django.contrib.sessions.models import Session
from django.utils.cache import add_never_cache_headers


class SessionActivityMiddleware:
    """Prolonge la session à chaque requête (RG-23).

    Seule la date d'expiration est mise à jour. Réécrire toute la session
    (SESSION_SAVE_EVERY_REQUEST) permettrait à une recherche en cours
    d'écraser un panier modifié au même moment.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        add_never_cache_headers(response)
        if request.user.is_authenticated and not request.session.modified:
            Session.objects.filter(pk=request.session.session_key).update(
                expire_date=request.session.get_expiry_date()
            )
        return response
