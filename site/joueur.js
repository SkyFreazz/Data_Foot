/* Rubrique Joueur : Fiche · Comparatif · Blessures */
const Joueur = (() => {
  const CATS = [["L1", "Ligue 1", "#4f8bff"], ["LDC", "Ligue des champions", "#f0b429"], ["CDF", "Coupe de France", "#ff6a5c"],
    ["autres", "Autres", "#2dd4bf"], ["selection", "Sélection", "#a78bfa"]];
  const COUL_CAT = Object.fromEntries(CATS.map(([k, , c]) => [k, c]));
  const LIGNES = ["Gardiens", "Défenseurs", "Milieux", "Attaquants", "Autres"];
  const COUL_NIV = {"frais": "#3fbf7f", "à gérer": "#f0b429", "à préserver": "#da291c"};
  const VERT = "#3fbf7f", ROUGE = "#ff5a4c";
  let D = null, sous = "fiche", ouvert = null, filtres = new Set(["L1", "LDC", "CDF", "autres", "selection"]);
  let choix = [], periode = "saison", matchChoisi = null, blessuresDe = null;

  const charger = () => D ? Promise.resolve(D) : fetch("data/joueurs.json").then(r => r.json()).then(d => (D = d));
  const parNom = nom => D.joueurs.find(j => j.nom === nom);
  const av = (j, cls = "avatar") => j.photo
    ? `<span class="${cls}" role="img" aria-label="${j.court}" style="background-image:url('${j.photo}')"></span>`
    : `<span class="${cls} initiales">${j.court.slice(0, 2).toUpperCase()}</span>`;
  const dateC = s => new Date(s).toLocaleDateString("fr-FR", {day: "2-digit", month: "2-digit"});
  const dateL = s => new Date(s).toLocaleDateString("fr-FR", {day: "numeric", month: "long", year: "numeric"});

  /* ---------------- calculs ---------------- */
  function stats(j, lignes) {
    // moyennes comparées aux habitudes : matchs réellement mesurés ; cumuls : estimations comprises
    const jouees = lignes.filter(m => m.min > 0), mes = jouees.filter(m => m.km != null && m.min >= 20 && !m.est);
    const club = lignes.filter(m => m.psg);
    const possibles = D.matchs_psg.filter(m => (periodeIds ? periodeIds.has(m.id) : filtres.has(m.cat)))
      .reduce((a, m) => a + m.duree, 0);
    const minClub = club.reduce((a, m) => a + m.min, 0);
    const somme = k => mes.reduce((a, m) => a + (m[k] || 0), 0);
    const moy = k => mes.length ? mes.reduce((a, m) => a + m[k], 0) / mes.length : null;
    const km = jouees.filter(m => m.km != null).reduce((a, m) => a + m.km, 0);
    return {
      matchs: jouees.length, minutes: jouees.reduce((a, m) => a + m.min, 0),
      km: jouees.some(m => m.km != null) ? km : null,
      sprints: jouees.some(m => m.sp != null) ? jouees.reduce((a, m) => a + (m.sp || 0), 0) : null,
      expo: possibles ? minClub / possibles * 100 : null, expoMin: minClub,
      km90: moy("km90"), sp90: moy("sp90"), hip: somme("km") ? somme("hi") / somme("km") * 100 : null, n_mes: mes.length,
    };
  }
  let periodeIds = null;   // ensemble d'ids de matchs quand la période n'est pas « saison »
  const lignesFiltrees = j => j.matchs.filter(m => periodeIds ? periodeIds.has(m.id) : filtres.has(m.cat));

  /* position dans 3 tiers fixes : sous ses habitudes · dans ses habitudes · au-dessus */
  function tiers(v, ref) {
    if (v == null || !ref) return null;
    const [a, b] = ref, e = Math.max(b - a, 1e-6);
    const t = v < a ? Math.max(0, (v - (a - e)) / e) / 3 : v > b ? 2 / 3 + Math.min(1, (v - b) / e) / 3 : 1 / 3 + (v - a) / e / 3;
    return {pos: t, zone: v < a ? 0 : v > b ? 2 : 1};
  }
  const jauge = (v, ref) => {
    const t = tiers(v, ref);
    if (!t) return `<div class="tiers vide"><span>pas de référence</span></div>`;
    return `<div class="tiers"><i></i><i></i><i></i><b class="curseur z${t.zone}" data-pos="${(t.pos * 100).toFixed(1)}%"></b></div>`;
  };

  /* ---------------- grille de l'effectif ---------------- */
  function grille(conteneur, {selection = [], badges = false} = {}) {
    const groupes = LIGNES.map(l => [l, D.joueurs.filter(j => j.ligne === l)]).filter(([, js]) => js.length);
    conteneur.innerHTML = groupes.map(([l, js]) => `<div class="ligne-effectif" data-ligne="${l}">
      <p class="ligne-titre">${l}</p><div class="ligne-joueurs">${js.map(j => {
        const n = selection.indexOf(j.nom);
        return `<button class="jcarte ${n >= 0 ? "choisi" : ""} ${ouvert === j.nom && !badges ? "ouvert" : ""}" data-nom="${j.nom}">
          <span class="jphoto">${av(j)}${j.etat.type === "blesse" ? `<span class="croix">✚</span>` : ""}
          ${j.etat.type === "repos" ? `<span class="lune" title="${j.etat.texte}">☾</span>` : ""}
          ${badges && n >= 0 ? `<span class="num">${n + 1}</span>` : ""}</span><span class="jnom">${j.court}</span></button>`;
      }).join("")}</div></div>`).join("");
  }

  /* ---------------- FICHE ---------------- */
  function fiche(root) {
    root.innerHTML = `<p class="consigne">Clique sur un joueur pour ouvrir sa fiche.</p><div class="effectif-grille" id="g-fiche"></div>`;
    const g = $("#g-fiche", root);
    grille(g);
    g.addEventListener("click", e => {
      const c = e.target.closest(".jcarte"); if (!c) return;
      const nom = c.dataset.nom;
      const deja = $(".panneau-fiche", g);
      const fermerPuis = suite => {
        if (!deja) return suite();
        deja.classList.remove("deplie"); $$(".jcarte.ouvert", g).forEach(x => x.classList.remove("ouvert"));
        setTimeout(() => { deja.remove(); suite(); }, 320);
      };
      if (ouvert === nom) { ouvert = null; fermerPuis(() => {}); return; }
      ouvert = nom;
      fermerPuis(() => {
        c.classList.add("ouvert");
        const p = document.createElement("div"); p.className = "panneau-fiche verre";
        c.closest(".ligne-effectif").after(p);
        remplirFiche(p, parNom(nom));
        requestAnimationFrame(() => requestAnimationFrame(() => p.classList.add("deplie")));
        setTimeout(() => p.scrollIntoView({behavior: "smooth", block: "nearest"}), 200);
      });
    });
    if (ouvert) { const c = $(`.jcarte[data-nom="${CSS.escape(ouvert)}"]`, g); ouvert = null; c && c.click(); }
  }

  function chipsFiltres(cible, rappel) {
    cible.innerHTML = CATS.map(([k, nom, c]) => `<button class="filtre ${filtres.has(k) ? "on" : ""}" data-cat="${k}" style="--c:${c}">
      <span class="point" style="background:${c}"></span>${nom}</button>`).join("");
    cible.onclick = e => {
      const b = e.target.closest(".filtre"); if (!b) return;
      const k = b.dataset.cat;
      if (filtres.has(k) && filtres.size === 1) return;    // au moins une compétition
      filtres.has(k) ? filtres.delete(k) : filtres.add(k);
      b.classList.toggle("on"); rappel();
    };
  }

  function etatHtml(j) {
    const e = j.etat;
    if (e.type === "blesse") return `<span class="etat blesse">✚ Blessé</span>`;
    if (e.type === "repos") return `<span class="etat repos">☾ ${e.texte}</span>`;
    return `<span class="etat dispo">Disponible${e.note != null ? ` · fraîcheur <b style="color:${COUL_NIV[e.niveau]}">${e.note}</b>` : ""}</span>`;
  }

  function remplirFiche(p, j) {
    p.innerHTML = `<div class="pf-interieur">
      <button class="fermer" aria-label="Fermer la fiche">×</button>
      <div class="pf-tete">${av(j, "avatar grand")}<div><h2>${j.nom}</h2>
        <p class="pf-meta">${j.postes.map(x => `<span class="poste">${x}</span>`).join("")}${j.age ? `<span>${j.age} ans</span>` : ""}</p>
        ${etatHtml(j)}</div>
        <button class="bouton-clair pf-png">⤓ Visuel PNG</button></div>
      <div class="filtres" data-r="filtres"></div>
      <div class="pf-corps" data-r="corps"></div></div>`;
    $(".fermer", p).onclick = () => $(`.jcarte[data-nom="${CSS.escape(j.nom)}"]`).click();
    const corps = $('[data-r="corps"]', p);
    const dessiner = () => {
      const lignes = lignesFiltrees(j), s = stats(j, lignes);
      const der = [...j.matchs].reverse().find(m => m.min > 0);
      corps.innerHTML = `
        <p class="sous-titre">Sa saison ${D.saison}</p>
        <div class="pf-tuiles">
          ${tuile("Matchs joués", s.matchs)}${tuile("Minutes", s.minutes)}
          ${tuile("Exposition", s.expo == null ? "–" : `${fmt(s.expoMin)} min`, s.expo == null ? "" : `(${fmt(s.expo)} %) des minutes du PSG`)}
          ${tuile("Km / 90", s.km90, "", 1, jauge(s.km90, j.ref.km90))}
          ${tuile("Sprints / 90", s.sp90, "", 1, jauge(s.sp90, j.ref.sp90))}
          ${tuile("Course > 20 km/h", s.hip, "% de sa distance", 1, jauge(s.hip, j.ref.hip))}
        </div>
        <p class="legende-tiers"><span><i class="z0"></i>sous ses habitudes</span><span><i class="z1"></i>dans ses habitudes</span><span><i class="z2"></i>au-dessus</span></p>
        ${der ? `<p class="sous-titre">Son dernier match · ${der.adversaire} · ${dateL(der.date)}${der.est ? " · données estimées" : ""}</p>
        <div class="pf-dernier">
          ${barreDernier("Temps de jeu", der.min + "'", der.min, j.ref.min)}
          ${der.km != null ? barreDernier("Km / 90", fmt(der.km90, 1), der.km90, der.est ? null : j.ref.km90) + barreDernier("Course > 20 km/h", fmt(der.hip, 1) + " %", der.hip, der.est ? null : j.ref.hip)
            + barreDernier("Sprints / 90", fmt(der.sp90, 1), der.sp90, der.est ? null : j.ref.sp90) : `<p class="meta-g">Données physiques non mesurées pour ce match.</p>`}
        </div>` : ""}
        <p class="sous-titre">Match par match <span class="note-sous">point en pointillé : données estimées</span></p>
        <div class="pf-courbes"><div class="courbe-j" data-k="min" data-t="Temps de jeu (min)"></div><div class="courbe-j" data-k="km90" data-t="Km / 90"></div><div class="courbe-j" data-k="hip" data-t="% > 20 km/h"></div></div>
        <p class="sous-titre">Blessures depuis 2023</p><div class="frise" data-r="frise"></div>`;
      $$(".courbe-j", corps).forEach(c => {
        const pts = serieCourbe(j, c.dataset.k);
        courbe(c, pts, c.dataset.k, j.ref[c.dataset.k]);
        c.title = "Clique pour agrandir";
        c.onclick = () => agrandir(c, pts, c.dataset.k, j.ref[c.dataset.k], `${j.court} · ${c.dataset.t}`);
      });
      frise($('[data-r="frise"]', corps), j, false);
      requestAnimationFrame(() => {
        $$(".compte", corps).forEach(compter);
        $$(".curseur", corps).forEach((b, i) => setTimeout(() => b.style.left = b.dataset.pos, 120 + i * 60));
      });
    };
    chipsFiltres($('[data-r="filtres"]', p), dessiner);
    dessiner();
    $(".pf-png", p).onclick = () => apercuPNG({titre: `Visuel « Fiche joueur » · ${j.court}`, rendre: o => visuelFiche(j, o),
      nom: o => `fiche_${j.court.normalize("NFD").replace(/[^A-Za-z-]/g, "")}_${o.ind}`,
      options: [{k: "ind", nom: "Courbe", type: "choix", val: "km", choix: [["km", "Distance (km)"], ["hi", "Course > 20 km/h (km)"], ["sp", "Sprints"]]},
                {k: "dernier", nom: "Dernier match", val: true}, {k: "bless", nom: "Blessures", val: true}]});
  }

  /* ---------------- visuel PNG « Fiche joueur » (1080 × 1350) ---------------- */
  const COUL_Z = ["#3fbf7f", "#e0b43c", "#e4553f"];
  const NOM_CAT = {L1: "Ligue 1", LDC: "Ligue des champions", CDF: "Coupe de France", autres: "autres compétitions", selection: "sélection"};
  /* habitudes en valeurs brutes pour son dernier match : quartiles de ses 15 matchs mesurés précédents (≥ 20 min),
     calculés « par 90 » puis ramenés à ses minutes du jour (même méthode que la page Match) */
  function habDernier(j, der) {
    if (der.est || der.km == null || !der.km90) return null;
    const h = j.matchs.filter(m => m.date < der.date && m.min >= 20 && !m.est && m.km90 != null && m.hip != null).slice(-15);
    if (h.length < 5) return null;
    const qq = a => { const s = [...a].sort((x, y) => x - y), q = p => { const i = (s.length - 1) * p, b = Math.floor(i);
      return s[b] + (s[Math.min(b + 1, s.length - 1)] - s[b]) * (i - b); }; return [q(.25), q(.75)]; };
    const rk = der.km / der.km90, rs = der.sp90 ? der.sp / der.sp90 : null;
    return {km: qq(h.map(m => m.km90)).map(x => x * rk), hi: qq(h.map(m => m.km90 * m.hip / 100)).map(x => x * rk),
            sp: rs == null ? null : qq(h.filter(m => m.sp90 != null).map(m => m.sp90)).map(x => x * rs)};
  }
  function visuelFiche(j, o) {
    const lignes = lignesFiltrees(j), s = stats(j, lignes);
    const der = [...lignes].reverse().find(m => m.min > 0);
    const hd = der && habDernier(j, der);
    const comps = CATS.map(c => c[0]).every(c => filtres.has(c)) ? "Toutes compétitions"
      : CATS.filter(([c]) => filtres.has(c)).map(([c]) => NOM_CAT[c]).join(" · ");
    const vj = (v, ref) => { const t = tiers(v, ref);       // jauge statique : 3 tiers + curseur
      return t ? `<span class="vf-j"><i></i><i></i><i></i><b style="left:${(t.pos * 100).toFixed(1)}%;background:${COUL_Z[t.zone]}"></b></span>`
        : `<span class="vf-j vide">pas de référence</span>`; };
    const tz = (v, ref) => { const t = tiers(v, ref); return t ? ["sous ses habitudes", "dans ses habitudes", "au-dessus de ses habitudes"][t.zone] : ""; };
    const tuile = (lib, val, sous, jg = "") => `<div class="vf-t"><small>${lib}</small><b>${val}</b>${sous ? `<em>${sous}</em>` : ""}${jg}</div>`;
    const e = j.etat;
    const etat = e.type === "blesse" ? `<span class="vf-etat" style="--a:#da291c">✚ Blessé</span>`
      : e.type === "repos" ? `<span class="vf-etat" style="--a:#8f98ab">${e.texte}</span>`
      : `<span class="vf-etat" style="--a:${COUL_NIV[e.niveau] || "#3fbf7f"}">Disponible${e.note != null ? ` · fraîcheur <b>${e.note}</b>` : ""}</span>`;
    const nomL = j.nom.length, deux = nomL > 15, tN = deux ? 76 : 88;
    const parts = j.nom.split(" "), prenom = parts.length > 1 ? parts[0] : "", nom = parts.length > 1 ? parts.slice(1).join(" ") : j.nom;

    // courbe (matchs joués et mesurés), bande = habitudes
    const k = o.ind, pts = serieCourbe(j, k);   // valeurs brutes du match, matchs non joués compris
    // bande « ses habitudes » : 1er–3e quartile de ses 15 derniers matchs mesurés d'au moins 20 min
    const ref = (() => { const h = j.matchs.filter(m => m.min >= 20 && !m.est && m[k] != null).slice(-15).map(m => m[k]).sort((a, b) => a - b);
      if (h.length < 5) return null; const q = p => { const i = (h.length - 1) * p, b = Math.floor(i); return h[b] + (h[Math.min(b + 1, h.length - 1)] - h[b]) * (i - b); };
      return [q(.25), q(.75)]; })();
    const decK = {km: 1, hi: 2, sp: 0}[k];
    const Hc = 340 + (o.dernier ? 0 : 150) + (o.bless ? 0 : 110) - (deux ? 50 : 0), L = 952, g = 66, dr = 12, hh = 14, bb = 34;
    let svg = `<p class="vf-vide">Pas assez de matchs mesurés.</p>`;
    const joues = pts.filter(m => !m.nonJoue);
    if (joues.length >= 2) {
      // valeurs brutes : un match non joué vaut 0 et reste relié à la courbe
      const val = m => m.nonJoue ? 0 : m[k];
      const y1 = Math.max(...joues.map(m => m[k]).concat(ref || [])) * 1.08, y0 = 0;
      const X = i => g + i * (L - g - dr) / (pts.length - 1), Y = v => hh + (1 - (v - y0) / (y1 - y0)) * (Hc - bb - hh);
      const mois = []; pts.forEach((m, i) => { const c = m.date.slice(0, 7); if (!mois.some(x => x[0] === c)) mois.push([c, i]); });
      const pasM = Math.ceil(mois.length / 8);
      svg = `<svg width="${L}" height="${Hc}" viewBox="0 0 ${L} ${Hc}">
        ${ref ? `<rect x="${g}" width="${L - g - dr}" y="${Y(ref[1])}" height="${Y(ref[0]) - Y(ref[1])}" fill="rgba(224,180,60,.13)"/>` : ""}
        <line x1="${g}" x2="${L - dr}" y1="${Y(0)}" y2="${Y(0)}" stroke="rgba(238,241,247,.15)"/>
        ${[0, y1 / 2, y1 * .9].map(v => `<text x="${g - 10}" y="${Y(v) + 6}" text-anchor="end" class="vf-ax">${v === 0 ? "0" : fmt(v, decK)}</text>`).join("")}
        ${mois.filter((_, n) => n % pasM === 0).map(([c, i]) => `<text x="${X(i)}" y="${Hc - 6}" text-anchor="middle" class="vf-ax">${new Date(c + "-01").toLocaleDateString("fr-FR", {month: "short"})}</text>`).join("")}
        <path d="${pts.map((m, i) => `${i ? "L" : "M"}${X(i).toFixed(1)},${Y(val(m)).toFixed(1)}`).join("")}" fill="none" stroke="rgba(238,241,247,.55)" stroke-width="2.5" stroke-linejoin="round"/>
        ${pts.map((m, i) => { const c = COUL_CAT[m.cat];
          if (m.nonJoue) return `<circle cx="${X(i)}" cy="${Y(0)}" r="6" fill="#05080f" stroke="${c}" stroke-width="2.5"/>`;
          return m.est ? `<circle cx="${X(i)}" cy="${Y(m[k])}" r="6" fill="#05080f" stroke="${c}" stroke-width="2.5" stroke-dasharray="3 2.5"/>`
            : `<circle cx="${X(i)}" cy="${Y(m[k])}" r="6.5" fill="${c}" stroke="#05080f" stroke-width="2.5"/>`; }).join("")}
      </svg>`;
    }
    const cats = CATS.filter(([c]) => pts.some(m => m.cat === c)), nj = pts.filter(m => m.nonJoue).length;

    // frise des blessures
    let frise = "";
    if (o.bless) {
      const debut = new Date("2023-07-01"), fin = new Date(), et = fin - debut;
      const pos = d => Math.max(0, Math.min(100, (new Date(d) - debut) / et * 100));
      const sais = []; for (let a = 2023; a <= fin.getFullYear(); a++) if (new Date(`${a}-07-01`) < fin) sais.push(a);
      const tot = j.blessures.reduce((a, b) => a + (b.jours || 0), 0);
      frise = `<p class="v-rub">Blessures depuis 2023 <span>${j.blessures.length ? `${j.blessures.length} blessure${j.blessures.length > 1 ? "s" : ""} · ${fmt(tot)} jours d'absence` : "aucune"}</span></p>
        <div class="vf-frise">${sais.map((a, i) => `<span class="vf-sais ${i % 2 ? "" : "p"}" style="left:${pos(`${a}-07-01`)}%;width:${pos(`${a + 1}-07-01`) - pos(`${a}-07-01`)}%"><em>${a}-${String(a + 1).slice(2)}</em></span>`).join("")}
          ${j.blessures.map(b => { const f = b.fin && new Date(b.fin) < fin ? b.fin : fin.toISOString().slice(0, 10);
            return `<span class="vf-bl" style="left:${pos(b.debut)}%;width:${Math.max(pos(f) - pos(b.debut), .6)}%"></span>`; }).join("")}</div>`;
    }

    return `<div class="visuel vf">
      <div class="v-halo h1"></div><div class="v-halo h2"></div>
      <div class="vf-haut">
        ${j.photo ? `<span class="v-ph vf-ph" style="background-image:url('${j.photo}')"></span>` : `<span class="v-ph v-init vf-ph">${j.court.slice(0, 2).toUpperCase()}</span>`}
        <div class="vf-id"><p class="vf-sur">FICHE JOUEUR</p>
          <h1 class="vf-nom" style="font-size:${tN}px">${prenom ? prenom.toUpperCase() + " " : ""}<em>${nom.toUpperCase()}</em></h1>
          <p class="vf-meta">${j.postes.map(x => `<span>${x}</span>`).join("")}${j.age ? `${j.age} ans` : ""}</p>${etat}</div>
        <div class="v-droite">${DATA && DATA.psg_logo ? `<span class="v-logos"><img src="${DATA.psg_logo}" alt=""></span>` : ""}
          <p class="v-date">Saison ${D.saison}</p><p class="v-stade">${comps}</p></div>
      </div>
      <p class="v-rub">Sa saison</p>
      <div class="vf-tuiles">
        ${tuile("Matchs joués", s.matchs, "")}${tuile("Minutes", fmt(s.minutes), "")}
        ${tuile("Exposition", s.expo == null ? "–" : fmt(s.expo) + " %", s.expo == null ? "" : "des minutes du PSG")}
        ${tuile("Km / 90", s.km90 == null ? "–" : fmt(s.km90, 1), tz(s.km90, j.ref.km90), vj(s.km90, j.ref.km90))}
        ${tuile("Course &gt; 20 km/h", s.hip == null ? "–" : fmt(s.hip, 1) + " %", tz(s.hip, j.ref.hip), vj(s.hip, j.ref.hip))}
        ${tuile("Sprints / 90", s.sp90 == null ? "–" : fmt(s.sp90, 1), tz(s.sp90, j.ref.sp90), vj(s.sp90, j.ref.sp90))}
      </div>
      ${o.dernier && der ? `<p class="v-rub">Son dernier match <span>${der.adversaire} · ${new Date(der.date).toLocaleDateString("fr-FR", {day: "numeric", month: "long"})}${der.est ? " · estimé" : ""}</span></p>
        <div class="vf-tuiles q">
          ${tuile("Temps de jeu", der.min + "'", "", vj(der.min, j.ref.min))}
          ${tuile("Distance", der.km == null ? "–" : fmt(der.km, 2) + " km", "", vj(der.km, hd && hd.km))}
          ${tuile("Course &gt; 20 km/h", der.hi == null ? "–" : fmt(der.hi, 2) + " km", "", vj(der.hi, hd && hd.hi))}
          ${tuile("Sprints", der.sp == null ? "–" : fmt(der.sp), "", vj(der.sp, hd && hd.sp))}
        </div>` : ""}
      <div class="vf-tete"><p class="v-rub">${{km: "Distance (km)", hi: "Course &gt; 20 km/h (km)", sp: "Sprints"}[k]} match par match</p>
        <span class="vb-leg">${ref ? `<i class="vf-hab"></i>ses habitudes` : ""}${cats.map(([ck, , c]) => `<i style="background:${c}"></i>${{L1: "L1", LDC: "LDC", CDF: "CDF", autres: "Autres", selection: "Sélection"}[ck]}`).join("")}${nj ? `<i class="vf-nj"></i>non joué` : ""}</span></div>
      <div class="vf-courbe">${svg}</div>
      ${frise}
      <p class="v-pied">Données : Sofascore, Transfermarkt · habitudes : 1er au 3e quartile de ses 15 derniers matchs · cercle en pointillé : valeurs estimées</p>
    </div>`;
  }
  const tuile = (titre, v, sous = "", dec = 0, extra = "") => `<div class="pf-tuile"><small>${titre}</small>
    <b>${typeof v === "number" ? `<span class="compte" data-fin="${v}" data-dec="${dec}">0</span>` : v ?? "–"}</b>
    ${sous ? `<em>${sous}</em>` : ""}${extra}</div>`;
  const barreDernier = (titre, txt, v, ref) => `<div class="pf-barre"><small>${titre}</small><b>${txt}</b>${jauge(v, ref)}</div>`;

  /* points de la courbe : tous les matchs du PSG retenus (0 s'il n'a pas joué) + ses matchs en sélection */
  function serieCourbe(j, k) {
    const parId = Object.fromEntries(j.matchs.map(m => [m.id, m]));
    const pts = [];
    D.matchs_psg.filter(m => filtres.has(m.cat)).forEach(m => {
      const x = parId[m.id];
      if (!x || x.min === 0) pts.push({date: m.date, cat: m.cat, adversaire: m.adversaire, min: 0, [k]: 0, nonJoue: true,
        raison: x ? "Sur le banc, pas entré en jeu" : "Pas dans le groupe"});
      else if (x[k] != null) pts.push(x);              // joué et mesuré
    });
    j.matchs.filter(m => !m.psg && m.min > 0 && m[k] != null && filtres.has(m.cat)).forEach(m => pts.push(m));
    return pts.sort((a, b) => a.date.localeCompare(b.date));
  }

  /* petite courbe match par match, avec la bande de ses habitudes */
  function courbe(zone, pts, k, ref, {H = 190, anim = true} = {}) {
    const L = zone.clientWidth || 520, g = 36, dr = 10, h = 26, b = 26;
    if (pts.length < 2) { zone.innerHTML = `<p class="titre-c">${zone.dataset.t}</p><p class="meta-g">Pas assez de matchs mesurés.</p>`; return; }
    const vals = pts.map(p => p[k]).concat(ref || []);
    const mn = Math.min(...vals), mx = Math.max(...vals), pad = (mx - mn) * .12 || 1;
    const y0 = mn === 0 || k === "min" ? 0 : mn - pad, y1 = k === "min" ? Math.max(mx, 90) * 1.08 : mx + pad;
    const x = i => g + i * (L - g - dr) / (pts.length - 1), y = v => h + (1 - (v - y0) / (y1 - y0)) * (H - h - b);
    const ch = pts.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p[k]).toFixed(1)}`).join("");
    zone.innerHTML = `<p class="titre-c">${zone.dataset.t || ""}</p><svg viewBox="0 0 ${L} ${H}" style="height:${H}px">
      ${ref ? `<rect x="${g}" width="${L - g - dr}" y="${y(ref[1])}" height="${y(ref[0]) - y(ref[1])}" class="bande"/>` : ""}
      <g class="axe">${(k === "min" ? [0, 45, 90] : [y0 === 0 ? 0 : y0 + (y1 - y0) * .1, (y0 + y1) / 2, y1 - (y1 - y0) * .1]).map(v => `<text x="${g - 6}" y="${y(v) + 4}" text-anchor="end">${fmt(v, k === "min" ? 0 : 1)}</text>`).join("")}
        ${H > 250 ? pts.map((p, i) => i % Math.ceil(pts.length / 12) ? "" : `<text x="${x(i)}" y="${H - 6}" text-anchor="middle">${dateC(p.date)}</text>`).join("")
          : `<text x="${g}" y="${H - 6}">${dateC(pts[0].date)}</text><text x="${L - dr}" y="${H - 6}" text-anchor="end">${dateC(pts.at(-1).date)}</text>`}</g>
      <path class="ligne-c" d="${ch}"/>
      ${pts.map((p, i) => p.nonJoue
        ? `<circle class="pt nj" data-i="${i}" cx="${x(i)}" cy="${y(0)}" r="4" fill="#0b0f19" stroke="${COUL_CAT[p.cat]}" stroke-width="2"/>`
        : p.est ? `<circle class="pt" data-i="${i}" cx="${x(i)}" cy="${y(p[k])}" r="4.5" fill="#0b0f19" stroke="${COUL_CAT[p.cat]}" stroke-width="2" stroke-dasharray="2.5 2"/>`
        : `<circle class="pt" data-i="${i}" cx="${x(i)}" cy="${y(p[k])}" r="4.5" fill="${COUL_CAT[p.cat]}" stroke="#0b0f19" stroke-width="2"/>`).join("")}
    </svg>`;
    const l = $(".ligne-c", zone), lg = l.getTotalLength();
    if (anim) {
      l.style.strokeDasharray = lg; l.style.strokeDashoffset = lg; l.getBoundingClientRect();
      l.style.transition = "stroke-dashoffset 1.2s cubic-bezier(.22,1,.36,1)"; l.style.strokeDashoffset = 0;
    }
    $$(".pt", zone).forEach(c => {
      c.addEventListener("pointerenter", e => { const p = pts[+c.dataset.i];
        montrerBulle(p.nonJoue ? `<b>${p.adversaire}</b><br>${dateL(p.date)}<br>Non joué · ${p.raison}`
          : `<b>${p.adversaire}</b><br>${dateL(p.date)} · ${p.min}'${p.est ? " · <i>estimé</i>" : ""}<br>${fmt(p.km90, 1)} km/90 · ${fmt(p.hip, 1)} % &gt; 20 km/h · ${fmt(p.sp90, 1)} sprints/90`, e.clientX, e.clientY); });
      c.addEventListener("pointerleave", cacherBulle);
    });
  }

  /* graphique agrandi : molette pour zoomer, glisser pour sélectionner une période, double-clic pour revenir */
  function agrandir(source, pts, k, ref, titre) {
    if (pts.length < 2) return;
    const r0 = source.getBoundingClientRect();
    const fond = document.createElement("div");
    fond.className = "loupe-fond";
    fond.innerHTML = `<div class="loupe verre"><div class="loupe-tete"><h3>${titre}</h3>
        <span class="loupe-aide">Molette : zoomer · glisser : choisir une période · double-clic : tout voir</span>
        <button class="loupe-raz">Tout voir</button><button class="fermer" aria-label="Fermer">×</button></div>
      <div class="loupe-graphe"></div><div class="loupe-selection"></div></div>`;
    document.body.appendChild(fond);
    const boite = $(".loupe", fond), zone = $(".loupe-graphe", fond), selec = $(".loupe-selection", fond);
    // l'agrandissement part de la position du petit graphique
    const r1 = boite.getBoundingClientRect();
    boite.style.transformOrigin = "top left";
    boite.style.transform = `translate(${r0.left - r1.left}px,${r0.top - r1.top}px) scale(${r0.width / r1.width},${r0.height / r1.height})`;
    requestAnimationFrame(() => { fond.classList.add("ouvert"); boite.style.transform = ""; });
    let i0 = 0, i1 = pts.length - 1, premier = true;
    const g = 36, dr = 10;
    const dessin = () => { courbe(zone, pts.slice(i0, i1 + 1), k, ref, {H: Math.min(innerHeight * .6, 460), anim: premier}); premier = false; };
    setTimeout(dessin, 60);
    const indice = px => { const L = zone.clientWidth, n = i1 - i0;
      return i0 + Math.round(Math.max(0, Math.min(1, (px - g) / (L - g - dr))) * n); };
    zone.addEventListener("wheel", e => {
      e.preventDefault();
      const n = i1 - i0, centre = indice(e.clientX - zone.getBoundingClientRect().left);
      const nn = e.deltaY < 0 ? Math.max(3, Math.round(n * .75)) : Math.min(pts.length - 1, Math.round(n / .75) + 1);
      const part = n ? (centre - i0) / n : .5;
      i0 = Math.max(0, Math.round(centre - part * nn)); i1 = Math.min(pts.length - 1, i0 + nn); i0 = Math.max(0, i1 - nn);
      dessin();
    }, {passive: false});
    let depart = null;
    zone.addEventListener("pointerdown", e => { if (e.target.closest(".pt")) return; depart = e.clientX; selec.style.opacity = 0; });
    addEventListener("pointermove", e => {
      if (depart == null) return;
      const rz = zone.getBoundingClientRect(), rb = boite.getBoundingClientRect();
      const a = Math.min(depart, e.clientX), b = Math.max(depart, e.clientX);
      Object.assign(selec.style, {opacity: 1, left: a - rb.left + "px", width: b - a + "px", top: rz.top - rb.top + "px", height: rz.height + "px"});
    });
    addEventListener("pointerup", e => {
      if (depart == null) return;
      const rz = zone.getBoundingClientRect(), a = Math.min(depart, e.clientX), b = Math.max(depart, e.clientX);
      depart = null; selec.style.opacity = 0;
      if (b - a < 12) return;
      const n0 = indice(a - rz.left), n1 = indice(b - rz.left);
      if (n1 - n0 >= 2) { i0 = n0; i1 = n1; dessin(); }
    });
    const raz = () => { i0 = 0; i1 = pts.length - 1; dessin(); };
    zone.addEventListener("dblclick", raz);
    $(".loupe-raz", fond).onclick = raz;
    const fermer = () => { fond.classList.remove("ouvert"); cacherBulle(); setTimeout(() => fond.remove(), 300);
      removeEventListener("keydown", echap); };
    const echap = e => e.key === "Escape" && fermer();
    addEventListener("keydown", echap);
    $(".fermer", fond).onclick = fermer;
    fond.addEventListener("click", e => { if (e.target === fond) fermer(); });
  }

  /* frise des blessures depuis juillet 2023 (une seule ligne) */
  function frise(zone, j, details) {
    const debut = new Date("2023-07-01"), fin = new Date(), etendue = fin - debut;
    const pos = d => Math.max(0, Math.min(100, (new Date(d) - debut) / etendue * 100));
    const saisons = []; for (let a = 2023; a <= fin.getFullYear(); a++) if (new Date(`${a}-07-01`) < fin) saisons.push(a);
    const bl = j.blessures.map(b => ({...b, f: b.fin && new Date(b.fin) < fin ? b.fin : fin.toISOString().slice(0, 10), enCours: !b.fin || new Date(b.fin) > fin}));
    zone.innerHTML = `<div class="frise-piste">
      ${saisons.map((a, i) => `<span class="saison ${i % 2 ? "" : "paire"}" style="left:${pos(`${a}-07-01`)}%;width:${pos(`${a + 1}-07-01`) - pos(`${a}-07-01`)}%"><em>${a}-${String(a + 1).slice(2)}</em></span>`).join("")}
      ${bl.map((b, i) => `<span class="bless ${b.enCours ? "encours" : ""}" data-i="${i}" style="left:${pos(b.debut)}%;--w:${Math.max(pos(b.f) - pos(b.debut), .5)}%"></span>`).join("")}
      <span class="auj" style="left:100%"></span></div>
      ${bl.length ? "" : `<p class="meta-g">Aucune blessure depuis juillet 2023.</p>`}`;
    requestAnimationFrame(() => $$(".bless", zone).forEach((b, i) => setTimeout(() => b.classList.add("pose"), 80 + i * 40)));
    $$(".bless", zone).forEach(el => {
      el.addEventListener("pointerenter", e => { const b = bl[+el.dataset.i];
        const txt = details ? `<b>${b.blessure}</b><br>` : "";
        montrerBulle(`${txt}${dateL(b.debut)} → ${b.enCours ? "en cours" : dateL(b.fin)}${b.jours ? `<br>${b.jours} jours d'absence` : ""}`, e.clientX, e.clientY); });
      el.addEventListener("pointerleave", cacherBulle);
    });
  }

  /* ---------------- COMPARATIF ---------------- */
  const METRIQUES = [["matchs", "Matchs joués", 0], ["minutes", "Minutes jouées", 0], ["km", "Distance totale (km)", 1],
    ["sprints", "Sprints", 0], ["expo", "Exposition", 0], ["km90", "Km / 90", 1], ["sp90", "Sprints / 90", 1], ["hip", "% > 20 km/h", 1]];
  const valTxt = (s, k, d) => k === "expo" ? (s.expo == null ? "–" : `${fmt(s.expoMin)} min (${fmt(s.expo)} %)`) : s[k] == null ? "–" : fmt(s[k], d);

  function comparatif(root) {
    root.innerHTML = `<div class="cmp-haut verre">
        <div class="cmp-choix" id="cmp-choix"></div>
        <div class="cmp-reglages"><div class="segment" id="cmp-periode">
          <button data-p="saison">Saison</button><button data-p="cinq">5 derniers matchs</button><button data-p="match">Un match</button></div>
          <select class="selecteur" id="cmp-match" hidden></select></div>
        <div class="filtres" id="cmp-filtres"></div></div>
      <div id="cmp-resultat"></div>
      <p class="consigne">Choisis de 2 à 5 joueurs.</p><div class="effectif-grille" id="g-cmp"></div>`;
    const g = $("#g-cmp", root);
    const maj = () => { grille(g, {selection: choix, badges: true}); dessinerCmp(root); };
    g.onclick = e => {
      const c = e.target.closest(".jcarte"); if (!c) return;
      const n = choix.indexOf(c.dataset.nom);
      if (n >= 0) choix.splice(n, 1); else if (choix.length < 5) choix.push(c.dataset.nom);
      else { c.classList.add("refus"); setTimeout(() => c.classList.remove("refus"), 400); return; }
      maj();
    };
    const sel = $("#cmp-match", root);
    sel.innerHTML = [...D.matchs_psg].reverse().map(m => `<option value="${m.id}">${dateC(m.date)} · ${m.domicile ? "PSG – " + m.adversaire : m.adversaire + " – PSG"} (${m.score})</option>`).join("");
    matchChoisi = matchChoisi || D.matchs_psg.at(-1)?.id;
    sel.value = matchChoisi;
    sel.onchange = () => { matchChoisi = +sel.value; dessinerCmp(root); };
    segment($("#cmp-periode", root), periode, p => { periode = p; sel.hidden = p !== "match";
      $("#cmp-filtres", root).classList.toggle("eteint", p === "match"); dessinerCmp(root); });
    sel.hidden = periode !== "match";
    chipsFiltres($("#cmp-filtres", root), () => dessinerCmp(root));
    maj();
  }

  function idsPeriode() {
    if (periode === "saison") return null;
    if (periode === "match") return new Set([matchChoisi]);
    return new Set(D.matchs_psg.filter(m => filtres.has(m.cat)).slice(-5).map(m => m.id));
  }

  function dessinerCmp(root) {
    const zone = $("#cmp-resultat", root);
    $("#cmp-choix", root).innerHTML = choix.length ? choix.map((n, i) => { const j = parNom(n);
      return `<span class="cmp-puce" data-nom="${n}"><span class="num">${i + 1}</span>${av(j)}${j.court}<button aria-label="Retirer">×</button></span>`; }).join("")
      : `<span class="meta-g">Aucun joueur choisi</span>`;
    $$("#cmp-choix .cmp-puce button", root).forEach(b => b.onclick = () => {
      choix = choix.filter(n => n !== b.parentElement.dataset.nom); grille($("#g-cmp", root), {selection: choix, badges: true}); dessinerCmp(root); });
    if (choix.length < 2) { zone.innerHTML = ""; return; }
    periodeIds = idsPeriode();
    const js = choix.map(parNom), S = js.map(j => stats(j, lignesFiltrees(j)));
    periodeIds = null;
    const couleurs = k => {   // comparaison sur les valeurs affichées : deux ex æquo à l'écran ont la même couleur
      const d = (METRIQUES.find(m => m[0] === k) || [])[2] || 0;
      const v = S.map(s => { const x = k === "expo" ? s.expo : s[k]; return x == null ? null : +x.toFixed(d); });
      const ok = v.filter(x => x != null);
      if (ok.length < 2) return v.map(() => null);
      const mx = Math.max(...ok), mn = Math.min(...ok);
      return v.map(x => x == null || mx === mn ? null : x === mx ? ROUGE : x === mn ? VERT : null);
    };
    if (choix.length === 2) {
      zone.innerHTML = `<div class="duel verre apparait vu"><button class="bouton-clair cmp-png">⤓ Visuel PNG</button><div class="duel-tete">
          <div>${av(js[0], "avatar grand")}<b>${js[0].court}</b></div><h2>FACE À FACE</h2><div>${av(js[1], "avatar grand")}<b>${js[1].court}</b></div></div>
        ${METRIQUES.map(([k, nom, d]) => { const c = couleurs(k), v = S.map(s => k === "expo" ? s.expo : s[k]), m = Math.max(...v.map(x => x || 0)) || 1;
          return `<div class="duel-ligne"><span class="val g" style="color:${c[0] || "#fff"}">${valTxt(S[0], k, d)}</span>
            <span class="db g"><i style="background:${c[0] || "#c9d0de"}" data-l="${(v[0] || 0) / m * 100}%"></i></span>
            <span class="duel-nom">${nom}</span>
            <span class="db"><i style="background:${c[1] || "#c9d0de"}" data-l="${(v[1] || 0) / m * 100}%"></i></span>
            <span class="val" style="color:${c[1] || "#fff"}">${valTxt(S[1], k, d)}</span></div>`; }).join("")}
        <p class="legende-tiers"><span><i style="background:${ROUGE}"></i>le plus physique</span><span><i style="background:${VERT}"></i>le moins physique</span></p></div>`;
      requestAnimationFrame(() => $$(".db i", zone).forEach((b, i) => setTimeout(() => b.style.width = b.dataset.l, i * 35)));
    } else {
      zone.innerHTML = `<div class="tab-cmp verre apparait vu"><button class="bouton-clair cmp-png">⤓ Visuel PNG</button><table><thead><tr><th></th>${js.map(j => `<th>${av(j)}<span>${j.court}</span></th>`).join("")}</tr></thead>
        <tbody>${METRIQUES.map(([k, nom, d]) => { const c = couleurs(k);
          return `<tr><td>${nom}</td>${S.map((s, i) => `<td style="color:${c[i] || "#fff"}">${valTxt(s, k, d)}</td>`).join("")}</tr>`; }).join("")}</tbody></table>
        <p class="legende-tiers"><span><i style="background:${ROUGE}"></i>le plus physique</span><span><i style="background:${VERT}"></i>le moins physique</span></p></div>`;
    }
    const lib = libellePeriode(), cols = Object.fromEntries(METRIQUES.map(([k]) => [k, couleurs(k)]));
    $(".cmp-png", zone).onclick = () => apercuPNG({titre: js.length === 2 ? "Visuel « Face à face »" : "Visuel « Comparatif »",
      rendre: o => visuelCmp(js, S, cols, lib, o),
      options: METRIQUES.map(([k, nom]) => ({k, nom: nom.replace(" (km)", ""), val: true})),
      nom: () => `comparatif_${js.map(x => x.court.normalize("NFD").replace(/[^A-Za-z-]/g, "")).join("_")}`});
  }

  function libellePeriode() {
    const comps = CATS.map(c => c[0]).every(c => filtres.has(c)) ? "Toutes compétitions"
      : CATS.filter(([c]) => filtres.has(c)).map(([c]) => ({L1: "Ligue 1", LDC: "Ligue des champions", CDF: "Coupe de France", autres: "Autres", selection: "Sélection"})[c]).join(" · ");
    if (periode === "match") { const m = D.matchs_psg.find(x => x.id === matchChoisi);
      if (!m) return ["Un match", ""];
      const [a, b] = m.score.split("-");   // score donné côté PSG : on le remet dans l'ordre des équipes
      return [m.domicile ? `PSG ${a} – ${b} ${m.adversaire}` : `${m.adversaire} ${b} – ${a} PSG`,
        majuscule(new Date(m.date).toLocaleDateString("fr-FR", {weekday: "long", day: "numeric", month: "long"}))]; }
    return [periode === "cinq" ? "5 derniers matchs" : `Saison ${D.saison}`, comps];
  }

  /* ---------------- visuel PNG « Face à face » / « Comparatif » (1080 × 1350) ---------------- */
  function visuelCmp(js, S, cols, [per1, per2], o) {
    const MET = METRIQUES.filter(([k]) => o[k]);
    const ph = (j, cls = "") => j.photo ? `<span class="v-ph ${cls}" style="background-image:url('${j.photo}')"></span>` : `<span class="v-ph v-init ${cls}">${j.court.slice(0, 2).toUpperCase()}</span>`;
    const brut = (s, k) => k === "expo" ? s.expo : s[k];
    const txt = (s, k, d) => k === "expo" ? (s.expo == null ? "–" : fmt(s.expo) + " %") : s[k] == null ? "–" : fmt(s[k], d) + (k === "km" ? " km" : k === "hip" ? " %" : "");
    const sous = () => "";   // exposition : le pourcentage seul
    const duel = js.length === 2, nM = Math.max(MET.length, 1);
    const hD = Math.min(130, Math.floor(620 / nM)), hT = Math.min(150, Math.floor(740 / nM));
    const haut = `<div class="v-haut">
        <div><h1 class="v-titre">${duel ? "FACE À <em>FACE</em>" : "COMPARATIF <em>PHYSIQUE</em>"}</h1>
          <p class="v-match"><b>${per1}</b></p><p class="v-comp">${per2}</p></div>
        <div class="v-droite">${DATA && DATA.psg_logo ? `<span class="v-logos"><img src="${DATA.psg_logo}" alt=""></span>` : ""}
</div></div>`;
    let corps;
    if (duel) {
      corps = `<div class="vc-duo">
          <div class="vc-j">${ph(js[0], "vc-ph")}<b>${js[0].court}</b><small>${js[0].postes.join(" · ")}</small></div>
          <span class="vc-vs">VS</span>
          <div class="vc-j">${ph(js[1], "vc-ph")}<b>${js[1].court}</b><small>${js[1].postes.join(" · ")}</small></div></div>
        <div class="vc-lignes">${MET.map(([k, nom, d]) => { const c = cols[k], v = S.map(s => brut(s, k)), m = Math.max(...v.map(x => x || 0)) || 1;
          return `<div class="vc-l" style="height:${hD}px">
            <span class="vc-v g" style="color:${c[0] || "#fff"}">${txt(S[0], k, d)}<small>${sous(S[0], k)}</small></span>
            <span class="vc-b g"><i style="width:${(v[0] || 0) / m * 100}%;background:${c[0] || "#c9d0de"}"></i></span>
            <span class="vc-nom">${nom.replace(" (km)", "")}</span>
            <span class="vc-b"><i style="width:${(v[1] || 0) / m * 100}%;background:${c[1] || "#c9d0de"}"></i></span>
            <span class="vc-v" style="color:${c[1] || "#fff"}">${txt(S[1], k, d)}<small>${sous(S[1], k)}</small></span></div>`; }).join("")}</div>`;
    } else {
      const n = js.length;
      corps = `<div class="vc-tab" style="--n:${n}">
          <div class="vc-r vc-tete"><span></span>${js.map(j => `<div class="vc-j petit">${ph(j, "vc-ph")}<b>${j.court}</b></div>`).join("")}</div>
          ${MET.map(([k, nom, d]) => { const c = cols[k];
            return `<div class="vc-r" style="height:${hT}px"><span class="vc-nom g">${nom.replace(" (km)", "")}</span>${S.map((s, i) => `<div class="vc-c">
              <b style="color:${c[i] || "#fff"}">${txt(s, k, d)}</b>${sous(s, k) ? `<small>${sous(s, k)}</small>` : ""}</div>`).join("")}</div>`; }).join("")}
        </div>`;
    }
    return `<div class="visuel vc ${duel ? "" : "tab"}">
      <div class="v-halo h1"></div><div class="v-halo h2"></div>
      ${haut}${corps}
      <p class="vc-leg"><i style="background:${ROUGE}"></i>le plus physique<i style="background:${VERT}"></i>le moins physique</p>
      <p class="v-pied">Données : Sofascore${o.km90 || o.sp90 ? " · km/90 et sprints/90 : matchs d'au moins 20 min, ajustés au temps de jeu" : ""}${o.hip ? " · % : part de la distance au-dessus de 20 km/h" : ""}</p>
    </div>`;
  }

  function segment(el, actif, rappel) {
    const maj = v => { $$("button", el).forEach(b => b.classList.toggle("on", b.dataset.p === v));
      const b = $(`button[data-p="${v}"]`, el);
      el.style.setProperty("--x", b.offsetLeft + "px"); el.style.setProperty("--w", b.offsetWidth + "px"); };
    el.onclick = e => { const b = e.target.closest("button"); if (!b) return; maj(b.dataset.p); rappel(b.dataset.p); };
    requestAnimationFrame(() => maj(actif));
  }

  /* ---------------- BLESSURES ---------------- */
  function blessures(root) {
    root.innerHTML = `<div id="bl-detail"></div><p class="consigne">Choisis un joueur.</p><div class="effectif-grille" id="g-bl"></div>`;
    const g = $("#g-bl", root);
    const maj = () => { grille(g, {selection: blessuresDe ? [blessuresDe] : []}); detailBlessures($("#bl-detail", root)); };
    g.onclick = e => { const c = e.target.closest(".jcarte"); if (!c) return; blessuresDe = c.dataset.nom; maj();
      $("#bl-detail", root).scrollIntoView({behavior: "smooth", block: "start"}); };
    maj();
  }

  function detailBlessures(zone) {
    if (!blessuresDe) { zone.innerHTML = ""; return; }
    const j = parNom(blessuresDe), tot = j.blessures.reduce((a, b) => a + (b.jours || 0), 0);
    zone.innerHTML = `<div class="bl-panneau verre apparait vu">
      <div class="pf-tete">${av(j, "avatar grand")}<div><h2>${j.nom}</h2>${etatHtml(j)}
        ${j.etat.type === "blesse" ? `<p class="motif">${j.etat.texte}</p>` : ""}</div>
        <div class="bl-chiffres"><div><b>${j.blessures.length}</b><small>blessures depuis 2023</small></div><div><b>${fmt(tot)}</b><small>jours d'absence</small></div></div></div>
      <div class="frise grande" data-r="frise"></div>
      <div class="bl-liste">${j.blessures.map(b => `<details class="bl-item"><summary><span class="bl-date">${dateL(b.debut)}</span>
          <span class="bl-nom">${b.blessure}</span><span class="bl-j">${b.jours ? b.jours + " j" : ""}</span><span class="chevron">›</span></summary>
          <div class="bl-plus"><span>Retour : <b>${b.fin ? dateL(b.fin) : "inconnu"}</b></span><span>Absence : <b>${b.jours ?? "–"} jours</b></span>
          <span>Matchs manqués : <b>${b.matchs ?? "–"}</b></span></div></details>`).join("")}</div>
      <p class="meta-g">Historique : Transfermarkt. État actuel : communiqués médicaux du PSG.</p></div>`;
    frise($('[data-r="frise"]', zone), j, true);
  }

  /* ---------------- point d'entrée ---------------- */
  async function afficher(s) {
    sous = s;
    await charger();
    const zone = $("#joueur-contenu");
    segment($("#joueur-onglets"), s, p => { history.pushState(null, "", "#joueur-" + p); allerA("joueur-" + p); });
    zone.classList.remove("entre"); void zone.offsetWidth; zone.classList.add("entre");
    ({fiche, comparatif})[s](zone);
  }
  const preparer = nom => { ouvert = nom; };
  return {afficher, preparer};
})();
