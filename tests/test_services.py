import threading

from django.db import IntegrityError, connection, transaction
from django.test import TestCase, TransactionTestCase

from catalogue.models import Medicament
from comptes import services as comptes
from config.commun import ErreurMetier
from journal.models import Action, JournalAction
from stock.models import Lot, MouvementStock
from stock.services import enregistrer_entree, enregistrer_sortie, lots_a_surveiller
from ventes.models import Vente
from ventes.services import annuler_vente, valider_vente

from .outils import MDP, Donnees, jour


class StockTests(Donnees, TestCase):
    def disponible(self):
        return Medicament.objects.avec_stock().get(pk=self.para.pk).disponible

    def test_entree_complete_le_lot_existant(self):
        self.entree(self.para, "pa2601", 100, 5)
        self.assertEqual(self.reste("PA2601"), 15)
        self.assertEqual(Lot.objects.count(), 2)
        self.verifier_coherence()

    def test_entree_refusee(self):
        cas = [
            ("PA2601", 101, 5, "date_peremption"),  # autre date pour un lot connu
            ("N1", -200, 5, "date_peremption"),  # péremption = réception
            ("N1", 100, 0, "quantite"),
            (" ", 100, 5, "numero_lot"),
        ]
        for numero, peremption, quantite, champ in cas:
            with self.subTest(numero=numero, champ=champ), self.assertRaises(ErreurMetier) as e:
                self.entree(self.para, numero, peremption, quantite)
            self.assertEqual(e.exception.champ, champ)
        with self.assertRaises(ErreurMetier):
            enregistrer_entree(self.para, "N1", jour(50), 1, jour(1), self.vendeur)
        Medicament.objects.update(actif=False)
        with self.assertRaises(ErreurMetier):
            self.entree(self.para, "N1", 100, 5)

    def test_lot_perime_exclu_et_jour_meme_accepte(self):
        self.entree(self.para, "HIER", -1, 7)
        self.assertEqual(self.disponible(), 50)
        self.entree(self.para, "JOUR", 0, 3)
        self.assertEqual(self.disponible(), 53)

    def test_sortie_manuelle(self):
        lot = Lot.objects.get(numero_lot="PA2601")
        enregistrer_sortie(lot, 4, "CASSE", self.pharmacien)
        self.assertEqual(self.reste("PA2601"), 6)
        self.assertTrue(JournalAction.objects.filter(action=Action.SORTIE_MANUELLE).exists())
        for quantite, motif, auteur in [
            (7, "CASSE", self.pharmacien),
            (1, "AUTRE", self.pharmacien),
            (1, "CASSE", self.vendeur),
        ]:
            with self.assertRaises(ErreurMetier):
                enregistrer_sortie(lot, quantite, motif, auteur)
        self.assertEqual(self.reste("PA2601"), 6)
        self.verifier_coherence()

    def test_alerte_au_seuil(self):
        valider_vente({self.para.pk: 29}, "ESPECES", self.vendeur)
        self.assertFalse(Medicament.objects.en_alerte().exists())
        valider_vente({self.para.pk: 1}, "ESPECES", self.vendeur)
        self.assertEqual(Medicament.objects.en_alerte().get(), self.para)
        Medicament.objects.update(actif=False)
        self.assertFalse(Medicament.objects.en_alerte().exists())

    def test_lots_a_surveiller(self):
        for numero, decalage in [("J61", 61), ("J60", 60), ("HIER", -1)]:
            self.entree(self.para, numero, decalage, 1)
        self.assertEqual([lot.numero_lot for lot in lots_a_surveiller()], ["HIER", "J60"])

    def test_mouvements_et_journal_non_modifiables(self):
        mouvement = MouvementStock.objects.first()
        for operation in (
            mouvement.save,
            mouvement.delete,
            MouvementStock.objects.all().delete,
            lambda: MouvementStock.objects.update(quantite=1),
            lambda: JournalAction.objects.all().delete(),
        ):
            with self.assertRaises(ErreurMetier):
                operation()

    def test_la_base_refuse_une_quantite_negative(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Lot.objects.update(quantite_restante=-1)


class VenteTests(Donnees, TestCase):
    def test_exemple_annexe_l(self):
        """12 boîtes : 10 du lot PA2601 puis 2 du lot PA2602, 4 000 FCFA rendus."""
        vente = valider_vente({self.para.pk: 12}, "ESPECES", self.vendeur, montant_recu=10000)
        self.assertEqual((self.reste("PA2601"), self.reste("PA2602")), (0, 38))
        self.assertEqual((vente.total, vente.monnaie), (6000, 4000))
        self.assertEqual(vente.mouvements.count(), 2)
        self.verifier_coherence()

    def test_numeros_sequentiels_sans_trou(self):
        premiere = valider_vente({self.para.pk: 1}, "ESPECES", self.vendeur)
        with self.assertRaises(ErreurMetier):
            valider_vente({self.para.pk: 999}, "ESPECES", self.vendeur)
        seconde = valider_vente({self.para.pk: 1}, "ESPECES", self.vendeur)
        self.assertRegex(premiere.numero, r"^V-\d{4}-000001$")
        self.assertTrue(seconde.numero.endswith("-000002"))

    def test_vente_indivisible(self):
        autre = self.medicament("IBU400", "Ibuprofène", 900)
        self.entree(autre, "IB1", 100, 2)
        with self.assertRaisesMessage(ErreurMetier, "Stock insuffisant : 2 unité(s) disponible(s)"):
            valider_vente({self.para.pk: 5, autre.pk: 3}, "ESPECES", self.vendeur)
        self.assertFalse(Vente.objects.exists())
        self.assertEqual(self.reste("PA2601"), 10)
        self.verifier_coherence()

    def test_lot_perime_jamais_vendu(self):
        self.entree(self.para, "HIER", -1, 7)
        with self.assertRaises(ErreurMetier):
            valider_vente({self.para.pk: 51}, "ESPECES", self.vendeur)
        valider_vente({self.para.pk: 50}, "ESPECES", self.vendeur)
        self.assertEqual(self.reste("HIER"), 7)

    def test_ventes_refusees(self):
        cas = [
            ({}, "ESPECES", {}),
            ({self.para.pk: 0}, "ESPECES", {}),
            ({self.para.pk: -1}, "ESPECES", {}),
            ({self.para.pk: 1}, "", {}),
            ({self.para.pk: 1}, "ESPECES", {"montant_recu": 499}),
            ({self.para.pk: 1}, "ESPECES", {"total_affiche": 400}),
            ({99999: 1}, "ESPECES", {}),
        ]
        for panier, mode, options in cas:
            with self.subTest(panier=panier, mode=mode, **options), self.assertRaises(ErreurMetier):
                valider_vente(panier, mode, self.vendeur, **options)
        Medicament.objects.update(actif=False)
        with self.assertRaises(ErreurMetier):
            valider_vente({self.para.pk: 1}, "ESPECES", self.vendeur)
        self.assertFalse(Vente.objects.exists())

    def test_prix_fige(self):
        vente = valider_vente({self.para.pk: 2}, "MOBILE_MONEY", self.vendeur)
        Medicament.objects.update(prix_vente=800)
        self.assertEqual(Vente.objects.get(pk=vente.pk).total, 1000)

    def test_annulation(self):
        vente = valider_vente({self.para.pk: 12}, "ESPECES", self.vendeur)
        for motif, auteur in [("Erreur", self.vendeur), ("  ", self.pharmacien)]:
            with self.assertRaises(ErreurMetier):
                annuler_vente(vente, motif, auteur)
        annuler_vente(vente, "Erreur", self.pharmacien)
        self.assertEqual((self.reste("PA2601"), self.reste("PA2602")), (10, 40))
        self.assertEqual(Vente.objects.all().bilan(), {"nombre": 0, "montant": 0})
        with self.assertRaises(ErreurMetier):
            annuler_vente(vente, "Encore", self.pharmacien)
        self.assertEqual(self.reste("PA2601"), 10)
        self.verifier_coherence()


class ConcurrenceTests(Donnees, TransactionTestCase):
    def test_ventes_simultanees(self):
        """8 ventes de 10 boîtes en même temps, 50 en stock : 5 réussissent."""
        depart = threading.Barrier(8)
        resultats = []

        def vendre():
            depart.wait()
            try:
                valider_vente({self.para.pk: 10}, "ESPECES", self.vendeur)
                resultats.append("ok")
            except ErreurMetier:
                resultats.append("refus")
            finally:
                connection.close()

        fils = [threading.Thread(target=vendre) for _ in range(8)]
        for fil in fils:
            fil.start()
        for fil in fils:
            fil.join()
        self.assertEqual((resultats.count("ok"), resultats.count("refus")), (5, 3))
        self.assertEqual((self.reste("PA2601"), self.reste("PA2602")), (0, 0))
        self.assertEqual(Vente.objects.count(), 5)
        self.verifier_coherence()


class CompteTests(Donnees, TestCase):
    def test_blocage_au_cinquieme_echec(self):
        for _ in range(4):
            comptes.authentifier("vendeur1", "faux")
        self.assertIsNotNone(comptes.authentifier("vendeur1", MDP))  # remet à zéro
        for _ in range(5):
            comptes.authentifier("vendeur1", "faux")
        self.assertIsNone(comptes.authentifier("vendeur1", MDP))
        self.vendeur.refresh_from_db()
        self.assertTrue(self.vendeur.bloque)
        comptes.debloquer(self.vendeur, self.pharmacien)
        self.assertIsNotNone(comptes.authentifier("vendeur1", MDP))

    def test_dernier_pharmacien_protege(self):
        with self.assertRaises(ErreurMetier):
            comptes.desactiver(self.pharmacien, self.pharmacien)
