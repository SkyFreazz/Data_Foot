/* Rubrique Match : bandeau des matchs, en-tête, barres par joueur */
const Match = (() => {
  const CATS = {L1: ["Ligue 1", "#4f8bff"], LDC: ["Ligue des champions", "#f0b429"], CDF: ["Coupe de France", "#ff6a5c"],
    autres: ["Autres", "#2dd4bf"], selection: ["Sélection", "#a78bfa"]};
  const IND = {
    km: {nom: "Distance", unite: "km", dec: 2},
    hip: {nom: "Course > 20 km/h", unite: "%", dec: 1},
    sp: {nom: "Sprints", unite: "", dec: 0},
  };
  const HL_ = () => matchMedia("(max-width:600px)").matches ? 70 : 54;   // hauteur d'une ligne de joueur
  let D = null, idx = null, ind = "km";

  const charger = () => D ? Promise.resolve(D) : fetch("data/matchs.json").then(r => r.json()).then(d => (D = d));
  const f = (x, d = 0) => x == null ? "–" : Number(x).toLocaleString("fr-FR", {minimumFractionDigits: d, maximumFractionDigits: d});
  const av = j => j.photo ? `<span class="avatar" style="background-image:url('${j.photo}')"></span>`
    : `<span class="avatar initiales">${j.court.slice(0, 2).toUpperCase()}</span>`;
  const moyenne = k => { const v = D.matchs.map(m => m.equipe && m.equipe[k]).filter(x => x != null);
    return v.length ? v.reduce((a, b) => a + b, 0) / v.length : null; };

  /* ---------------- bandeau des matchs ---------------- */
  function bandeau(root) {
    const b = $("#bandeau", root);
    b.innerHTML = D.matchs.map((m, i) => `<button class="bm ${i === idx ? "on" : ""}" data-i="${i}" style="--c:${CATS[m.cat][1]}"
        title="${m.domicile ? "PSG – " + m.adversaire : m.adversaire + " – PSG"} · ${m.competition}">
        <span class="bm-logo">${m.logo ? `<img src="${m.logo}" alt="">` : m.adversaire.slice(0, 3)}</span>
        <b class="r-${m.resultat}">${m.domicile ? m.score_psg + "-" + m.score_adv : m.score_adv + "-" + m.score_psg}</b>
        <small>${new Date(m.date).toLocaleDateString("fr-FR", {day: "2-digit", month: "2-digit"})}</small></button>`).join("");
    b.onclick = e => { const x = e.target.closest(".bm"); if (x) choisir(+x.dataset.i); };
    $(".fl.g", root).onclick = () => idx > 0 && choisir(idx - 1);
    $(".fl.d", root).onclick = () => idx < D.matchs.length - 1 && choisir(idx + 1);
    $("#legende-cats", root).innerHTML = [...new Set(D.matchs.map(m => m.cat))]
      .map(c => `<span><i style="background:${CATS[c][1]}"></i>${CATS[c][0]}</span>`).join("");
    centrer(false);
  }
  function centrer(doux = true) {
    const b = $("#bandeau"), x = $(`.bm[data-i="${idx}"]`, b);
    if (x) b.scrollTo({left: x.offsetLeft - b.clientWidth / 2 + x.offsetWidth / 2, behavior: doux ? "smooth" : "auto"});
  }
  function choisir(i) {
    if (i === idx) return;
    idx = i;
    $$("#bandeau .bm").forEach(x => x.classList.toggle("on", +x.dataset.i === i));
    centrer();
    const c = $("#match-contenu");
    c.classList.add("change");
    setTimeout(() => { remplir(c); c.classList.remove("change"); }, 220);
  }

  /* ---------------- contenu d'un match ---------------- */
  function ecart(v, moy, unite, dec, points = false) {
    if (v == null || moy == null) return `<em>pas de données</em>`;
    const d = points ? v - moy : (v / moy - 1) * 100;
    const s = Math.abs(d) < (points ? .05 : .5) ? "dans la moyenne de la saison"
      : `${d > 0 ? "▲ +" : "▼ −"}${f(Math.abs(d), 1)} ${points ? "pt" : "%"} vs moyenne`;
    return `<em>${s}</em>`;
  }
  function remplir(c) {
    const m = D.matchs[idx], e = m.equipe;
    const [g, dr] = m.domicile ? [["PSG", D.psg_logo, m.score_psg], [m.adversaire, m.logo, m.score_adv]]
      : [[m.adversaire, m.logo, m.score_adv], ["PSG", D.psg_logo, m.score_psg]];
    const eq = ([n, l]) => `<span class="equipe">${l ? `<img src="${l}" alt="">` : ""}<span>${n}</span></span>`;
    const ont = m.joueurs.filter(j => j.min > 0), banc = m.joueurs.filter(j => !j.min);
    c.innerHTML = `
      <section class="verre match-tete apparait">
        <button class="bouton-clair m-png" id="m-png">⤓ Visuel PNG</button>
        <p class="etiquette" style="color:${CATS[m.cat][1]}">${m.competition}</p>
        <div class="tableau-score grand">${eq(g)}<span class="score"><b>${g[2]}</b><i>–</i><b>${dr[2]}</b></span>${eq(dr)}</div>
        <p class="meta">${[m.stade, new Date(m.date).toLocaleDateString("fr-FR", {weekday: "long", day: "numeric", month: "long", year: "numeric"}) + " · " + m.heure].filter(Boolean).join(" · ")}</p>
      </section>
      <div class="tuiles">
        <div class="tuile verre apparait"><small>Distance équipe</small><b>${e ? f(e.km, 1) + " km" : "–"}</b>${ecart(e && e.km, moyenne("km"), "km", 1)}</div>
        <div class="tuile verre apparait"><small>Course &gt; 20 km/h</small><b>${e ? f(e.hi_pct, 1) + " %" : "–"}</b>${ecart(e && e.hi_pct, moyenne("hi_pct"), "%", 1, true)}</div>
        <div class="tuile verre apparait"><small>Sprints</small><b>${e ? f(e.sprints) : "–"}</b>${ecart(e && e.sprints, moyenne("sprints"), "", 0)}</div>
        <div class="tuile verre apparait"><small>Joueurs utilisés</small><b>${ont.length}</b><em>${!e ? "pas de données" : e.estimes === e.mesures ? "valeurs estimées (pas de données Sofascore)" : e.estimes ? `dont ${e.estimes} estimé${e.estimes > 1 ? "s" : ""}` : "tous mesurés"}</em></div>
      </div>
      <section class="bloc verre apparait">
        <div class="bloc-tete"><div><h2>Les joueurs</h2><p>Survole une barre pour le détail, clique pour ouvrir la fiche.</p></div>
          <div class="segment" id="match-ind">${Object.entries(IND).map(([k, x]) => `<button data-p="${k}">${x.nom}</button>`).join("")}</div></div>
        <div class="legende-match" id="legende-match"></div>
        <div id="groupes"></div>
        ${banc.length ? `<p class="ligne-titre">Sur le banc sans entrer en jeu</p><div class="banc">${banc.map(j =>
          `<button class="chip discret" data-nom="${j.nom}">${av(j)}<b>${j.court}</b></button>`).join("")}</div>` : ""}
        <p class="note-bas">Habitudes : du 1<sup>er</sup> au 3<sup>e</sup> quartile de ses 15 derniers matchs mesurés avant celui-ci (20 min ou plus).
          En distance et en sprints, elles sont ramenées à ses minutes du jour, avec la correction des entrées courtes. L'écart est calculé par rapport à la borne dépassée
          (en points pour la course &gt; 20 km/h). Pas de comparaison pour les gardiens ni pour les valeurs estimées.</p>
      </section>`;
    // groupes
    const conn = ont.some(j => j.titulaire != null);
    const grp = conn ? [["Titulaires", ont.filter(j => j.titulaire)], ["Entrés en jeu", ont.filter(j => !j.titulaire)]]
      : [["Ont joué", ont]];
    $("#groupes", c).innerHTML = grp.filter(([, js]) => js.length).map(([t, js], n) =>
      `<p class="ligne-titre">${t} <span>${js.length}</span></p><div class="barres-j" data-g="${n}"></div>`).join("");
    grp.filter(([, js]) => js.length).forEach(([, js], n) => construire($(`.barres-j[data-g="${n}"]`, c), js));
    Joueur_segment($("#match-ind", c), ind, k => { ind = k; dessiner(c); });
    $("#m-png", c).onclick = () => apercuPNG({titre: "Visuel « Bilan physique »", rendre: o => visuelBilan(m, o),
      nom: o => `bilan_${m.date}_${m.adversaire.replace(/\s+/g, "_")}_${o.ind}`,
      options: [{k: "ind", nom: "Indicateur", type: "choix", val: ind === "km" || ind === "hip" || ind === "sp" ? ind : "km",
                 choix: Object.entries(IND).map(([k, x]) => [k, x.nom])},
                {k: "couleurs", nom: "Couleurs selon ses habitudes", val: true},
                {k: "pct", nom: "% > 20 km/h dans les barres", val: true}]});
    $$(".banc .chip", c).forEach(b => b.onclick = () => ouvrirFiche(b.dataset.nom));
    $$(".apparait", c).forEach((el, i) => { el.style.transitionDelay = `${Math.min(i, 6) * 60}ms`; observateur.observe(el); });
    requestAnimationFrame(() => dessiner(c, true));
  }

  function construire(zone, js) {
    zone.style.height = js.length * HL_() + "px";
    zone.innerHTML = js.map(j => `<div class="bj ${j.km == null ? "sans" : ""} ${j.estime ? "estime" : ""}" data-nom="${j.nom}">
        <div class="bj-qui">${av(j)}<span><b>${j.court}</b><small>${j.min}'${j.estime ? " · estimé" : ""}${j.gardien ? " · gardien" : ""}</small></span></div>
        <div class="bj-piste"><span class="bj-barre"></span></div>
        <div class="bj-val"><b></b><small></small></div></div>`).join("");
    zone._js = js;
    $$(".bj", zone).forEach((el, n) => {
      const j = js[n];
      el.onmousemove = e => montrerBulle(bulleJ(j, ind), e.clientX, e.clientY);
      el.onmouseleave = cacherBulle;
      el.onclick = () => ouvrirFiche(j.nom);
    });
  }

  /* position par rapport à ses habitudes (1er–3e quartile de ses 15 derniers matchs) */
  function habitude(j, k) {
    const v = j[k], r = j.ref && j.ref[k];
    if (v == null || !r) return null;
    const pts = k === "hip";      // pour un pourcentage, l'écart se lit en points
    if (v > r[1]) return {z: 2, txt: "au-dessus de ses habitudes", fl: "▲", e: pts ? v - r[1] : (v / r[1] - 1) * 100, pts, r};
    if (v < r[0]) return {z: 0, txt: "sous ses habitudes", fl: "▼", e: pts ? r[0] - v : (1 - v / r[0]) * 100, pts, r};
    return {z: 1, txt: "dans ses habitudes", fl: "", e: 0, pts, r};
  }
  const ecartTxt = h => h.z === 1 ? h.txt : `${h.z === 2 ? "+" : "−"}${f(h.e, 1)} ${h.pts ? "pt" : "%"} ${h.fl} ${h.txt}`;

  function dessiner(c, premier = false) {
    const zones = $$(".barres-j", c);
    const tous = zones.flatMap(z => z._js);
    const vmax = Math.max(...tous.map(j => j[ind] || 0)) * 1.02 || 1;
    $("#legende-match", c).innerHTML = `<span><i class="z0"></i>sous ses habitudes</span><span><i class="z1"></i>dans ses habitudes</span>
      <span><i class="z2"></i>au-dessus de ses habitudes</span><span><i class="zn"></i>pas de référence (gardiens, valeurs estimées)</span>`;
    zones.forEach(z => {
      const js = z._js;
      const ordre = [...js].sort((a, b) => (b[ind] ?? -1) - (a[ind] ?? -1));
      $$(".bj", z).forEach((el, n) => {
        const j = js[n], v = j[ind], h = habitude(j, ind);
        el.style.transform = `translateY(${ordre.indexOf(j) * HL_()}px)`;
        el.style.transitionDelay = premier ? `${ordre.indexOf(j) * 35}ms` : "0ms";
        const barre = $(".bj-barre", el);
        barre.style.width = v == null ? "0" : `${v / vmax * 100}%`;
        barre.className = "bj-barre " + (h ? "z" + h.z : "zn");
        $(".bj-val b", el).textContent = v == null ? "–" : f(v, IND[ind].dec) + (IND[ind].unite ? " " + IND[ind].unite : "");
        $(".bj-val small", el).textContent = v == null ? "pas de données" : h ? ecartTxt(h) : "";
      });
    });
  }

  function bulleJ(j, k) {
    const x = IND[k];
    if (j[k] == null) return `<b>${j.nom}</b> · ${j.min}'<br>Pas de données physiques`;
    const u = x.unite ? " " + x.unite : "", h = habitude(j, k);
    return `<b>${j.nom}</b> · ${j.min}'${j.estime ? " · valeurs estimées" : ""}<br>${x.nom} : <b>${f(j[k], x.dec)}${u}</b><br>
      ${h ? `<span class="bulle-hab z${h.z}">${h.txt[0].toUpperCase() + h.txt.slice(1)}</span><br>
      <span class="bulle-doux">Ses habitudes : entre ${f(h.r[0], x.dec)} et ${f(h.r[1], x.dec)}${u}</span>`
        : `<span class="bulle-doux">${j.gardien ? "Gardien : pas de comparaison" : "Pas assez de matchs de référence"}</span>`}`;
  }

  /* ---------------- visuel PNG « Bilan physique » (1080 × 1350) ---------------- */
  const COUL_HAB = ["#3fbf7f", "#e0b43c", "#e4553f"];
  function visuelBilan(m, o) {
    const k = o.ind, x = IND[k], e = m.equipe, d = new Date(m.date + "T" + (m.heure || "00:00"));
    const [g, dr] = m.domicile ? [["PSG", D.psg_logo, m.score_psg], [m.adversaire, m.logo, m.score_adv]]
      : [[m.adversaire, m.logo, m.score_adv], ["PSG", D.psg_logo, m.score_psg]];
    const js = m.joueurs.filter(j => j.min > 0 && j[k] != null).sort((a, b) => b[k] - a[k]);
    const vmax = Math.max(...js.map(j => j[k]), 1) * 1.04;
    const conn = js.some(j => j.titulaire != null);
    const grp = (conn ? [["Titulaires", js.filter(j => j.titulaire)], ["Entrés en jeu", js.filter(j => !j.titulaire)]] : [["", js]])
      .filter(([, l]) => l.length);
    const h = Math.min(54, (840 - (conn ? grp.length * 34 : 0)) / Math.max(js.length, 1));
    const ph = j => j.photo ? `<span class="v-ph" style="background-image:url('${j.photo}')"></span>` : `<span class="v-ph v-init">${j.court.slice(0, 2).toUpperCase()}</span>`;
    const tuile = (lib, val, sous) => `<div class="vb-t"><small>${lib}</small><b>${val}</b>${sous ? `<em>${sous}</em>` : ""}</div>`;
    const ec = (v, mo, pts) => { if (v == null || mo == null) return ""; const dd = pts ? v - mo : (v / mo - 1) * 100;
      return Math.abs(dd) < (pts ? .05 : .5) ? "dans la moyenne" : `${dd > 0 ? "▲ +" : "▼ −"}${f(Math.abs(dd), 1)} ${pts ? "pt" : "%"} vs moyenne`; };
    const ligne = j => {
      const hb = habitude(j, k), coul = o.couleurs ? (hb ? COUL_HAB[hb.z] : "#53617c") : "#6f84b3";
      // part > 20 km/h : segment plus foncé au début de la barre, chiffre juste après
      const pct = o.pct && k === "km" && j.hip != null
        ? `<span class="vb-hi" style="width:${Math.min(j.hip, 100)}%"></span><i>${f(j.hip, 1)} %</i>` : "";
      return `<div class="vb-l" style="height:${h}px">${ph(j)}<span class="vb-nom"><b>${j.court}</b><small>${j.min}'${j.estime ? " · estimé" : ""}</small></span>
        <span class="vb-piste"><span class="vb-barre ${j.estime ? "est" : ""}" style="width:${j[k] / vmax * 100}%;background:${coul}">${pct}</span></span>
        <b class="vb-v">${f(j[k], x.dec)}${x.unite ? " " + x.unite : ""}</b></div>`; };
    const lignes = grp.map(([t, l]) => (t ? `<p class="vb-grp">${t} <span>${l.length}</span></p>` : "") + l.map(ligne).join("")).join("");
    return `<div class="visuel vb">
      <div class="v-halo h1"></div><div class="v-halo h2"></div>
      <div class="v-haut">
        <div><h1 class="v-titre">BILAN <em>PHYSIQUE</em></h1>
          <p class="v-match"><b>${g[0]} ${g[2]} – ${dr[2]} ${dr[0]}</b></p><p class="v-comp">${m.competition}</p></div>
        <div class="v-droite"><span class="v-logos">${g[1] ? `<img src="${g[1]}" alt="">` : ""}${dr[1] ? `<img src="${dr[1]}" alt="">` : ""}</span>
          <p class="v-date">${majuscule(d.toLocaleDateString("fr-FR", {weekday: "long", day: "numeric", month: "long"}))}${m.heure ? " · " + m.heure.replace(":", "h") : ""}</p>
          ${m.stade ? `<p class="v-stade">${m.stade}</p>` : ""}</div>
      </div>
      <div class="vb-tuiles">
        ${tuile("Distance équipe", e ? f(e.km, 1) + " km" : "–", e && ec(e.km, moyenne("km")))}
        ${tuile("Course &gt; 20 km/h", e ? f(e.hi_pct, 1) + " %" : "–", e && ec(e.hi_pct, moyenne("hi_pct"), true))}
        ${tuile("Sprints", e ? f(e.sprints) : "–", e && ec(e.sprints, moyenne("sprints")))}
        ${tuile("Joueurs utilisés", m.joueurs.filter(j => j.min > 0).length, "")}
      </div>
      <div class="vb-tete"><p class="v-rub">${x.nom} par joueur</p>
        ${o.couleurs ? `<span class="vb-leg"><i style="background:${COUL_HAB[0]}"></i>sous ses habitudes<i style="background:${COUL_HAB[1]}"></i>dans ses habitudes<i style="background:${COUL_HAB[2]}"></i>au-dessus</span>` : ""}</div>
      <div class="vb-liste">${lignes || `<p class="v-liste">Pas de données pour ce match.</p>`}</div>
      <p class="v-pied">Données : Sofascore${o.couleurs ? " · habitudes : 1er au 3e quartile de ses 15 derniers matchs" : ""}${o.pct && k === "km" ? " · partie foncée et % : distance parcourue au-dessus de 20 km/h" : ""}</p>
    </div>`;
  }

  function ouvrirFiche(nom) {
    cacherBulle();
    Joueur.preparer(nom);
    history.pushState(null, "", "#joueur-fiche");
    allerA("joueur-fiche");
  }

  // sélecteur segmenté (même comportement que la rubrique Joueur)
  function Joueur_segment(el, actif, rappel) {
    const maj = v => { $$("button", el).forEach(b => b.classList.toggle("on", b.dataset.p === v));
      const b = $(`button[data-p="${v}"]`, el);
      el.style.setProperty("--x", b.offsetLeft + "px"); el.style.setProperty("--w", b.offsetWidth + "px"); };
    el.onclick = e => { const b = e.target.closest("button"); if (!b) return; maj(b.dataset.p); rappel(b.dataset.p); };
    requestAnimationFrame(() => maj(actif));
  }

  async function afficher() {
    await charger();
    const root = $("#page-match");
    if (idx == null) idx = D.matchs.length - 1;
    bandeau(root);
    remplir($("#match-contenu"));
  }
  return {afficher, dernier: () => { idx = null; }};
})();
