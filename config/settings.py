"""Configuration de l'application.

Les valeurs propres à chaque installation viennent des variables d'environnement :
fichier .env sur un poste, réglages du service chez un hébergeur.
"""

import os
import socket
import sys
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_env(path):
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


_load_env(BASE_DIR / ".env")

SECRET_KEY = os.environ.get("SECRET_KEY", "")
if not SECRET_KEY and sys.argv[1:2] == ["collectstatic"]:
    SECRET_KEY = "construction"  # simple copie de fichiers, la clé ne protège rien ici
if not SECRET_KEY:
    raise ImproperlyConfigured(
        "SECRET_KEY absente : lancez demarrer.py ou créez le fichier .env."
    )
DEBUG = os.environ.get("DEBUG", "0") == "1"
# 1 : application en ligne, derrière le serveur HTTPS de l'hébergeur.
HEBERGEMENT = os.environ.get("HEBERGEMENT", "0") == "1"


def _local_hosts():
    """Noms et adresses de ce poste, pour l'accès depuis le réseau local."""
    name = socket.gethostname()
    try:
        addresses = socket.gethostbyname_ex(name)[2]
    except OSError:
        addresses = []
    return ["localhost", "127.0.0.1", name, *addresses]


ALLOWED_HOSTS = _local_hosts() + [
    h.strip() for h in os.environ.get("HOTES", "").split(",") if h.strip()
]
# Domaine attribué par l'hébergeur (Render, Railway).
for _nom in ("RENDER_EXTERNAL_HOSTNAME", "RAILWAY_PUBLIC_DOMAIN"):
    if os.environ.get(_nom):
        ALLOWED_HOSTS.append(os.environ[_nom])

if HEBERGEMENT:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 30 * 24 * 3600
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

PHARMACIE_NOM = "Pharmacie Saint-Pierre"
PHARMACIE_ADRESSE = "PK 17, Douala"

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "config",
    "comptes",
    "journal",
    "catalogue",
    "stock",
    "ventes",
    "tableau_de_bord",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.auth.middleware.LoginRequiredMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "comptes.middleware.SessionActivityMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "config.commun.pharmacie",
            ],
            "builtins": [
                "django.templatetags.static",
                "config.templatetags.formats",
            ],
        },
    },
]

if os.environ.get("DATABASE_URL"):
    # Adresse complète de la base, fournie par l'hébergeur.
    DATABASES = {
        "default": dj_database_url.parse(
            os.environ["DATABASE_URL"], conn_max_age=600, conn_health_checks=True
        )
    }
    if DATABASES["default"]["ENGINE"].endswith("postgresql"):
        # Erreur claire plutôt qu'une attente sans fin si la base ne répond pas.
        DATABASES["default"].setdefault("OPTIONS", {}).setdefault("connect_timeout", 15)
elif os.environ.get("BASE", "sqlite") == "postgresql":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ.get("DB_NOM", "pharmacie"),
            "USER": os.environ.get("DB_UTILISATEUR", "pharmacie"),
            "PASSWORD": os.environ.get("DB_MOT_DE_PASSE", ""),
            "HOST": os.environ.get("DB_HOTE", "127.0.0.1"),
            "PORT": os.environ.get("DB_PORT", "5432"),
        }
    }
else:
    # IMMEDIATE : une seule transaction d'écriture à la fois. C'est ce qui
    # remplace, sous SQLite, le verrouillage des lots exigé par RG-16.
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "pharmacie.sqlite3",
            "OPTIONS": {
                "transaction_mode": "IMMEDIATE",
                "timeout": 20,
                "init_command": "PRAGMA journal_mode=WAL;",
            },
            "TEST": {"NAME": BASE_DIR / "test.sqlite3"},
        }
    }

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_USER_MODEL = "comptes.Utilisateur"
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]
LOGIN_URL = "connexion"
if sys.argv[1:2] == ["test"]:
    # Hachage rapide, pour les tests seulement.
    PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# RG-23 : fermeture après 15 minutes sans activité (voir comptes/middleware.py).
SESSION_COOKIE_AGE = 15 * 60
SESSION_EXPIRE_AT_BROWSER_CLOSE = True

LANGUAGE_CODE = "fr"
TIME_ZONE = "Africa/Douala"
USE_I18N = True
USE_TZ = True

# WhiteNoise sert les fichiers statiques, sans serveur web séparé.
STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"  # rempli par collectstatic
STATIC_ROOT.mkdir(exist_ok=True)
WHITENOISE_USE_FINDERS = True  # fonctionne aussi sans collectstatic (poste local)
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"simple": {"format": "{asctime} {levelname} {name} {message}", "style": "{"}},
    "handlers": {
        "fichier": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": LOG_DIR / "application.log",
            "maxBytes": 5 * 1024 * 1024,
            "backupCount": 9,
            "encoding": "utf-8",
            "delay": True,
            "formatter": "simple",
        },
        "console": {"class": "logging.StreamHandler", "formatter": "simple"},
    },
    # En ligne, le disque est effacé à chaque redémarrage : l'hébergeur garde la console.
    "root": {"handlers": ["console" if HEBERGEMENT else "fichier"], "level": "WARNING"},
}
