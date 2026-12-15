#!/usr/bin/env bash
# Démarrage chez l'hébergeur : met la base à jour, crée les premiers comptes, lance le serveur.
set -o errexit
python manage.py migrate --noinput
python manage.py initialiser
python manage.py clearsessions
exec gunicorn config.wsgi --bind "0.0.0.0:${PORT:-8000}" --workers 2 --threads 4 --access-logfile -
