"""Données fictives pour la démonstration et la recette."""

import datetime
import random

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from catalogue.models import Categorie, Medicament
from comptes.models import Role, Utilisateur
from stock.services import enregistrer_entree
from ventes.models import ModePaiement
from ventes.services import annuler_vente, valider_vente

COMPTES = [
    ("pharmacien1", "Pharma-PK17", "Maka", "Dr", Role.PHARMACIEN),
    ("vendeur1", "Vente1-PK17", "", "Ryan", Role.VENDEUR),
    ("vendeur2", "Vente2-PK17", "", "Fionna", Role.VENDEUR),
]

# catégorie : [(nom, DCI, forme, dosages, prix de vente du premier dosage)]
CATALOGUE = {
    "Antalgiques": [
        ("Paracétamol", "paracétamol", "Comprimé", ["500 mg", "1 g"], 500),
        ("Paracétamol enfant", "paracétamol", "Sirop", ["120 mg/5 ml", "250 mg/5 ml"], 1200),
        ("Paracétamol suppositoire", "paracétamol", "Suppositoire", ["100 mg", "300 mg"], 900),
        ("Aspirine", "acide acétylsalicylique", "Comprimé", ["100 mg", "500 mg"], 600),
        ("Tramadol", "tramadol", "Gélule", ["50 mg", "100 mg"], 1800),
    ],
    "Anti-inflammatoires": [
        ("Ibuprofène", "ibuprofène", "Comprimé", ["200 mg", "400 mg"], 900),
        ("Diclofénac", "diclofénac", "Comprimé", ["50 mg", "75 mg", "100 mg"], 1000),
        ("Diclofénac gel", "diclofénac", "Gel", ["1 %"], 1500),
        ("Kétoprofène", "kétoprofène", "Gélule", ["50 mg", "100 mg"], 1700),
        ("Prednisolone", "prednisolone", "Comprimé", ["5 mg", "20 mg"], 1300),
    ],
    "Antibiotiques": [
        ("Amoxicilline", "amoxicilline", "Gélule", ["250 mg", "500 mg"], 1200),
        ("Amoxicilline sirop", "amoxicilline", "Poudre pour suspension", ["125 mg/5 ml", "250 mg/5 ml"], 1600),
        ("Amoxicilline-acide clavulanique", "amoxicilline + acide clavulanique", "Comprimé", ["625 mg", "1 g"], 4500),
        ("Azithromycine", "azithromycine", "Comprimé", ["250 mg", "500 mg"], 2800),
        ("Ciprofloxacine", "ciprofloxacine", "Comprimé", ["250 mg", "500 mg"], 1500),
        ("Cotrimoxazole", "sulfaméthoxazole + triméthoprime", "Comprimé", ["480 mg", "960 mg"], 700),
        ("Doxycycline", "doxycycline", "Gélule", ["100 mg"], 1000),
        ("Métronidazole", "métronidazole", "Comprimé", ["250 mg", "500 mg"], 800),
        ("Céfixime", "céfixime", "Comprimé", ["200 mg", "400 mg"], 3500),
    ],
    "Antipaludiques": [
        ("Artéméther-luméfantrine", "artéméther + luméfantrine", "Comprimé", ["20/120 mg", "80/480 mg"], 1500),
        ("Artésunate-amodiaquine", "artésunate + amodiaquine", "Comprimé", ["50/135 mg", "100/270 mg"], 1200),
        ("Artésunate injectable", "artésunate", "Poudre injectable", ["60 mg", "120 mg"], 2500),
        ("Quinine", "quinine", "Comprimé", ["300 mg"], 2000),
        ("Sulfadoxine-pyriméthamine", "sulfadoxine + pyriméthamine", "Comprimé", ["500/25 mg"], 600),
    ],
    "Digestif": [
        ("Oméprazole", "oméprazole", "Gélule", ["20 mg", "40 mg"], 1400),
        ("Lopéramide", "lopéramide", "Gélule", ["2 mg"], 900),
        ("Sels de réhydratation orale", "SRO", "Sachet", ["20,5 g"], 200),
        ("Zinc", "sulfate de zinc", "Comprimé dispersible", ["10 mg", "20 mg"], 500),
        ("Phloroglucinol", "phloroglucinol", "Comprimé", ["80 mg"], 1900),
        ("Albendazole", "albendazole", "Comprimé", ["200 mg", "400 mg"], 600),
        ("Métoclopramide", "métoclopramide", "Comprimé", ["10 mg"], 1000),
    ],
    "Cardiologie": [
        ("Amlodipine", "amlodipine", "Comprimé", ["5 mg", "10 mg"], 1800),
        ("Captopril", "captopril", "Comprimé", ["25 mg", "50 mg"], 1500),
        ("Furosémide", "furosémide", "Comprimé", ["20 mg", "40 mg"], 1100),
        ("Hydrochlorothiazide", "hydrochlorothiazide", "Comprimé", ["25 mg"], 1200),
        ("Aténolol", "aténolol", "Comprimé", ["50 mg", "100 mg"], 1600),
    ],
    "Diabète": [
        ("Metformine", "metformine", "Comprimé", ["500 mg", "850 mg", "1 g"], 1500),
        ("Glibenclamide", "glibenclamide", "Comprimé", ["2,5 mg", "5 mg"], 1000),
        ("Gliclazide", "gliclazide", "Comprimé", ["30 mg", "60 mg"], 2800),
    ],
    "Allergie et respiration": [
        ("Cétirizine", "cétirizine", "Comprimé", ["10 mg"], 1000),
        ("Loratadine", "loratadine", "Comprimé", ["10 mg"], 1200),
        ("Salbutamol", "salbutamol", "Aérosol", ["100 µg"], 2500),
        ("Salbutamol sirop", "salbutamol", "Sirop", ["2 mg/5 ml"], 1300),
        ("Carbocistéine", "carbocistéine", "Sirop", ["2 %", "5 %"], 1700),
        ("Ambroxol", "ambroxol", "Sirop", ["15 mg/5 ml", "30 mg/5 ml"], 1500),
    ],
    "Vitamines et minéraux": [
        ("Vitamine C", "acide ascorbique", "Comprimé effervescent", ["500 mg", "1 g"], 1000),
        ("Fer-acide folique", "fer + acide folique", "Comprimé", ["60/0,4 mg"], 700),
        ("Acide folique", "acide folique", "Comprimé", ["5 mg"], 600),
        ("Vitamine B complexe", "vitamines B1, B6, B12", "Comprimé", ["250 mg"], 1100),
        ("Calcium", "carbonate de calcium", "Comprimé", ["500 mg", "1 g"], 2000),
        ("Magnésium", "magnésium", "Comprimé", ["100 mg", "300 mg"], 2200),
    ],
    "Dermatologie et soins": [
        ("Clotrimazole", "clotrimazole", "Crème", ["1 %"], 1000),
        ("Bétaméthasone", "bétaméthasone", "Crème", ["0,05 %", "0,1 %"], 1300),
        ("Povidone iodée", "povidone iodée", "Solution", ["10 %"], 1200),
        ("Alcool éthylique", "éthanol", "Solution", ["70 %", "90 %"], 800),
        ("Fluconazole", "fluconazole", "Gélule", ["50 mg", "150 mg"], 1500),
        ("Aciclovir", "aciclovir", "Crème", ["5 %"], 1600),
    ],
}


class Command(BaseCommand):
    help = "Charge des comptes, une centaine de médicaments, des lots et quelques ventes fictifs."

    def add_arguments(self, parser):
        parser.add_argument(
            "--mot-de-passe", help="Mot de passe commun aux comptes, au lieu de ceux publiés."
        )

    @transaction.atomic
    def handle(self, *args, mot_de_passe=None, **options):
        if Utilisateur.objects.exists():
            raise CommandError("La base contient déjà des comptes : chargement refusé.")
        hasard = random.Random(17)
        jour = timezone.localdate()
        comptes = [
            Utilisateur.objects.create_user(
                ident, mot_de_passe or mdp, nom=nom, prenom=prenom, role=role
            )
            for ident, mdp, nom, prenom, role in COMPTES
        ]
        pharmacien, vendeur1, vendeur2 = comptes

        medicaments = []
        for libelle, produits in CATALOGUE.items():
            categorie = Categorie.objects.create(libelle=libelle)
            for nom, dci, forme, dosages, prix in produits:
                for rang, dosage in enumerate(dosages):
                    prix_vente = prix + rang * round(prix * 0.6 / 50) * 50
                    medicaments.append(
                        Medicament.objects.create(
                            code=f"MED{len(medicaments) + 1:04d}",
                            nom_commercial=nom,
                            dci=dci,
                            forme=forme,
                            dosage=dosage,
                            categorie=categorie,
                            prix_vente=prix_vente,
                            prix_achat=round(prix_vente * 0.7 / 5) * 5,
                            seuil_alerte=hasard.choice([5, 10, 15, 20]),
                        )
                    )

        def entree(medicament, numero, jours, quantite):
            enregistrer_entree(
                medicament,
                numero,
                jour + datetime.timedelta(days=jours),
                quantite,
                jour - datetime.timedelta(days=120),
                vendeur1,
                fournisseur=hasard.choice(["Grossiste A", "Grossiste B"]),
                ref_bon_livraison=f"BL-{hasard.randint(1000, 9999)}",
            )

        for rang, medicament in enumerate(medicaments):
            if rang % 33 == 32:
                continue  # quelques produits en rupture
            quantites = (1, 3) if rang % 14 == 5 else (25, 70)
            entree(medicament, f"A{rang:03d}", hasard.randint(200, 400), hasard.randint(*quantites))
            entree(medicament, f"B{rang:03d}", hasard.randint(401, 800), hasard.randint(*quantites))
            if rang % 12 == 0:
                entree(medicament, f"P{rang:03d}", hasard.randint(10, 55), 10)
            if rang % 25 == 3:
                entree(medicament, f"X{rang:03d}", -hasard.randint(5, 40), 4)

        vendables = [m for m in medicaments if m in set(Medicament.objects.vendables())]
        ventes = []
        for _ in range(12):
            panier = {m.pk: hasard.randint(1, 2) for m in hasard.sample(vendables, hasard.randint(1, 4))}
            mode = hasard.choice(ModePaiement.values)
            ventes.append(valider_vente(panier, mode, hasard.choice([vendeur1, vendeur2])))
        annuler_vente(ventes[4], "Erreur de saisie au comptoir", pharmacien)
        self.stdout.write(f"{len(medicaments)} médicaments et {len(ventes)} ventes chargés.")
