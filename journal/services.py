from .models import JournalAction


def journaliser(utilisateur, action, objet, detail=""):
    JournalAction.objects.create(
        utilisateur=utilisateur, action=action, objet=str(objet)[:200], detail=detail
    )
