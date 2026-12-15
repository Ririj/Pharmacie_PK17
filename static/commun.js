"use strict";

// Confirmation avant une action irréversible.
document.addEventListener("submit", (event) => {
  const question = event.target.dataset.confirmer;
  if (question && !window.confirm(question)) event.preventDefault();
});

// Champ de filtre au-dessus des longues listes de choix.
for (const select of document.querySelectorAll("select[data-filtrable]")) {
  const options = [...select.options];
  const simplifier = (texte) => texte.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const filtre = document.createElement("input");
  filtre.type = "search";
  filtre.className = "filtre";
  filtre.placeholder = "Taper pour filtrer la liste";
  filtre.setAttribute("aria-label", "Filtrer la liste");
  filtre.addEventListener("input", () => {
    const mots = simplifier(filtre.value).split(/\s+/).filter(Boolean);
    const gardees = options.filter((o) => o.value && mots.every((m) => simplifier(o.text).includes(m)));
    select.replaceChildren(...(gardees.length === 1 ? gardees : [options[0], ...gardees]));
    if (gardees.length === 1) gardees[0].selected = true;
    else select.value = "";
  });
  filtre.addEventListener("keydown", (event) => {
    if (event.key === "Enter") event.preventDefault();
  });
  select.before(filtre);
}

// RG-23 : retour à la connexion après 15 minutes sans requête, tous onglets confondus.
const marquerActivite = () => localStorage.setItem("activite", Date.now());
const { session, connexion } = document.body.dataset;
if (session) {
  marquerActivite();
  setInterval(() => {
    if (Date.now() - localStorage.getItem("activite") > (Number(session) + 2) * 1000) {
      location.href = connexion;
    }
  }, 5000);
}
