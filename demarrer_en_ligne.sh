#!/usr/bin/env bash
# Démarrage chez l'hébergeur : met la base à jour, crée les premiers comptes, lance le serveur.
set -o errexit
export PYTHONUNBUFFERED=1
echo "Préparation de l'application..."
export HEBERGEMENT="${HEBERGEMENT:-1}"
if [ -z "$SECRET_KEY" ]; then
  # Clé provisoire : les utilisateurs devront se reconnecter après chaque redémarrage.
  SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(60))')"
  export SECRET_KEY
fi
python manage.py initialiser
# python -m : fonctionne même si le dossier des commandes installées n'est pas dans PATH.
exec python -m gunicorn config.wsgi --bind "0.0.0.0:${PORT:-8000}" --workers "${WEB_CONCURRENCY:-2}" --threads 4 --access-logfile -
