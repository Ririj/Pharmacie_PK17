"""Lance les tests Django du dossier verifications avec la commande unittest standard.

Certains hébergeurs exécutent « python -m unittest discover -s tests ». Les tests tournent
dans un processus séparé, sur une base SQLite temporaire : jamais sur la base en ligne.
"""

import os
import secrets
import subprocess
import sys
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
REGLAGES = ("DATABASE_URL", "BASE", "HEBERGEMENT", "DEBUG")


class ApplicationTests(unittest.TestCase):
    @unittest.skipIf("DJANGO_SETTINGS_MODULE" in os.environ and "test" in sys.argv[1:2],
                     "déjà lancé par manage.py test")  # fmt: skip
    def test_application(self):
        env = {**os.environ, **dict.fromkeys(REGLAGES, "")}
        env.update(SECRET_KEY=secrets.token_urlsafe(60), BASE="sqlite", PYTHONIOENCODING="utf-8")
        resultat = subprocess.run(
            [sys.executable, "manage.py", "test", "verifications", "--noinput"],
            cwd=RACINE, env=env, capture_output=True, encoding="utf-8", errors="replace",
        )  # fmt: skip
        self.assertEqual(resultat.returncode, 0, resultat.stdout + resultat.stderr)
