/* Data Foot · PSG — maquette de l'accueil et du menu */
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const NOMS_PAGES = {accueil: "Accueil", match: "Match", periode: "Période", treve: "Trêve internationale",
  "joueur-fiche": "Joueur · Fiche", "joueur-comparatif": "Joueur · Comparatif",
  labo: "Laboratoire"};
const COULEUR_NIVEAU = {"frais": "#3fbf7f", "à gérer": "#f0b429", "à préserver": "#da291c"};
const COMPETITIONS = [  // [mot-clé, nom affiché, couleur]
  ["Ligue 1", "Ligue 1", "#4f8bff"], ["Champions", "Ligue des champions", "#f0b429"],
  ["Coupe de France", "Coupe de France", "#ff6a5c"], ["", "Autres", "#2dd4bf"]];
const compet = c => COMPETITIONS.find(([k]) => c.includes(k));
const fmt = (x, d = 0) => x == null ? "–" : Number(x).toLocaleString("fr-FR", {minimumFractionDigits: d, maximumFractionDigits: d});
const dateFr = (s, opts = {day: "numeric", month: "long"}) => new Date(s).toLocaleDateString("fr-FR", opts);
let DATA = null;

/* ---------------- menu : ouverture au survol, fermeture avec un léger délai ---------------- */
const menu = $("#menu"), btn = $("#menu-btn");
let minuteur;
const ouvrir = () => { clearTimeout(minuteur); menu.classList.add("ouvert"); btn.setAttribute("aria-expanded", "true"); };
const fermer = (delai = 220) => { clearTimeout(minuteur); minuteur = setTimeout(() => {
  menu.classList.remove("ouvert"); btn.setAttribute("aria-expanded", "false"); }, delai); };
menu.addEventListener("mouseenter", ouvrir);
menu.addEventListener("mouseleave", () => fermer());
btn.addEventListener("click", () => menu.classList.contains("ouvert") ? fermer(0) : ouvrir());   // téléphone
document.addEventListener("keydown", e => { if (e.key === "Escape") fermer(0); });

/* ---------------- navigation entre les pages (fondu) ---------------- */
function allerA(page) {
  if (page === "joueur-blessures") { page = "joueur-fiche"; history.replaceState(null, "", "#joueur-fiche"); }   // ancienne sous-rubrique, fusionnée dans la fiche
  if (!NOMS_PAGES[page]) page = "accueil";
  const cible = page === "accueil" ? $("#page-accueil") : page.startsWith("joueur") ? $("#page-joueur")
    : page === "match" ? $("#page-match") : page === "periode" ? $("#page-periode") : page === "treve" ? $("#page-treve") : page === "labo" ? $("#page-labo") : $("#page-autre");
  const actuelle = $(".page.visible");
  $$(".entree").forEach(e => e.classList.toggle("actif",
    e.dataset.lien === page || (e.classList.contains("groupe") && page.startsWith("joueur"))));
  if (page !== "accueil") $("#autre-titre").textContent = NOMS_PAGES[page];
  const montrer = () => {
    cible.classList.remove("sortie"); cible.classList.add("visible");
    window.scrollTo({top: 0, behavior: "smooth"});
    if (page === "accueil") animerAccueil();
    if (page.startsWith("joueur")) Joueur.afficher(page.split("-")[1]);
    if (page === "match") Match.afficher();
    if (page === "periode") Periode.afficher();
    if (page === "treve") Treve.afficher();
    if (page === "labo") Labo.afficher();
  };
  if (actuelle && actuelle !== cible) {
    actuelle.classList.add("sortie");
    setTimeout(() => { actuelle.classList.remove("visible", "sortie"); montrer(); }, 240);
  } else if (actuelle === cible && page.startsWith("joueur")) { Joueur.afficher(page.split("-")[1]); }
  else if (actuelle === cible && page !== "accueil") { montrer(); }
  else montrer();
  fermer(0);
}
document.addEventListener("click", e => {
  const lien = e.target.closest("[data-lien]");
  if (!lien) return;
  e.preventDefault();
  if (lien.dataset.nom) Joueur.preparer(lien.dataset.nom);     // ouvrir directement la fiche de ce joueur
  if (lien.closest("#carte-dernier")) Match.dernier();           // la carte « Dernier match » ouvre le dernier match
  history.pushState(null, "", "#" + lien.dataset.lien);
  allerA(lien.dataset.lien);
});
document.addEventListener("keydown", e => {
  if (e.key === "Enter" && e.target.matches(".cliquable[data-lien]")) e.target.click();
});
window.addEventListener("popstate", () => allerA(location.hash.slice(1) || "accueil"));

/* reflet qui suit la souris sur les cartes cliquables */
document.addEventListener("pointermove", e => {
  const c = e.target.closest(".cliquable");
  if (!c) return;
  const r = c.getBoundingClientRect();
  c.style.setProperty("--mx", `${e.clientX - r.left}px`);
  c.style.setProperty("--my", `${e.clientY - r.top}px`);
});

/* ---------------- petites animations ---------------- */
function compter(el) {
  const fin = parseFloat(el.dataset.fin), dec = +(el.dataset.dec || 0);
  if (isNaN(fin)) { el.textContent = "–"; return; }
  const t0 = performance.now(), duree = 1100;
  const pas = t => {
    const p = Math.min((t - t0) / duree, 1), e = 1 - Math.pow(1 - p, 4);
    el.textContent = fmt(fin * e, dec);
    if (p < 1) requestAnimationFrame(pas);
  };
  requestAnimationFrame(pas);
}
const observateur = new IntersectionObserver(entrees => entrees.forEach(en => {
  if (!en.isIntersecting) return;
  const el = en.target;
  el.classList.add("vu");
  $$(".compte", el).forEach(compter);
  $$(".barre i, .jauge i", el).forEach(b => b.style.width = b.dataset.l);
  if (el.querySelector("#graphe")) dessinerGraphe();
  observateur.unobserve(el);
}), {threshold: .18});

function animerAccueil() {
  $$("#page-accueil .apparait").forEach((el, i) => {
    el.classList.remove("vu"); el.style.transitionDelay = `${Math.min(i, 6) * 70}ms`;
    $$(".barre i, .jauge i", el).forEach(b => b.style.width = 0);
    observateur.observe(el);
  });
  $$(".hero .compte").forEach(compter);
}

/* ---------------- bulle d'information ---------------- */
const bulle = $("#bulle");
function montrerBulle(html, x, y) {
  bulle.innerHTML = html; bulle.classList.add("visible");
  const r = bulle.getBoundingClientRect();
  bulle.style.left = Math.min(x + 14, innerWidth - r.width - 10) + "px";
  bulle.style.top = (y - r.height - 14 < 8 ? y + 18 : y - r.height - 14) + "px";
}
const cacherBulle = () => bulle.classList.remove("visible");

/* ---------------- remplissage de l'accueil ---------------- */
const val = (o, chemin) => chemin.split(".").reduce((a, k) => a == null ? a : a[k], o);
function avatar(photo, nom, cls = "avatar") {
  return photo ? `<span class="${cls}" role="img" aria-label="${nom}" style="background-image:url('${photo}')"></span>`
    : `<span class="${cls}" style="display:grid;place-items:center;font-weight:700">${nom.slice(0, 2).toUpperCase()}</span>`;
}

function remplir(d) {
  $("#logo-psg").src = d.psg_logo;
  const der = d.dernier, pro = d.prochain;
  const eqPSG = {nom: "PSG", logo: d.psg_logo}, eqAdv = {nom: der.adversaire, logo: der.logo};
  const [e1, e2] = der.domicile ? [eqPSG, eqAdv] : [eqAdv, eqPSG];
  const [s1, s2] = der.domicile ? [der.score_psg, der.score_adv] : [der.score_adv, der.score_psg];
  const extra = {
    eq1nom: e1.nom, eq2nom: e2.nom, s1, s2, maj: new Date(d.maj.replace(" ", "T")).toLocaleString("fr-FR",
      {day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit"}),
    "dernier.meta": `${dateFr(der.date, {weekday: "long", day: "numeric", month: "long"})} · ${der.competition} · ${der.domicile ? "Parc des Princes" : "à l'extérieur"}`,
  };
  $('[data-img="eq1"]').src = e1.logo; $('[data-img="eq2"]').src = e2.logo;
  if (pro) {
    $('[data-img="prochain"]').src = pro.logo || "";
    extra["prochain.titre"] = (pro.domicile ? "PSG – " : "") + pro.adversaire + (pro.domicile ? "" : " – PSG");
    extra["prochain.meta"] = `${dateFr(pro.date, {weekday: "long", day: "numeric", month: "long"})} · ${new Date(pro.date)
      .toLocaleTimeString("fr-FR", {hour: "2-digit", minute: "2-digit"})} · ${pro.competition}`;
    extra["prochain.nb_indispo"] = `· ${pro.indisponibles.length}`;
  }
  $$("[data-v]").forEach(el => {
    const k = el.dataset.v, v = k in extra ? extra[k] : val(d, k);
    if (el.classList.contains("compte")) el.dataset.fin = v; else el.textContent = v ?? "–";
  });

  // podium du dernier match
  const top = der.stats?.top || [], max = Math.max(...top.map(t => t.km), 1);
  $("#podium").innerHTML = top.map((t, i) => `<li><span class="rang">${i + 1}</span>${avatar(t.photo, t.nom)}
    <span>${t.nom}</span><span class="barre"><i data-l="${(t.km / max * 100).toFixed(0)}%"></i></span><b>${fmt(t.km, 1)} km</b></li>`).join("");

  if (pro) {
    $("#indispos").innerHTML = pro.indisponibles.map(x => `<span class="indispo" data-motif="${x.motif.replace(/"/g, "&quot;")}">
      ${avatar(x.photo, x.nom)}<span class="croix">✚</span>${x.nom}</span>`).join("") || "<span class='meta'>Aucun</span>";
    const f = pro.fraicheur, tot = Object.values(f).reduce((a, b) => a + b, 0) || 1;
    $("#jauge").innerHTML = Object.entries(f).filter(([, n]) => n).map(([k, n]) =>
      `<i style="background:${COULEUR_NIVEAU[k]}" data-l="${(n / tot * 100).toFixed(1)}%"></i>`).join("");
    $("#legende-jauge").innerHTML = Object.entries(f).map(([k, n]) =>
      `<span><span class="point" style="background:${COULEUR_NIVEAU[k]}"></span><b>${n}</b>${k}</span>`).join("");
    $("#a-surveiller").innerHTML = pro.a_surveiller.filter(x => x.niveau !== "frais").map(x =>
      `<span class="chip">${avatar(x.photo, x.nom)}${x.nom} <b style="color:${COULEUR_NIVEAU[x.niveau]}">${x.note}</b></span>`).join("");
    decompte(pro.date);
  }

  $("#effectif").innerHTML = d.effectif.map(j => `<div class="joueur" data-lien="joueur-fiche" data-nom="${j.complet}" title="${j.complet}">
    ${avatar(j.photo, j.nom)}<span>${j.nom}</span><small>${fmt(j.minutes)} min · ${j.matchs} m.</small></div>`).join("");

  $$(".indispo").forEach(el => {
    el.addEventListener("pointermove", e => montrerBulle(`<b>${el.textContent.trim()}</b><br>${el.dataset.motif}`, e.clientX, e.clientY));
    el.addEventListener("pointerleave", cacherBulle);
  });
}

function decompte(dateStr) {
  const maj = () => {
    const ms = new Date(dateStr) - new Date(), j = Math.floor(ms / 864e5), h = Math.floor(ms % 864e5 / 36e5);
    $("#decompte-j").textContent = ms <= 0 ? "Jour J" : j > 0 ? `J-${j}` : `${h} h`;
    $("#decompte-h").textContent = ms <= 0 ? "" : j > 0 ? `et ${h} h` : "avant le coup d'envoi";
  };
  maj(); setInterval(maj, 60000);
}

/* ---------------- graphique : distance par match ---------------- */
function dessinerGraphe() {
  const zone = $("#graphe"), pts = DATA.matchs.filter(m => m.km);
  const L = zone.clientWidth, H = zone.clientHeight, g = 44, dr = 12, h = 26, b = 34;
  const min = Math.floor(Math.min(...pts.map(p => p.km)) / 5) * 5 - 5, max = Math.ceil(Math.max(...pts.map(p => p.km)) / 5) * 5 + 2;
  const x = i => g + i * (L - g - dr) / Math.max(pts.length - 1, 1), y = v => h + (1 - (v - min) / (max - min)) * (H - h - b);
  const chemin = pts.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p.km).toFixed(1)}`).join("");
  const ticks = []; for (let v = min; v <= max; v += 5) ticks.push(v);
  zone.innerHTML = `<svg viewBox="0 0 ${L} ${H}">
    <defs><linearGradient id="degrade-ligne" x1="0" x2="1"><stop offset="0" stop-color="#3b6dff"/><stop offset="1" stop-color="#ff6a5c"/></linearGradient>
      <linearGradient id="degrade-aire" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#3b6dff" stop-opacity=".35"/><stop offset="1" stop-color="#3b6dff" stop-opacity="0"/></linearGradient></defs>
    <g class="grille">${ticks.map(v => `<line x1="${g}" x2="${L - dr}" y1="${y(v)}" y2="${y(v)}"/>`).join("")}</g>
    <g class="axe">${ticks.map(v => `<text x="${g - 8}" y="${y(v) + 4}" text-anchor="end">${v}</text>`).join("")}
      ${pts.map((p, i) => i % Math.ceil(pts.length / Math.max(3, Math.floor(L / 75))) ? "" : `<text x="${x(i)}" y="${H - 10}" text-anchor="middle">${dateFr(p.date, {day: "2-digit", month: "2-digit"})}</text>`).join("")}</g>
    <path class="aire" d="${chemin}L${x(pts.length - 1)},${H - b}L${x(0)},${H - b}Z"/>
    <path class="courbe" d="${chemin}"/>
    <line class="repere" y1="${h}" y2="${H - b}"/>
    ${pts.map((p, i) => p.estimes && p.estimes === p.mesures
      ? `<circle class="pt" data-i="${i}" cx="${x(i)}" cy="${y(p.km)}" r="0" fill="#05080f" stroke="${compet(p.competition)[2]}" stroke-width="2" stroke-dasharray="2.5 2"/>`
      : `<circle class="pt" data-i="${i}" cx="${x(i)}" cy="${y(p.km)}" r="0" fill="${compet(p.competition)[2]}" stroke="#05080f" stroke-width="2"/>`).join("")}
  </svg>`;
  const presentes = COMPETITIONS.filter(c => pts.some(p => compet(p.competition) === c));
  $("#legende-graphe").innerHTML = presentes.map(([, nom, coul]) =>
    `<span><span class="point" style="background:${coul}"></span>${nom}</span>`).join("");
  const courbe = $(".courbe", zone), lg = courbe.getTotalLength();
  courbe.style.strokeDasharray = lg; courbe.style.strokeDashoffset = lg;
  courbe.getBoundingClientRect();
  courbe.style.transition = "stroke-dashoffset 1.6s cubic-bezier(.22,1,.36,1)"; courbe.style.strokeDashoffset = 0;
  zone.classList.add("dessine");
  $$(".pt", zone).forEach((c, i) => setTimeout(() => c.setAttribute("r", 5), 300 + i * 1400 / pts.length));
  const repere = $(".repere", zone);
  $$(".pt", zone).forEach(c => {
    c.addEventListener("pointerenter", e => {
      const p = pts[+c.dataset.i];
      repere.setAttribute("x1", c.getAttribute("cx")); repere.setAttribute("x2", c.getAttribute("cx")); repere.style.opacity = 1;
      montrerBulle(`<b>${p.domicile ? "PSG – " + p.adversaire : p.adversaire + " – PSG"}</b> ${p.score}<br>
        ${dateFr(p.date, {day: "numeric", month: "long"})} · ${p.competition}<br>
        <b>${fmt(p.km, 1)} km</b> · ${fmt(p.hi_pct, 1)} % &gt; 20 km/h · ${p.sprints} sprints
        ${p.estimes ? `<br><span class="bulle-doux">${p.estimes === p.mesures ? "Valeurs estimées : pas de données Sofascore sur ce match" : `dont ${p.estimes} joueur${p.estimes > 1 ? "s" : ""} estimé${p.estimes > 1 ? "s" : ""}`}</span>` : ""}`, e.clientX, e.clientY);
    });
    c.addEventListener("pointerleave", () => { repere.style.opacity = 0; cacherBulle(); });
  });
}

/* ---------------- démarrage ---------------- */
fetch("data/accueil.json").then(r => r.json()).then(d => {
  DATA = d; remplir(d); allerA(location.hash.slice(1) || "accueil");
});


/* ---------------- aperçu et export PNG des visuels (1080 × 1350), commun à toutes les rubriques ---------------- */
function chargerScript(src) {
  return new Promise((ok, ko) => { if (window.htmlToImage) return ok();
    const s = document.createElement("script"); s.src = src; s.onload = ok; s.onerror = ko; document.head.appendChild(s); });
}
/* options : [{k, nom, type: "case" | "choix", val, choix: [[valeur, libellé]]}] ; rendre(opt) renvoie le HTML du visuel */
function apercuPNG({titre, options = [], rendre, nom}) {
  const opt = Object.fromEntries(options.map(o => [o.k, o.val]));
  const fond = document.createElement("div");
  fond.className = "loupe-fond";
  fond.innerHTML = `<div class="loupe verre v-boite"><div class="loupe-tete"><h3>${titre}</h3>
      <span class="loupe-aide">1080 × 1350 · Instagram</span><button class="fermer" aria-label="Fermer">×</button></div>
    <div class="v-options">${options.map(o => o.type === "choix"
      ? `<label class="v-opt">${o.nom} <select data-k="${o.k}">${o.choix.map(([v, l]) => `<option value="${v}" ${v === o.val ? "selected" : ""}>${l}</option>`).join("")}</select></label>`
      : `<label class="v-opt"><input type="checkbox" data-k="${o.k}" ${o.val ? "checked" : ""}><span>${o.nom}</span></label>`).join("")}
      <button class="bouton-rouge v-dl">⤓ Télécharger le PNG</button></div>
    <div class="v-apercu"><div class="v-echelle"></div></div><p class="v-msg"></p></div>`;
  document.body.appendChild(fond);
  requestAnimationFrame(() => fond.classList.add("ouvert"));
  const zone = $(".v-echelle", fond);
  const dessiner = () => { zone.innerHTML = rendre(opt);
    const k = Math.min($(".v-apercu", fond).parentNode.clientWidth / 1080, (innerHeight * .66) / 1350);
    zone.style.transform = `scale(${k})`; zone.parentNode.style.height = 1350 * k + "px"; zone.parentNode.style.width = 1080 * k + "px"; };
  dessiner();
  $$("[data-k]", fond).forEach(i => i.onchange = () => { opt[i.dataset.k] = i.type === "checkbox" ? i.checked : i.value; dessiner(); });
  $(".v-dl", fond).onclick = async () => {
    const msg = $(".v-msg", fond); msg.textContent = "Préparation de l'image…";
    let blob;
    try {
      await chargerScript("lib/html-to-image.js");
      blob = await htmlToImage.toBlob($(".visuel", fond), {width: 1080, height: 1350, pixelRatio: 1});
    } catch (e) { msg.textContent = "L'image n'a pas pu être préparée."; return; }
    const fichier = nom(opt) + ".png";
    const dl = await telechargements();
    if (dl) {                                   // version publiée : téléchargement par la plateforme
      try { await dl.save({filename: fichier, data: blob}); msg.textContent = "Image téléchargée."; return; }
      catch (e) { if (e && e.code === "declined") { msg.textContent = "Téléchargement annulé."; return; } }
    }
    if (!dansArtefact()) {                      // site en local : téléchargement direct
      const url = URL.createObjectURL(blob), a = document.createElement("a");
      a.href = url; a.download = fichier; document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 5000);
      msg.textContent = "Image téléchargée."; return;
    }
    // lien public sans téléchargement possible : l'image s'affiche, on l'enregistre à la main
    const lecteur = new FileReader();
    lecteur.onload = () => { msg.innerHTML = `<span>Appui long sur l'image (téléphone) ou clic droit → « Enregistrer l'image » (ordinateur).</span>
      <img class="v-img-sauve" alt="${fichier}" src="${lecteur.result}">`; };
    lecteur.readAsDataURL(blob);
  };
  const fermerA = () => { fond.classList.remove("ouvert"); setTimeout(() => fond.remove(), 300); removeEventListener("keydown", ech); };
  const ech = e => e.key === "Escape" && fermerA();
  addEventListener("keydown", ech);
  $(".fermer", fond).onclick = fermerA;
  fond.onclick = e => { if (e.target === fond) fermerA(); };
}
/* téléchargements de la version publiée (artefact Claude) : null en local ou pour un visiteur sans compte */
const dansArtefact = () => !!(window.claude && typeof window.claude.use === "function");
let _dl;
function telechargements() {
  if (!dansArtefact()) return Promise.resolve(null);
  if (!_dl) _dl = Promise.race([window.claude.use("downloads").catch(() => null), new Promise(r => setTimeout(() => r(null), 4000))]);
  return _dl;
}
const majuscule = s => s ? s[0].toUpperCase() + s.slice(1) : s;
