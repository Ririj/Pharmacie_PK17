"use strict";

const zone = document.getElementById("vente");
const champ = document.getElementById("recherche");
const liste = document.getElementById("resultats");
const erreur = document.getElementById("erreur");
const paiement = document.getElementById("paiement");
const montant = document.getElementById("montant");
const valider = document.getElementById("valider");

let panier = JSON.parse(document.getElementById("panier-initial").textContent);
let resultats = [];
let choisi = 0;
let minuterie;
let derniereRecherche = 0;
let texteAffiche = "";
let enCours = 0;
let envoi = false;

const fcfa = (n) => String(n).replace(/\B(?=(\d{3})+$)/g, "\u00a0") + "\u00a0FCFA";

function element(balise, texte, classe) {
  const e = document.createElement(balise);
  if (texte !== undefined) e.textContent = texte;
  if (classe) e.className = classe;
  return e;
}

function montrerErreur(texte) {
  erreur.textContent = texte || "";
  erreur.hidden = !texte;
}

async function appeler(url, options) {
  const reponse = await fetch(url, options);
  if (reponse.redirected || reponse.status === 403) {
    location.href = document.body.dataset.connexion; // session fermée
    return new Promise(() => {});
  }
  marquerActivite();
  if (!reponse.ok && reponse.status !== 400) throw new Error(reponse.status);
  return reponse.json();
}

/* --- Recherche --- */

async function chercher() {
  clearTimeout(minuterie);
  const numero = ++derniereRecherche;
  const texte = champ.value.trim();
  let trouves = [];
  try {
    if (texte) trouves = await appeler(`${zone.dataset.recherche}?q=${encodeURIComponent(texte)}`);
  } catch {
    montrerErreur("Le serveur ne répond pas. Vérifiez la connexion au poste du pharmacien.");
    return false;
  }
  if (numero !== derniereRecherche) return false; // une recherche plus récente est partie
  resultats = trouves;
  texteAffiche = texte;
  choisi = 0;
  afficherResultats();
  return true;
}

function afficherResultats() {
  liste.replaceChildren(...resultats.map((m, i) => {
    const li = element("li", undefined, i === choisi ? "choisi" : "");
    const bouton = element("button");
    bouton.type = "button";
    bouton.append(
      element("span", m.nom), element("span", fcfa(m.prix_vente)),
      element("span", `${m.forme}, ${m.dosage} - ${m.code}`), element("span", `${m.stock_disponible} en stock`),
    );
    bouton.addEventListener("click", () => ajouter(m));
    li.append(bouton);
    return li;
  }));
  if (!resultats.length && texteAffiche) {
    liste.append(element("li", "Aucun médicament disponible pour cette recherche.", "discret"));
  }
}

champ.addEventListener("input", () => {
  clearTimeout(minuterie);
  minuterie = setTimeout(chercher, 180);
});

champ.addEventListener("keydown", async (event) => {
  if (event.key === "ArrowDown" || event.key === "ArrowUp") {
    event.preventDefault();
    if (!resultats.length) return;
    choisi = (choisi + (event.key === "ArrowDown" ? 1 : -1) + resultats.length) % resultats.length;
    afficherResultats();
    liste.children[choisi].scrollIntoView({ block: "nearest" });
  } else if (event.key === "Enter") {
    event.preventDefault();
    const texte = champ.value.trim();
    if (!texte || event.repeat) return;
    if (texteAffiche === texte) {
      if (resultats.length) ajouter(resultats[choisi]);
    } else if (await chercher()) {
      // Liste pas encore vue par le vendeur (lecteur de code, frappe rapide) :
      // n'ajouter que si le résultat est sans ambiguïté.
      const exact = resultats.find((m) => m.code === texte.toUpperCase());
      if (exact || resultats.length === 1) ajouter(exact || resultats[0]);
    }
  }
});

/* --- Panier : les modifications partent l'une après l'autre --- */

let file = Promise.resolve();

function modifier(donnees) {
  enCours += 1;
  actualiserPaiement();
  const operation = file.then(async () => {
    try {
      const reponse = await appeler(zone.dataset.panier, {
        method: "POST",
        headers: { "X-CSRFToken": paiement.elements.csrfmiddlewaretoken.value },
        body: new URLSearchParams(donnees),
      });
      panier = reponse;
      montrerErreur(reponse.erreur);
      return !reponse.erreur;
    } catch {
      montrerErreur("Le serveur ne répond pas. Le panier n'a pas été modifié.");
      return false;
    } finally {
      enCours -= 1;
      afficherPanier();
    }
  });
  file = operation;
  return operation;
}

async function ajouter(medicament) {
  champ.value = "";
  texteAffiche = "";
  resultats = [];
  derniereRecherche += 1;
  clearTimeout(minuterie);
  afficherResultats();
  champ.focus();
  await modifier({ action: "ajouter", medicament: medicament.id, quantite: 1 });
}

function afficherPanier() {
  const corps = document.getElementById("lignes");
  corps.replaceChildren(...panier.lignes.map((ligne) => {
    const tr = element("tr");
    const nom = element("td", ligne.nom);
    nom.append(element("br"), element("small", `${ligne.detail} - ${fcfa(ligne.prix)}`));
    const quantite = element("input");
    Object.assign(quantite, { type: "number", min: 1, max: ligne.disponible, step: 1, value: ligne.quantite });
    quantite.setAttribute("aria-label", `Quantité de ${ligne.nom}`);
    quantite.addEventListener("input", () => { valider.disabled = true; });
    quantite.addEventListener("change", () => modifier({ action: "modifier", medicament: ligne.id, quantite: quantite.value }));
    quantite.addEventListener("blur", actualiserPaiement);
    quantite.addEventListener("keydown", (event) => { if (event.key === "Enter") champ.focus(); });
    const caseQuantite = element("td", undefined, "n");
    caseQuantite.append(quantite);
    const retirer = element("button", "Retirer", "lien rouge");
    retirer.type = "button";
    retirer.setAttribute("aria-label", `Retirer ${ligne.nom}`);
    retirer.addEventListener("click", () => modifier({ action: "retirer", medicament: ligne.id }));
    const caseRetirer = element("td");
    caseRetirer.append(retirer);
    tr.append(nom, caseQuantite, element("td", fcfa(ligne.sous_total), "n"), caseRetirer);
    return tr;
  }));
  if (!panier.lignes.length) {
    const vide = element("td", "Le panier est vide.", "vide");
    vide.colSpan = 4;
    const tr = element("tr");
    tr.append(vide);
    corps.append(tr);
  }
  document.getElementById("total").textContent = fcfa(panier.total);
  document.getElementById("vider").hidden = !panier.lignes.length;
  paiement.elements.total_affiche.value = panier.total;
  actualiserPaiement();
}

document.getElementById("vider").addEventListener("click", () => {
  if (window.confirm("Vider le panier ?")) modifier({ action: "vider" });
});

/* --- Paiement --- */

function actualiserPaiement() {
  const especes = paiement.elements.mode_paiement.value === "ESPECES";
  document.getElementById("especes").hidden = !especes;
  montant.disabled = !especes;
  const reste = Number(montant.value) - panier.total;
  const saisi = especes && montant.value !== "";
  const monnaie = document.getElementById("monnaie");
  monnaie.textContent = !saisi ? "" : reste >= 0 ? `Monnaie à rendre : ${fcfa(reste)}` : `Il manque ${fcfa(-reste)}`;
  monnaie.classList.toggle("rouge", saisi && reste < 0);
  valider.disabled = envoi || enCours > 0 || !panier.lignes.length || (saisi && reste < 0);
}

paiement.addEventListener("input", actualiserPaiement);
paiement.addEventListener("submit", (event) => {
  if (envoi || enCours > 0) {
    event.preventDefault();
    return;
  }
  envoi = true; // empêche un double envoi
  valider.disabled = true;
});

afficherPanier();
