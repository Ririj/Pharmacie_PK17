# Pharmacie Saint-Pierre : gestion des stocks et des ventes

Application web Django : médicaments, lots et péremption (FEFO), ventes, reçus, alertes, comptes
et journal des actions. Elle fonctionne en ligne ou sur un réseau local.

## Mettre en ligne sur Render

Le fichier `render.yaml` décrit tout : le service web et la base PostgreSQL.

1. Créer un compte sur <https://render.com> en se connectant avec GitHub.
2. **New > Blueprint**, puis choisir ce dépôt.
3. Render demande `MOT_DE_PASSE_INITIAL` : saisir un mot de passe personnel (8 caractères minimum).
4. Valider et attendre la fin du déploiement. L'adresse a la forme `https://pharmacie-pk17.onrender.com`.
5. Se connecter avec `pharmacien1`, `vendeur1` ou `vendeur2` et le mot de passe de l'étape 3.
   Changer ensuite les mots de passe dans le menu Administration.

Chaque `git push` sur la branche `main` met le site à jour.

**Limites de l'offre gratuite** : le site s'endort après 15 minutes sans visite (environ une minute
pour se réveiller) et la base gratuite expire 30 jours après sa création. Pour un usage réel,
choisir une base payante.

### Variables d'environnement

| Variable | Rôle |
|---|---|
| `SECRET_KEY` | Clé secrète de Django, longue et aléatoire (créée par Render) |
| `HEBERGEMENT` | `1` en ligne : HTTPS obligatoire, cookies sécurisés, journaux dans la console |
| `DATABASE_URL` | Adresse de la base : `postgresql://utilisateur:motdepasse@hote:5432/base` |
| `MOT_DE_PASSE_INITIAL` | Mot de passe des premiers comptes ; sans effet dès qu'un compte existe. Absent : un mot de passe aléatoire est écrit dans les journaux |
| `DONNEES_DEMO` | `1` : médicaments et ventes fictifs. `0` : base vide avec un seul compte pharmacien |
| `IDENTIFIANT_INITIAL` | Identifiant de ce compte unique (`pharmacien1` par défaut) |
| `HOTES` | Noms de domaine supplémentaires, séparés par des virgules |
| `REINITIALISER_COMPTES` | Par exemple la date du jour : crée de nouveaux mots de passe pour tous les comptes et les écrit dans les journaux, une seule fois par valeur |
| `DEBLOQUER_COMPTE` | Identifiant à débloquer au prochain démarrage ; à retirer ensuite |

### Autre hébergeur

Il faut Python 3.11, une base PostgreSQL et les variables ci-dessus. Commandes :

```
pip install -r requirements.txt
python manage.py collectstatic --noinput
bash demarrer_en_ligne.sh
```

Sans `DATABASE_URL`, les données vont dans un fichier SQLite, perdu à chaque redémarrage chez
les hébergeurs dont le disque est temporaire.

## Utiliser sur un poste Windows

Installer Python 3.11 ou plus récent, puis double-cliquer sur `demarrer.bat`. Le premier lancement
installe les dépendances (Internet nécessaire) et propose de créer le compte du pharmacien ou de
charger la démonstration. Le navigateur s'ouvre sur <http://localhost:8000/>.

Comptes de démonstration en local uniquement :

| Identifiant | Mot de passe | Rôle |
|---|---|---|
| pharmacien1 | Pharma-PK17 | Pharmacien |
| vendeur1 | Vente1-PK17 | Vendeur |
| vendeur2 | Vente2-PK17 | Vendeur |

Ces mots de passe sont publics : ne jamais les garder avec des données réelles.

Pour ouvrir l'accès à un second poste, mettre `ECOUTE=0.0.0.0` dans `.env`, relancer et autoriser
Python dans le pare-feu pour les réseaux privés. Pour PostgreSQL en local, mettre `BASE=postgresql`
et remplir les valeurs `DB_...`.

## Commandes utiles

En local, remplacer `python` par `.venv\Scripts\python.exe`.

| Commande | Effet |
|---|---|
| `python manage.py test` | Lance les tests |
| `python manage.py sauvegarder DOSSIER` | Sauvegarde la base, garde 30 jours |
| `python manage.py debloquer_compte IDENTIFIANT` | Débloque un compte |
| `python manage.py creer_pharmacien` | Crée un compte pharmacien |

## Organisation du code

| Dossier | Contenu |
|---|---|
| `config` | Configuration et éléments communs |
| `comptes` | Connexion, blocage, rôles, gestion des comptes |
| `catalogue` | Médicaments et catégories |
| `stock` | Lots, mouvements, prélèvement FEFO, alertes |
| `ventes` | Panier, validation, historique, reçu, annulation |
| `journal` | Journal des actions, en insertion seule |
| `tableau_de_bord` | Écran d'accueil |
| `templates`, `static` | Pages HTML, styles et scripts |
| `verifications` | Tests automatiques |
| `tests` | Lance ces tests avec `python -m unittest` |

Les règles de gestion sont dans les fichiers `services.py`.
