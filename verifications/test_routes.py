from datetime import timedelta

from django.contrib.sessions.models import Session
from django.test import TestCase
from django.utils import timezone

from catalogue.models import Categorie, Medicament
from comptes.models import Utilisateur
from journal.models import Action, JournalAction
from stock.models import Lot
from ventes.models import Vente
from ventes.services import valider_vente

from .outils import MDP, Donnees, jour


class RouteTests(Donnees, TestCase):
    def setUp(self):
        super().setUp()
        self.vente = valider_vente({self.para.pk: 2}, "ESPECES", self.vendeur)
        self.client.force_login(self.vendeur)

    def panier(self, **donnees):
        return self.client.post("/ventes/panier/", donnees)

    def test_aucune_page_sans_connexion(self):
        self.client.logout()
        for url in ["/", "/medicaments/", "/ventes/", "/ventes/recherche/?q=a", "/journal/"]:
            reponse = self.client.get(url)
            self.assertEqual(reponse.status_code, 302, url)
            self.assertTrue(reponse.url.startswith("/connexion/"))

    def test_droits(self):
        m, v, c = self.para.pk, self.vente.pk, self.categorie.pk
        communes = [
            "/", "/medicaments/", f"/medicaments/{m}/", "/stock/entrees/nouvelle/",
            "/stock/alertes/", "/ventes/", "/ventes/nouvelle/", f"/ventes/{v}/", f"/ventes/{v}/recu/",
        ]  # fmt: skip
        reservees = [
            "/medicaments/nouveau/", f"/medicaments/{m}/modifier/", "/categories/",
            f"/categories/{c}/modifier/", "/stock/sorties/nouvelle/", "/stock/mouvements/",
            f"/ventes/{v}/annuler/", "/utilisateurs/", "/utilisateurs/nouveau/", "/journal/",
        ]  # fmt: skip
        reservees_post = [
            f"/medicaments/{m}/statut/", f"/medicaments/{m}/supprimer/",
            f"/categories/{c}/supprimer/", f"/utilisateurs/{self.pharmacien.pk}/desactiver/",
        ]  # fmt: skip
        for url in communes:
            reponse = self.client.get(url)
            self.assertEqual(reponse.status_code, 200, url)
            self.assertNotContains(reponse, "351")  # prix d'achat (RG-21)
            self.assertNotContains(reponse, "/journal/")
        for url in reservees:
            self.assertEqual(self.client.get(url).status_code, 403, url)
        for url in reservees + reservees_post:
            self.assertEqual(self.client.post(url).status_code, 403, url)
        self.client.force_login(self.pharmacien)
        for url in communes + reservees:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertContains(self.client.get(f"/medicaments/{m}/"), "351")

    def test_vendeur_limite_a_ses_ventes(self):
        self.client.force_login(self.vendeur2)
        self.assertEqual(self.client.get(f"/ventes/{self.vente.pk}/").status_code, 403)
        self.assertEqual(self.client.get(f"/ventes/{self.vente.pk}/recu/").status_code, 403)
        self.assertNotContains(self.client.get("/ventes/"), self.vente.numero)
        self.assertEqual(self.client.get("/ventes/9999/").status_code, 404)

    def test_connexion(self):
        self.client.logout()
        for identifiant in ("vendeur1", "inconnu"):
            reponse = self.client.post(
                "/connexion/", {"identifiant": identifiant, "mot_de_passe": "faux"}
            )
            self.assertContains(reponse, "Identifiant ou mot de passe incorrect")
        reponse = self.client.post("/connexion/", {"identifiant": "Vendeur1", "mot_de_passe": MDP})
        self.assertRedirects(reponse, "/")

    def test_session_prolongee_puis_expiree(self):
        session = Session.objects.filter(pk=self.client.session.session_key)
        session.update(expire_date=timezone.now() + timedelta(seconds=30))
        self.client.get("/")
        self.assertGreater(session.get().expire_date, timezone.now() + timedelta(minutes=14))
        session.update(expire_date=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.client.get("/").status_code, 302)

    def test_parcours_de_vente(self):
        resultats = self.client.get("/ventes/recherche/?q=paracetamol").json()
        self.assertEqual(
            resultats,
            [{"id": self.para.pk, "code": "PARA500", "nom": "Paracétamol", "forme": "Comprimé",
              "dosage": "500 mg", "prix_vente": 500, "stock_disponible": 48}],
        )  # fmt: skip
        m = self.para.pk
        self.panier(action="ajouter", medicament=m)
        contenu = self.panier(action="ajouter", medicament=m, quantite=2).json()
        self.assertEqual((len(contenu["lignes"]), contenu["total"]), (1, 1500))
        for quantite in ("0", "-1", "1.5", "abc", "49"):
            reponse = self.panier(action="modifier", medicament=m, quantite=quantite)
            self.assertEqual(reponse.status_code, 400)
            self.assertEqual(reponse.json()["total"], 1500)
        self.assertEqual(reponse.json()["erreur"], "Stock insuffisant : 48 unité(s) disponible(s)")

        self.assertContains(self.client.post("/ventes/valider/"), "Choisissez un mode de paiement")
        donnees = {"mode_paiement": "ESPECES", "montant_recu": "2000", "total_affiche": "1500"}
        reponse = self.client.post("/ventes/valider/", donnees, follow=True)
        self.assertContains(reponse, "Monnaie à rendre : 500")
        # Second envoi du même formulaire : rien n'est vendu.
        self.assertContains(self.client.post("/ventes/valider/", donnees), "Le panier est vide")
        self.assertEqual(Vente.objects.count(), 2)

    def test_panier_retirer_et_vider(self):
        for action in ("retirer", "vider"):
            self.panier(action="ajouter", medicament=self.para.pk)
            self.assertEqual(self.panier(action=action, medicament=self.para.pk).json()["lignes"], [])

    def test_entree_puis_annulation(self):
        donnees = {
            "medicament": self.para.pk, "numero_lot": "N1", "date_peremption": jour(300),
            "quantite": 5, "date_reception": jour(),
        }  # fmt: skip
        self.assertRedirects(
            self.client.post("/stock/entrees/nouvelle/", donnees), f"/medicaments/{self.para.pk}/"
        )
        self.assertEqual(self.reste("N1"), 5)
        donnees["date_peremption"] = jour(301)
        self.assertContains(
            self.client.post("/stock/entrees/nouvelle/", donnees), "existe déjà avec la date"
        )
        self.client.force_login(self.pharmacien)
        self.client.post(f"/ventes/{self.vente.pk}/annuler/", {"motif": "Erreur"})
        self.assertContains(self.client.get(f"/ventes/{self.vente.pk}/recu/"), "VENTE ANNULÉE")
        lot = Lot.objects.get(numero_lot="N1")
        reponse = self.client.post(
            "/stock/sorties/nouvelle/", {"lot": lot.pk, "quantite": 6, "motif": "PERDU"}
        )
        self.assertContains(reponse, "il reste 5")
        self.client.post("/stock/sorties/nouvelle/", {"lot": lot.pk, "quantite": 5, "motif": "PERDU"})
        self.assertEqual(self.reste("N1"), 0)

    def test_gestion_du_catalogue(self):
        self.client.force_login(self.pharmacien)
        donnees = {
            "code": "para500", "nom_commercial": "Essai", "forme": "Gel", "dosage": "1 %",
            "categorie": self.categorie.pk, "prix_achat": 0, "prix_vente": 100, "seuil_alerte": 0,
        }  # fmt: skip
        self.assertContains(self.client.post("/medicaments/nouveau/", donnees), "déjà utilisé")
        donnees["code"] = "essai"
        self.client.post("/medicaments/nouveau/", donnees)
        essai = Medicament.objects.get(code="ESSAI")
        donnees["prix_vente"] = 150
        self.client.post(f"/medicaments/{essai.pk}/modifier/", donnees)
        detail = JournalAction.objects.get(action=Action.MODIFICATION_MEDICAMENT).detail
        self.assertIn("100 → 150", detail)
        self.client.post(f"/medicaments/{essai.pk}/supprimer/")
        self.assertFalse(Medicament.objects.filter(code="ESSAI").exists())
        reponse = self.client.post(f"/medicaments/{self.para.pk}/supprimer/", follow=True)
        self.assertContains(reponse, "Vous pouvez le désactiver")
        self.client.post(f"/medicaments/{self.para.pk}/statut/")
        self.assertEqual(self.client.get("/ventes/recherche/?q=para").json(), [])

        self.client.post(f"/categories/{self.categorie.pk}/supprimer/")
        self.assertContains(self.client.post("/categories/", {"libelle": "ANTALGIQUES"}), "existe déjà")
        self.client.post("/categories/", {"libelle": "Divers"})
        divers = Categorie.objects.get(libelle="Divers")
        self.client.post(f"/categories/{divers.pk}/modifier/", {"libelle": "Autres"})
        self.client.post(f"/categories/{divers.pk}/supprimer/")
        self.assertEqual(list(Categorie.objects.all()), [self.categorie])

    def test_gestion_des_comptes(self):
        self.client.force_login(self.pharmacien)
        donnees = {"identifiant": "Nouveau", "prenom": "A", "nom": "B", "role": "VENDEUR"}
        reponse = self.client.post("/utilisateurs/nouveau/", {**donnees, "mot_de_passe": "court"})
        self.assertContains(reponse, "8 caractères")
        self.client.post("/utilisateurs/nouveau/", {**donnees, "mot_de_passe": MDP})
        compte = Utilisateur.objects.get(identifiant="nouveau")
        url = f"/utilisateurs/{compte.pk}/"
        self.client.post(url + "reinitialiser/", {"mot_de_passe": "Autre-PK17"})
        compte.refresh_from_db()
        self.assertTrue(compte.check_password("Autre-PK17"))
        self.client.post(url + "desactiver/")
        self.assertEqual(self.client.post(url + "inconnue/").status_code, 404)
        self.client.logout()
        connexion = {"identifiant": "nouveau", "mot_de_passe": "Autre-PK17"}
        self.assertContains(self.client.post("/connexion/", connexion), "incorrect")

    def test_listes_triees(self):
        self.medicament("ZZZ", "Aspirine", 100)
        page = self.client.get("/medicaments/").context["page"]
        self.assertEqual([m.nom_commercial for m in page], ["Aspirine", "Paracétamol"])
        seconde = valider_vente({self.para.pk: 1}, "ESPECES", self.vendeur)
        self.assertEqual(list(self.client.get("/ventes/").context["page"]), [seconde, self.vente])

    def test_filtres(self):
        self.client.force_login(self.pharmacien)
        numero = self.vente.numero
        self.assertContains(self.client.get(f"/ventes/?du={jour()}&au={jour()}"), numero)
        self.assertNotContains(self.client.get(f"/ventes/?au={jour(-1)}"), numero)
        self.assertContains(self.client.get(f"/ventes/?vendeur={self.vendeur.pk}"), numero)
        self.assertNotContains(self.client.get(f"/ventes/?vendeur={self.vendeur2.pk}"), numero)
        self.assertContains(self.client.get("/stock/mouvements/?q=para&type=VENTE"), numero)
        self.assertNotContains(self.client.get("/stock/mouvements/?type=ENTREE"), numero)
        self.assertEqual(self.client.get("/ventes/?du=xx&page=abc").status_code, 200)
