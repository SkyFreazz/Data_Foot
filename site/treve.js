/* Rubrique Trêve internationale : les internationaux du PSG, leurs matchs, leur retour et leur fraîcheur */
const Treve = (() => {
  const NIV = {"frais": "#3fbf7f", "à gérer": "#f0b429", "à préserver": "#da291c"};
  let T = null, k = null, tri = "min";
  const f = (x, d = 0) => x == null ? "–" : Number(x).toLocaleString("fr-FR", {minimumFractionDigits: d, maximumFractionDigits: d});
  const dC = s => new Date(s).toLocaleDateString("fr-FR", {day: "2-digit", month: "2-digit"});
  const dL = s => new Date(s).toLocaleDateString("fr-FR", {day: "numeric", month: "long"});
  const mois = s => new Date(s).toLocaleDateString("fr-FR", {month: "long"});
  const av = j => j.photo ? `<span class="avatar" style="background-image:url('${j.photo}')"></span>`
    : `<span class="avatar initiales">${j.court.slice(0, 2).toUpperCase()}</span>`;
  const nomTreve = t => { const a = mois(t.debut), b = mois(t.fin); return a === b ? a : `${a} – ${b}`; };
  const affiche = m => m.domicile ? `PSG – ${m.adversaire}` : `${m.adversaire} – PSG`;

  function entete(t) {
    const jours = Math.round((new Date(t.apres.date) - new Date(t.avant.date)) / 864e5);
    const bloc = (m, lib) => `<div class="tv-match"><small>${lib}</small>${m.logo ? `<img src="${m.logo}" alt="">` : ""}
      <b>${affiche(m)}</b><span>${dL(m.date)}${m.score && lib === "Avant" ? " · " + scoreAff(m) : ""}</span></div>`;
    return `<section class="verre tv-tete">
      ${bloc(t.avant, "Avant")}
      <div class="tv-milieu"><b>${jours} jours</b><span>entre les deux matchs</span>
        <div class="tv-fleche"><i></i></div>
        <span><b>${t.joueurs.length}</b> internationaux · <b>${t.restes.length}</b> restés au club</span></div>
      ${bloc(t.apres, "Reprise")}
      <div class="tv-groupes">
        <div><p class="ligne-titre">Partis en sélection <span>${t.joueurs.length}</span></p>
          <div class="tv-pile">${trier(t).map(j => `<button class="tv-pion" data-cible="${j.nom}" data-info="${j.court} · ${j.nation} · ${j.minutes} min">${av(j)}</button>`).join("")}</div></div>
        <div><p class="ligne-titre">Restés au club <span>${t.restes.length}</span></p>
          <div class="tv-pile">${t.restes.map(j => `<button class="tv-pion ${j.blessure ? "blesse" : ""}" data-nom="${j.nom}"
            data-info="${j.court} · ${j.blessure ? j.blessure : "non appelé"}">${av(j)}</button>`).join("")}</div></div>
      </div>
    </section>`;
  }
  const scoreAff = m => { const [p, a] = m.score.split("-"); return m.domicile ? `${p}-${a}` : `${a}-${p}`; };

  // détail de la note : ce qui a été retiré à 100
  const detailNote = fr => {
    const l = [["Fatigue des derniers matchs", fr.fatigue],
      ["Enchaînement" + (fr.serie > 1 ? ` (${fr.serie} matchs, puis ${fr.repos} j de repos)` : ""), fr.enchainement],
      ["Retour de blessure" + (fr.retour_txt ? ` (${fr.retour_txt.replace("revient de blessure ", "").replace(/[()]/g, "")})` : ""), fr.retour]];
    return `<b>Fraîcheur au match de la reprise : ${fr.note}/100</b><table class='bulle-t'>${l.map(([n, v]) =>
      `<tr><td>${n}</td><td><b>${v ? "−" + Math.abs(v) : "0"}</b></td></tr>`).join("")}</table>`;
  };
  function carte(j) {
    const fr = j.fraicheur, total = j.matchs.length;
    const lignes = j.matchs.map(m => {
      const etat = !m.feuille ? "pas sur la feuille" : !m.min ? "sur le banc" : "";
      return `<div class="tv-l ${m.min ? "" : "nj"}"><span class="tv-d">${dC(m.date)}</span><span class="tv-adv">${m.adversaire}${m.domicile ? "" : ` <small>ext.</small>`}</span>
        <span class="tv-b"><i data-l="${Math.min(m.min, 90) / 90 * 100}%"></i></span>
        <span class="tv-v">${m.min ? `<b>${m.min}'</b>${m.km != null ? ` · ${m.est ? `<span title="distance estimée">≈ ${f(m.km, 1)} km</span>` : `${f(m.km, 1)} km`}` : ""}` : `<em>${etat}</em>`}</span></div>`;
    }).join("");
    return `<article class="tv-carte verre" data-nom="${j.nom}">
      <div class="tv-c-tete">${av(j)}<div><b>${j.court}</b><span>${j.nation}</span></div>
        ${fr.note != null ? `<div class="tv-note ${fr.retour ? "retour" : ""}" style="--c:${NIV[fr.niveau]}" data-detail="${detailNote(fr)}"><b>${fr.note}</b><small>${fr.niveau}</small>${fr.retour ? `<em>retour</em>` : ""}</div>`
          : `<div class="tv-note vide" title="${fr.raison || ""}"><small>${fr.raison === "blessé" ? "blessé" : "pas de note"}</small></div>`}</div>
      <div class="tv-lignes">${lignes}</div>
      <div class="tv-pied">
        <div><small>Minutes</small><b>${f(j.minutes)}</b><span>${j.expo} % du temps possible</span></div>
        <div><small>Retour</small><b>${dC(j.retour)}</b><span>J-${j.j_avant} avant la reprise</span></div>
        <div><small>Matchs</small><b>${j.matchs.filter(m => m.min).length}/${total}</b><span>joués</span></div>
      </div></article>`;
  }

  // restés au club : blessés (avec le motif) puis non appelés
  function restes(t) {
    const bl = t.restes.filter(j => j.blessure), na = t.restes.filter(j => !j.blessure);
    return `${bl.length ? `<p class="ligne-titre">Restés au club · blessés <span>${bl.length}</span></p><div class="tv-restes">${bl.map(j =>
        `<button class="tv-reste blesse" data-nom="${j.nom}" title="${(j.detail || "").replace(/"/g, "'")}">${av(j)}<span><b>${j.court}</b><small>${j.blessure}</small></span></button>`).join("")}</div>` : ""}
      ${na.length ? `<p class="ligne-titre">Restés au club · non appelés <span>${na.length}</span></p><div class="tv-restes">${na.map(j =>
        `<button class="tv-reste" data-nom="${j.nom}">${av(j)}<span><b>${j.court}</b><small>non appelé en sélection</small></span></button>`).join("")}</div>` : ""}`;
  }
  function trier(t) {
    const js = [...t.joueurs];
    if (tri === "min") js.sort((a, b) => b.minutes - a.minutes);
    if (tri === "retour") js.sort((a, b) => a.j_avant - b.j_avant || b.minutes - a.minutes);
    if (tri === "fraicheur") js.sort((a, b) => (a.fraicheur.note ?? 999) - (b.fraicheur.note ?? 999));
    return js;
  }
  // réordonne les cartes en les faisant glisser vers leur nouvelle place (technique FLIP)
  function reordonner(grille, t) {
    const avant = new Map($$(".tv-carte", grille).map(c => [c.dataset.nom, c.getBoundingClientRect()]));
    trier(t).forEach(j => grille.appendChild($(`.tv-carte[data-nom="${CSS.escape(j.nom)}"]`, grille)));
    $$(".tv-carte", grille).forEach(c => {
      const a = avant.get(c.dataset.nom), b = c.getBoundingClientRect();
      c.style.transition = "none"; c.style.transform = `translate(${a.left - b.left}px,${a.top - b.top}px)`;
      requestAnimationFrame(() => { c.style.transition = "transform .7s var(--ease)"; c.style.transform = ""; });
    });
  }

  function remplir() {
    const t = T.treves[k], c = $("#treve-contenu");
    c.innerHTML = `${entete(t)}
      <section class="bloc verre">
        <div class="bloc-tete"><div><h2>Les internationaux</h2><p>Note de fraîcheur calculée pour le match de la reprise : survole-la pour son détail. Clique sur une carte pour ouvrir la fiche.</p></div>
          <div class="segment" id="tv-tri"><button data-p="min">Minutes jouées</button><button data-p="retour">Retour le plus tard</button><button data-p="fraicheur">Moins frais</button></div></div>
        <div class="tv-grille">${trier(t).map(carte).join("")}</div>
        ${restes(t)}
        <p class="note-bas">Retour : lendemain du dernier match de sa sélection. Temps possible : 90 minutes par match où il était sur la feuille.
          ext. : match à l'extérieur. ≈ : distance estimée (pas de données Sofascore). Les matchs de sa sélection sans lui sont tirés du calendrier Sofascore.</p>
      </section>`;
    const grille = $(".tv-grille", c);
    segmentTv($("#tv-tri", c), tri, p => { tri = p; reordonner(grille, t); });
    // pions de l'en-tête : bulle au survol ; un international mène à sa carte, un resté à sa fiche
    $$(".tv-pion", c).forEach(x => {
      x.onmousemove = e => montrerBulle(x.dataset.info, e.clientX, e.clientY);
      x.onmouseleave = cacherBulle;
      x.onclick = () => {
        cacherBulle();
        if (x.dataset.cible) { const k_ = $(`.tv-carte[data-nom="${CSS.escape(x.dataset.cible)}"]`, c);
          k_.scrollIntoView({behavior: "smooth", block: "center"}); k_.classList.remove("eclaire"); void k_.offsetWidth; k_.classList.add("eclaire"); }
        else { Joueur.preparer(x.dataset.nom); history.pushState(null, "", "#joueur-fiche"); allerA("joueur-fiche"); }
      };
    });
    $$(".tv-note[data-detail]", c).forEach(x => {
      x.onmousemove = e => { e.stopPropagation(); montrerBulle(x.dataset.detail, e.clientX, e.clientY); };
      x.onmouseleave = cacherBulle; });
    $$(".tv-carte, .tv-reste", c).forEach(x => x.onclick = () => {
      Joueur.preparer(x.dataset.nom); history.pushState(null, "", "#joueur-fiche"); allerA("joueur-fiche"); });
    // barres de minutes : remplissage progressif, carte par carte
    requestAnimationFrame(() => $$(".tv-carte", grille).forEach((carte, n) => {
      carte.style.animationDelay = `${n * 40}ms`;
      $$(".tv-b i", carte).forEach((b, i) => setTimeout(() => b.style.width = b.dataset.l, 250 + n * 40 + i * 70));
    }));
  }
  function segmentTv(el, actif, rappel) {
    const maj = v => { $$("button", el).forEach(b => b.classList.toggle("on", b.dataset.p === v));
      const b = $(`button[data-p="${v}"]`, el);
      el.style.setProperty("--x", b.offsetLeft + "px"); el.style.setProperty("--w", b.offsetWidth + "px"); };
    el.onclick = e => { const b = e.target.closest("button"); if (!b) return; maj(b.dataset.p); rappel(b.dataset.p); };
    requestAnimationFrame(() => maj(actif));
  }

  async function afficher() {
    if (!T) T = await fetch("data/treves.json").then(r => r.json());
    const sel = $("#tv-choix");
    if (!T.treves.length) { $("#treve-contenu").innerHTML = `<p class="meta-g">Aucune trêve internationale cette saison pour l'instant.</p>`; return; }
    if (k == null) k = T.treves.length - 1;
    sel.innerHTML = T.treves.map((t, i) => `<button data-p="${i}">${nomTreve(t)}</button>`).join("");
    segmentTv(sel, String(k), p => {
      k = +p; const c = $("#treve-contenu");
      c.classList.add("change"); setTimeout(() => { remplir(); c.classList.remove("change"); }, 200);
    });
    remplir();
  }
  return {afficher};
})();
