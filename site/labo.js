/* Rubrique Laboratoire : prochain match, composition par glisser-déposer, fraîcheur et état du groupe */
const Labo = (() => {
  const NIV = {"frais": "#3fbf7f", "à gérer": "#f0b429", "à préserver": "#da291c"};
  const PEN = {fatigue: ["Fatigue des derniers matchs", "#5a8bff"], enchainement: ["Enchaînement", "#a78bfa"], retour: ["Retour de blessure", "#ff7a59"]};
  // 4-3-3 : position sur le terrain (x de gauche à droite, y du haut = attaque vers le bas = but)
  const POSTES = {AG: [16, 16], BU: [50, 11], AD: [84, 16], MRG: [27, 40], MDC: [50, 50], MRD: [73, 40],
    DG: [12, 68], DCG: [37, 74], DCD: [63, 74], DD: [88, 68], GB: [50, 91]};
  const NOM_POSTE = {GB: "Gardien", DD: "Latéral droit", DCD: "Central droit", DCG: "Central gauche", DG: "Latéral gauche",
    MDC: "Milieu défensif", MRD: "Relayeur droit", MRG: "Relayeur gauche", AD: "Ailier droit", BU: "Avant-centre", AG: "Ailier gauche"};
  const ORDRE_AUTO = ["GB", "DG", "DD", "DCD", "DCG", "MDC", "AG", "AD", "BU", "MRD", "MRG"];
  const LIGNES = ["Gardiens", "Défenseurs", "Milieux", "Attaquants", "Autres"];
  // remplaçants sur la feuille : 9 en Ligue 1, 12 en Ligue des champions (relevé sur les compositions de la saison)
  let BANC = 9;
  let L = null, compo = null, choisi = null;

  const f = (x, d = 0) => x == null ? "–" : Number(x).toLocaleString("fr-FR", {minimumFractionDigits: d, maximumFractionDigits: d});
  const parNom = nom => L.joueurs.find(j => j.nom === nom);
  const av = j => j.photo ? `<span class="avatar" style="background-image:url('${j.photo}')"></span>`
    : `<span class="avatar initiales">${j.court.slice(0, 2).toUpperCase()}</span>`;
  const cle = () => "labo-compo-" + L.prochain.date;
  const vide = () => ({postes: {}, banc: [], hors: [], changes: [], fen: null, objectif: null});
  // une fenêtre de changements : 0 = mi-temps, 1 à 3 = les trois fenêtres en cours de match (minutes réglables)
  const minute = c => c.w === 0 ? 46 : compo.fen[c.w - 1];
  const NOM_FEN = ["MT", "1", "2", "3"];
  const OBJ = {important: "Match important", gestion: "Gestion du groupe"};
  // compétitions où l'on aligne d'office le meilleur onze
  const estImportant = comp => /champions league|super cup|intercontinental|club world cup|trophee des champions/i.test(comp);
  const MAX_CHG = 5;
  let intensite = "standard";   // hypothèse pour le match préparé : dans ses standards, ou match intense
  const INTENS = {standard: [1, "Dans ses standards"], intense: [1.2, "Match intense (+20 %)"]};
  const sauver = () => { try { localStorage.setItem(cle(), JSON.stringify(compo)); } catch (e) {} };
  const charger = () => { try { const x = JSON.parse(localStorage.getItem(cle())); if (x && x.postes) return Object.assign(vide(), x); } catch (e) {} return vide(); };
  const place = nom => Object.keys(compo.postes).find(p => compo.postes[p] === nom) || (compo.banc.includes(nom) ? "banc" : compo.hors.includes(nom) ? "hors" : null);
  const dispo = j => j.etat.type !== "blesse" && j.etat.type !== "suspendu";

  /* ---------------- note de fraîcheur recalculée dans le navigateur ----------------
     Même formule que outils_rapport.note_fraicheur, pour projeter la note au match suivant
     en ajoutant le match préparé (minutes prévues, intensité supposée). */
  const pyRound = x => { const fl = Math.floor(x); return Math.abs(x - fl - .5) < 1e-9 ? (fl % 2 === 0 ? fl : fl + 1) : Math.round(x); };
  const jourMs = s => Date.UTC(+s.slice(0, 4), +s.slice(5, 7) - 1, +s.slice(8, 10));
  const isoMs = s => s == null ? null : Date.parse(s.length > 10 ? s + "Z" : s + "T00:00:00Z");
  function noteA(j, jour, extra = []) {
    const P = L.nf, D = jourMs(jour), J = 864e5;
    const bl = j.proj.bless.map(([d, f, du]) => ({d: isoMs(d), f: isoMs(f), du}));
    if (bl.some(b => b.d <= D && (b.f == null || b.f > D))) return {note: null, blesse: true};
    const h = j.proj.hist.map(([d, m, i]) => ({t: jourMs(d), m, i})).concat(extra).filter(x => x.t < D).sort((a, b) => a.t - b.t);
    h.forEach(x => x.c = Math.min(x.m, 120) / 90 * x.i);
    // 1. fatigue des derniers matchs
    const F = h.filter(x => x.t >= D - P.fenetre * J).reduce((s, x) => s + x.c * .5 ** (Math.round((D - x.t) / J) / P.demi_vie), 0);
    const pF = 50 * Math.min(F, 1);
    // 2. enchaînement dégressif
    let pE = 0, serie = [], repos = null;
    if (h.length) {
      repos = Math.round((D - h.at(-1).t) / J);
      serie = [h.length - 1];
      for (let k = h.length - 2; k >= 0; k--) { if ((h[k + 1].t - h[k].t) / J <= P.ecart) serie.push(k); else break; }
      const S = serie.reduce((s, k) => s + h[k].c, 0);
      const part = repos <= P.ecart ? 1 : P.repos_serie[repos];
      if (part != null) {
        const base = serie.length === 1 ? (repos <= P.ecart ? 5 * Math.min(S, 1) : 0) : S < 1.5 ? 5 : S <= 2.5 ? 12 : 20;
        pE = pyRound(base * part);
      } else serie = [];
    }
    // 3. retour de blessure
    let pR = 0, minDepuis = null;
    // −20 au retour puis baisse linéaire jusqu'à 0 à 270 min (360 min après une blessure de plus de 28 jours) ; 8 semaines au plus
    const bf = bl.filter(b => b.du != null && b.du >= P.retour_duree && b.f != null && b.f <= D);
    if (bf.length) {
      const fin = Math.max(...bf.map(b => b.f)), duree = Math.max(...bf.filter(b => b.f === fin).map(b => b.du));
      const seuil = duree > (P.retour_grave_j ?? 28) ? (P.retour_minutes_grave ?? 360) : P.retour_minutes;
      minDepuis = h.filter(x => x.t >= fin).reduce((s, x) => s + x.m, 0);
      if (Math.floor((D - fin) / J) < P.retour_semaines * 7 && minDepuis < seuil) pR = pyRound(20 * (1 - minDepuis / seuil));
    }
    const note = pyRound(100 - pF - pE - pR);
    return {note, niveau: note >= 80 ? "frais" : note >= 65 ? "à gérer" : "à préserver",
      fatigue: -pyRound(pF), enchainement: -pE, retour: -pR, serie: serie.length, repos, minDepuis};
  }

  /* ---------------- prochain match ---------------- */
  function entete() {
    const p = L.prochain, d = new Date(p.date);
    const [g, dr] = p.domicile ? [["PSG", L.psg_logo], [p.adversaire, p.logo]] : [[p.adversaire, p.logo], ["PSG", L.psg_logo]];
    const eq = ([n, l]) => `<span class="equipe">${l ? `<img src="${l}" alt="">` : ""}<span>${n}</span></span>`;
    const jours = Math.ceil((d - new Date()) / 864e5);
    return `<section class="verre lb-tete">
      <div class="lb-match">${eq(g)}<span class="lb-vs">${d.toLocaleTimeString("fr-FR", {hour: "2-digit", minute: "2-digit"})}</span>${eq(dr)}</div>
      <div class="lb-infos"><p class="etiquette rouge">Prochain match</p>
        <h2>${d.toLocaleDateString("fr-FR", {weekday: "long", day: "numeric", month: "long"})}</h2>
        <p class="meta">${p.competition}</p>
        <div class="lb-chiffres"><div><b>${jours > 0 ? "J-" + jours : "Aujourd'hui"}</b><small>avant le match</small></div>
          <div><b>${p.repos} j</b><small>de récupération depuis ${L.dernier.adversaire}</small></div>
          <div><b>${L.joueurs.filter(j => j.etat.type === "blesse").length}</b><small>blessés</small></div>
          ${L.joueurs.some(j => j.etat.type === "suspendu") ? `<div><b style="color:#ff6a5c">${L.joueurs.filter(j => j.etat.type === "suspendu").length}</b><small>suspendu${L.joueurs.filter(j => j.etat.type === "suspendu").length > 1 ? "s" : ""}</small></div>` : ""}
          <div><b style="color:#f5a524">${L.joueurs.filter(j => j.etat.type === "incertain").length}</b><small>incertains</small></div></div></div>
    </section>`;
  }

  /* ---------------- composition ---------------- */
  function pion(j, {mini = false} = {}) {
    const n = j.note, poids = n ? `--c:${NIV[n.niveau]}` : "--c:rgba(238,241,247,.25)";
    return `<div class="pion ${mini ? "mini" : ""} ${dispo(j) ? "" : "indispo"}" ${dispo(j) ? 'draggable="true"' : ""} data-nom="${j.nom}" style="${poids}">
      <span class="pion-photo">${av(j)}${n ? `<b class="pion-note">${n.note}</b>` : j.gardien ? `<b class="pion-note gb">GB</b>` : ""}${j.etat.type === "incertain" ? `<i class="pion-inc" title="Incertain">?</i>` : ""}</span>
      <span class="pion-nom">${j.court}</span></div>`;
  }
  function dessinerCompo() {
    const z = $("#lb-compo");
    // terrain
    $("#lb-terrain", z).innerHTML = `<svg class="lignes" viewBox="0 0 100 140" preserveAspectRatio="none">
        <rect x="2" y="2" width="96" height="136" rx="2"/><line x1="2" y1="70" x2="98" y2="70"/><circle cx="50" cy="70" r="11"/>
        <rect x="24" y="2" width="52" height="20"/><rect x="24" y="118" width="52" height="20"/>
        <rect x="38" y="2" width="24" height="7"/><rect x="38" y="131" width="24" height="7"/></svg>` +
      Object.entries(POSTES).map(([p, [x, y]]) => { const j = compo.postes[p] && parNom(compo.postes[p]);
        const hors = j && !j.postes.includes(p);
        const c = j && compo.changes.find(c => c.sort === j.nom), e = c && parNom(c.entre);
        return `<div class="poste ${j ? "plein" : ""} ${hors ? "hors-poste" : ""}" data-zone="${p}" style="left:${x}%;top:${y}%" title="${NOM_POSTE[p]}">
          ${j ? pion(j) : `<span class="poste-vide">${p}</span>`}
          ${e ? `<span class="chg-badge" data-sort="${j.nom}">${av(e)}<b>${minute(c)}'</b></span>` : ""}</div>`; }).join("");
    // banc et hors groupe
    $("#lb-banc", z).innerHTML = Array.from({length: BANC}, (_, i) => { const j = compo.banc[i] && parNom(compo.banc[i]);
      return `<div class="place-banc ${j ? "plein" : ""}" data-zone="banc" data-i="${i}">${j ? pion(j, {mini: true}) : ""}</div>`; }).join("");
    nettoyerChangements();
    $("#lb-chgts", z).innerHTML = `<p class="ligne-titre">Changements <span>${compo.changes.length}/${MAX_CHG}</span> · 3 fenêtres en cours de match, plus la mi-temps</p>
      <div class="fen-l">${compo.fen.map((m, k) => { const n = compo.changes.filter(c => c.w === k + 1).length;
        return `<label class="fen ${n ? "utilisee" : ""}"><span>Fenêtre ${k + 1}</span><input type="range" min="${k ? compo.fen[k - 1] + 1 : 47}" max="${k < 2 ? compo.fen[k + 1] - 1 : 89}" value="${m}" data-k="${k}"><b>${m}'</b><em>${n} joueur${n > 1 ? "s" : ""}</em></label>`; }).join("")}</div>` +
      (compo.changes.length ? compo.changes.slice().sort((a, b) => minute(a) - minute(b)).map(c => { const s = parNom(c.sort), e = parNom(c.entre), i = compo.changes.indexOf(c);
        return `<div class="chg-l" data-i="${i}">${av(e)}<span class="chg-txt"><b>${e.court}</b> remplace <b>${s.court}</b></span>
          <span class="chg-fen">${NOM_FEN.map((n, w) => `<button class="${c.w === w ? "on" : ""}" data-w="${w}" title="${w ? "Fenêtre " + w : "Mi-temps"}">${n}</button>`).join("")}</span>
          <b class="chg-m">${minute(c)}'</b><button class="chg-x" aria-label="Annuler ce changement">×</button></div>`; }).join("")
        : `<p class="zone-vide">Glisse un remplaçant sur un titulaire pour prévoir un changement.</p>`);
    $$(".fen input", z).forEach(r_ => r_.oninput = e => { const k = +r_.dataset.k; compo.fen[k] = +e.target.value;
      $("b", r_.parentNode).textContent = compo.fen[k] + "'";
      compo.changes.forEach(c => { if (c.w === k + 1) { const b = $(`.chg-badge[data-sort="${CSS.escape(c.sort)}"] b`, z); if (b) b.textContent = minute(c) + "'";
        const l = $(`.chg-l[data-i="${compo.changes.indexOf(c)}"] .chg-m`, z); if (l) l.textContent = minute(c) + "'"; } });
      sauver(); majProjection(); });
    $$(".fen input", z).forEach(r_ => r_.onchange = () => dessinerCompo());     // bornes des voisines mises à jour au lâcher
    $$(".chg-l", z).forEach(l => { const c = compo.changes[+l.dataset.i];
      $$(".chg-fen button", l).forEach(b => b.onclick = () => { c.w = +b.dataset.w; sauver(); dessinerCompo(); });
      $(".chg-x", l).onclick = () => { compo.changes.splice(+l.dataset.i, 1); sauver(); dessinerCompo(); }; });
    $("#lb-hors", z).innerHTML = compo.hors.map(n => pion(parNom(n), {mini: true})).join("") || `<span class="zone-vide">Glisse ici les joueurs laissés hors du groupe</span>`;
    // réservoir : joueurs pas encore placés, par ligne ; blessés à part
    const libres = L.joueurs.filter(j => dispo(j) && !place(j.nom));
    $("#lb-reservoir", z).innerHTML = LIGNES.map(l => { const js = libres.filter(j => j.ligne === l);
        return js.length ? `<p class="ligne-titre">${l}</p><div class="res-ligne">${js.map(j => pion(j, {mini: true})).join("")}</div>` : ""; }).join("")
      + (libres.length ? "" : `<p class="zone-vide">Tous les joueurs disponibles sont placés.</p>`)
      + `<p class="ligne-titre">Indisponibles</p><div class="res-ligne">${L.joueurs.filter(j => !dispo(j)).map(j => pion(j, {mini: true})).join("")}</div>`;
    resume();
    brancher();
    majProjection();
  }
  // un changement n'a de sens que si le sortant est sur le terrain et l'entrant sur le banc
  function nettoyerChangements() {
    const terrain = new Set(Object.values(compo.postes)), vus = new Set();
    compo.changes = compo.changes.filter(c => { const ok = terrain.has(c.sort) && compo.banc.includes(c.entre) && !vus.has(c.sort) && !vus.has(c.entre);
      vus.add(c.sort); vus.add(c.entre); return ok; });
  }
  function ajouterChangement(sort, entre) {
    const avant = compo.changes.find(c => c.sort === sort || c.entre === entre);
    compo.changes = compo.changes.filter(c => c.sort !== sort && c.entre !== entre);
    if (compo.changes.length >= MAX_CHG) {
      const z = $("#lb-chgts"); z.classList.remove("refus"); void z.offsetWidth; z.classList.add("refus"); if (avant) compo.changes.push(avant); return; }
    // nouvelle entrée : la première fenêtre qui a encore de la place (2 joueurs par fenêtre), sinon la dernière
    const w = avant ? avant.w : ([1, 2, 3].find(k => compo.changes.filter(c => c.w === k).length < 2) || 3);
    compo.changes.push({sort, entre, w});
    sauver(); dessinerCompo();
    const b = $(`.chg-badge[data-sort="${CSS.escape(sort)}"]`); if (b) b.classList.add("pose");
  }
  function resume() {
    const onze = Object.values(compo.postes).map(parNom).filter(Boolean);
    const notes = onze.filter(j => j.note).map(j => j.note.note);
    const prs = onze.filter(j => j.note && j.note.niveau === "à préserver"), ger = onze.filter(j => j.note && j.note.niveau === "à gérer");
    const horsP = Object.entries(compo.postes).filter(([p, n]) => n && !parNom(n).postes.includes(p));
    const alertes = [
      ...prs.map(j => `<span class="al rouge">${j.court} titulaire alors qu'il est « à préserver » (${j.note.note})</span>`),
      ...onze.filter(j => j.etat.type === "incertain").map(j => `<span class="al">${j.court} titulaire alors qu'il est incertain (${j.etat.motif.toLowerCase()})</span>`),
      ...horsP.map(([p, n]) => `<span class="al">${parNom(n).court} hors de ses postes habituels (${NOM_POSTE[p].toLowerCase()})</span>`)];
    $("#lb-resume").innerHTML = `<div><small>Onze</small><b>${onze.length}/11</b></div>
      <div><small>Note moyenne</small><b>${notes.length ? f(notes.reduce((a, b) => a + b, 0) / notes.length) : "–"}</b><em>joueurs de champ</em></div>
      <div><small>À gérer</small><b style="color:${ger.length ? NIV["à gérer"] : ""}">${ger.length}</b></div>
      <div><small>À préserver</small><b style="color:${prs.length ? NIV["à préserver"] : ""}">${prs.length}</b></div>
      <div><small>Banc</small><b>${compo.banc.filter(Boolean).length}/${BANC}</b></div>
      ${alertes.length ? `<div class="alertes">${alertes.join("")}</div>` : ""}`;
  }

  // déplacer un joueur vers une zone (poste, place du banc, hors groupe, réservoir) ; échange si la place est prise
  function deplacer(nom, zone, i) {
    const d = place(nom);
    if (d === "banc" && POSTES[zone] && compo.postes[zone] && compo.postes[zone] !== nom) { ajouterChangement(compo.postes[zone], nom); return; }
    const retirer = n => { const p = place(n);
      if (p === "banc") compo.banc[compo.banc.indexOf(n)] = undefined;
      else if (p === "hors") compo.hors = compo.hors.filter(x => x !== n);
      else if (p) delete compo.postes[p]; };
    const occupant = POSTES[zone] ? compo.postes[zone] : zone === "banc" ? compo.banc[i] : null;
    const iDepart = d === "banc" ? compo.banc.indexOf(nom) : null;
    retirer(nom);
    if (occupant && occupant !== nom) {      // échange : l'occupant prend la place d'origine du joueur déplacé
      retirer(occupant);
      if (d && POSTES[d]) compo.postes[d] = occupant;
      else if (d === "banc") compo.banc[iDepart] = occupant;
      else if (d === "hors") compo.hors.push(occupant);
    }
    if (POSTES[zone]) compo.postes[zone] = nom;
    else if (zone === "banc") compo.banc[i] = nom;
    else if (zone === "hors") compo.hors.push(nom);
    sauver(); dessinerCompo();
    const el = $(`#lb-compo [data-zone="${zone}"]${zone === "banc" ? `[data-i="${i}"]` : ""} .pion[data-nom="${CSS.escape(nom)}"]`) ||
      $(`#lb-compo .pion[data-nom="${CSS.escape(nom)}"]`);
    if (el) el.classList.add("pose");
  }
  // glisser-déposer à la souris ou au doigt : un fantôme suit le pointeur, la place visée s'éclaire
  let glisse = null;
  function brancher() {
    const z = $("#lb-compo");
    $$(".pion[draggable]", z).forEach(p => {
      p.removeAttribute("draggable");
      p.classList.add("mobile");
      p.onpointerdown = e => {
        if (e.button !== 0) return;
        e.preventDefault();                     // pas de sélection de texte pendant le glisser
        glisse = {nom: p.dataset.nom, el: p, x0: e.clientX, y0: e.clientY, fantome: null, cible: null};
      };
      p.onmousemove = e => { if (!glisse) montrerBulle(bulleJ(parNom(p.dataset.nom)), e.clientX, e.clientY); };
      p.onmouseleave = cacherBulle;
      // clic simple : sélection, puis clic sur une place (utile sans glisser)
      p.onclick = e => { e.stopPropagation(); if (p._glisse) { p._glisse = false; return; }
        extrait(p.dataset.nom);
        if (choisi && choisi !== p.dataset.nom && p.closest("[data-zone]")) { const zz = p.closest("[data-zone]"); const c_ = choisi; choisi = null; deplacer(c_, zz.dataset.zone, +zz.dataset.i); return; }
        choisi = choisi === p.dataset.nom ? null : p.dataset.nom;
        $$(".pion", z).forEach(x => x.classList.toggle("choisi", x.dataset.nom === choisi)); z.classList.toggle("en-glisse", !!choisi); };
    });
    $$(".pion.indispo", z).forEach(p => { p.onmousemove = e => montrerBulle(bulleJ(parNom(p.dataset.nom)), e.clientX, e.clientY); p.onmouseleave = cacherBulle;
      p.onclick = e => { e.stopPropagation(); extrait(p.dataset.nom); }; });
    if (enCours) $$(`.pion[data-nom="${CSS.escape(enCours)}"]`, z).forEach(x => x.classList.add("consulte"));
    $$("[data-zone]", z).forEach(c => {
      c.onclick = () => { if (!choisi) return; const c_ = choisi; choisi = null; z.classList.remove("en-glisse"); deplacer(c_, c.dataset.zone, +c.dataset.i); };
    });
  }
  const zoneSous = (x, y) => { const el = document.elementFromPoint(x, y); return el && el.closest("#lb-compo [data-zone]"); };
  addEventListener("pointermove", e => {
    if (!glisse) return;
    if (!glisse.fantome) {
      if (Math.hypot(e.clientX - glisse.x0, e.clientY - glisse.y0) < 6) return;
      const r = glisse.el.getBoundingClientRect();
      glisse.fantome = glisse.el.cloneNode(true);
      glisse.fantome.className = glisse.el.className + " fantome";
      Object.assign(glisse.fantome.style, {width: r.width + "px", left: 0, top: 0});
      glisse.dx = glisse.x0 - r.left; glisse.dy = glisse.y0 - r.top;
      document.body.appendChild(glisse.fantome);
      glisse.el.classList.add("tire"); $("#lb-compo").classList.add("en-glisse"); cacherBulle();
      document.body.classList.add("glisse-actif");
    }
    glisse.fantome.style.transform = `translate(${e.clientX - glisse.dx}px,${e.clientY - glisse.dy}px) rotate(-3deg) scale(1.08)`;
    const c = zoneSous(e.clientX, e.clientY);
    if (c !== glisse.cible) { glisse.cible && glisse.cible.classList.remove("survol"); c && c.classList.add("survol"); glisse.cible = c; }
  });
  addEventListener("pointerup", e => {
    if (!glisse) return;
    const g = glisse; glisse = null;
    if (!g.fantome) return;                    // simple clic
    g.el._glisse = true;
    document.body.classList.remove("glisse-actif");
    $("#lb-compo").classList.remove("en-glisse");
    g.cible && g.cible.classList.remove("survol");
    const c = zoneSous(e.clientX, e.clientY);
    if (c) { g.fantome.remove(); deplacer(g.nom, c.dataset.zone, +c.dataset.i); }
    else {                                     // lâché ailleurs : le joueur revient à sa place
      const r = g.el.getBoundingClientRect();
      g.fantome.style.transition = "transform .35s var(--ease)";
      g.fantome.style.transform = `translate(${r.left}px,${r.top}px)`;
      setTimeout(() => { g.fantome.remove(); g.el.classList.remove("tire"); }, 360);
    }
  });

  function bulleJ(j) {
    const n = j.note, e = j.etat;
    return `<b>${j.nom}</b><br><span class="bulle-doux">${j.postes.map(p => NOM_POSTE[p] || p).join(" · ") || "poste inconnu"}</span><br>
      ${e.type === "blesse" ? `<span class="bulle-hab z2">Blessé : ${e.motif}</span><br>` : e.type === "suspendu" ? `<span class="bulle-hab z2">${e.motif}</span><br>` : e.type === "incertain" ? `<span class="bulle-hab z1">Incertain : ${e.motif}</span><br>` : e.type === "repos" ? `<span class="bulle-doux">${e.motif}</span><br>` : ""}
      ${n ? `Fraîcheur <b>${n.note}</b> · ${n.niveau}<br>` : j.gardien ? "Gardien : pas de note<br>" : ""}
      <span class="bulle-doux">Titulaire ${j.titularisations} fois sur les ${j.sur} derniers matchs${CADRES.has(j.nom) ? " · cadre (meilleur onze en LDC)" : ""}</span>`;
  }

  /* cadres : le meilleur onze, poste par poste, d'après le temps de jeu en Ligue des champions
     (saison en cours, et dans une moindre mesure les deux précédentes) parmi les joueurs disponibles */
  function cadres() {
    const pris = new Set(), onze = {};
    ORDRE_AUTO.forEach(p => {
      const c = L.joueurs.filter(j => dispo(j) && !pris.has(j.nom) && j.postes.includes(p))
        .sort((a, b) => (b.ldc + (b.postes[0] === p ? 150 : 0) - (b.etat.type === "incertain" ? 1e5 : 0)) - (a.ldc + (a.postes[0] === p ? 150 : 0) - (a.etat.type === "incertain" ? 1e5 : 0)) || b.titularisations - a.titularisations)[0];
      if (c) { onze[p] = c.nom; pris.add(c.nom); }
    });
    return onze;
  }
  let CADRES = new Set();
  function objectifParDefaut() {
    const p = L.prochain, cl = L.classement;
    if (estImportant(p.competition)) return [`important`, `${p.competition} : on aligne le meilleur onze`];
    if (/^ligue 1/i.test(p.competition)) {
      if (!cl) return ["gestion", "classement indisponible : gestion par défaut"];
      if (cl.rang === 1 && cl.ecart >= 3) return ["gestion", `PSG 1er avec ${cl.ecart} pts d'avance sur ${cl.rival}`];
      return ["important", cl.rang === 1 ? `PSG 1er, seulement ${cl.ecart} pt${cl.ecart > 1 ? "s" : ""} d'avance sur ${cl.rival}` : `PSG ${cl.rang}e, ${-cl.ecart} pts derrière ${cl.rival}`];
    }
    return ["gestion", `${p.competition} : l'occasion de faire tourner`];
  }

  function proposer() {
    const obj = compo.objectif, fen = compo.fen;
    compo = vide(); compo.objectif = obj; compo.fen = fen;
    const pris = new Set(), ok = j => dispo(j) && !pris.has(j.nom);
    const frais = j => j.note ? j.note.note : 90;
    if (obj === "important") {
      // le meilleur onze : les cadres, même s'ils sont à gérer
      Object.assign(compo.postes, cadres()); Object.values(compo.postes).forEach(n => pris.add(n));
    } else {
      // gestion : on part du meilleur onze et on fait souffler les cadres qui ne sont pas assez frais
      // (moins de 85, ou moins de 90 si le prochain match important suit directement) ; le gardien reste
      const seuil = L.important && L.important.entre === 0 ? 90 : 85;
      const meilleur = cadres();
      Object.values(meilleur).forEach(n => pris.add(n));
      ORDRE_AUTO.forEach(p => {
        const c = meilleur[p] && parNom(meilleur[p]);
        if (!c) return;
        if (c.gardien || frais(c) >= seuil) { compo.postes[p] = c.nom; return; }
        // remplaçant de rotation : un joueur déjà utilisé cette saison, le plus frais et le plus utilisé à ce poste
        const alt = L.joueurs.filter(j => ok(j) && j.postes.includes(p) && j.etat.type !== "incertain" && !(j.note && j.note.niveau === "à préserver"))
          .sort((a, b) => ((b.titularisations > 0) - (a.titularisations > 0)) || (frais(b) / 100 + b.titularisations / 10 + (b.postes[0] === p ? .1 : 0))
            - (frais(a) / 100 + a.titularisations / 10 + (a.postes[0] === p ? .1 : 0)))[0];
        if (alt && frais(alt) > frais(c)) { compo.postes[p] = alt.nom; pris.add(alt.nom); pris.delete(c.nom); }
        else compo.postes[p] = c.nom;
      });
    }
    // banc : un gardien, puis les plus utiles (meilleurs en LDC pour un match important, cadres d'abord en gestion)
    const utilite = j => obj === "important" ? j.ldc : (CADRES.has(j.nom) ? 1e4 : 0) + j.titularisations * 100 + frais(j);
    const reste = L.joueurs.filter(ok).sort((a, b) => utilite(b) - utilite(a));
    const gb = reste.find(j => j.gardien);
    const banc = (gb ? [gb] : []).concat(reste.filter(j => j !== gb && !j.gardien), reste.filter(j => j !== gb && j.gardien)).slice(0, BANC);
    compo.banc = banc.map(j => j.nom);
    compo.hors = reste.filter(j => !banc.includes(j)).map(j => j.nom);
    // changements : 5, répartis sur les 3 fenêtres comme le PSG cette saison (2, 2, 1)
    const tit = Object.values(compo.postes).map(parNom).filter(j => !j.gardien);
    const ordreSortie = obj === "important"
      ? tit.slice().sort((a, b) => frais(a) - frais(b))                                         // les moins frais sortent
      : tit.slice().sort((a, b) => (CADRES.has(b.nom) - CADRES.has(a.nom)) || frais(a) - frais(b)); // les cadres alignés sortent tôt
    const libres = banc.filter(j => !j.gardien);
    const choixEntrant = (p, j) => {
      const tri = obj === "important" ? (a, b) => b.ldc - a.ldc : (a, b) => (CADRES.has(a.nom) - CADRES.has(b.nom)) || frais(b) - frais(a);
      return libres.filter(e => e.postes.includes(p)).sort(tri)[0] || libres.filter(e => e.ligne === j.ligne).sort(tri)[0] || libres.slice().sort(tri)[0];
    };
    // match important : changements plutôt tardifs ; gestion : les cadres alignés sortent dès la 1re fenêtre
    const fenetres = obj === "important" ? [1, 2, 2, 3, 3] : [1, 1, 2, 2, 3];
    ordreSortie.slice(0, MAX_CHG).forEach((j, k) => {
      const p = Object.keys(compo.postes).find(q => compo.postes[q] === j.nom), e = choixEntrant(p, j);
      if (!e) return;
      libres.splice(libres.indexOf(e), 1);
      compo.changes.push({sort: j.nom, entre: e.nom, w: fenetres[k]});
    });
    sauver(); dessinerCompo();
    $$("#lb-terrain .pion").forEach((p, i) => { p.style.animationDelay = `${i * 45}ms`; p.classList.add("pose"); });
  }

  /* ---------------- extrait de fiche (colonne de droite) ---------------- */
  let FICHES = null, enCours = null;
  const f1 = (x, d = 1) => x == null ? "–" : Number(x).toLocaleString("fr-FR", {minimumFractionDigits: d, maximumFractionDigits: d});
  async function extrait(nom) {
    if (!FICHES) FICHES = await fetch("data/joueurs.json").then(r => r.json()).catch(() => ({joueurs: []}));
    enCours = nom;
    $$("#lb-compo .pion").forEach(x => x.classList.toggle("consulte", x.dataset.nom === nom));
    const j = parNom(nom), fj = FICHES.joueurs.find(x => x.nom === nom), z = $("#lb-extrait");
    const m = fj ? fj.matchs.filter(x => x.min > 0) : [], mes = m.filter(x => x.km90 != null && x.min >= 20 && !x.est);
    const moy = k => mes.length ? mes.reduce((s, x) => s + x[k], 0) / mes.length : null;
    const km = m.reduce((s, x) => s + (x.km || 0), 0), hi = m.reduce((s, x) => s + (x.hi || 0), 0);
    const n = j.note, e = j.etat;
    // derniers matchs du PSG, joués ou non (banc, hors groupe, blessé), plus ses matchs joués en sélection
    const der = (() => {
      if (!fj) return [];
      const parId = Object.fromEntries(fj.matchs.map(x => [x.id, x]));
      const blesse = d => fj.blessures.some(b => b.debut <= d && (!b.fin || d < b.fin));
      const l = (FICHES.matchs_psg || []).map(mp => { const x = parId[mp.id];
        return x && x.min > 0 ? x : {date: mp.date, adversaire: mp.adversaire, nj: true,
          raison: blesse(mp.date) ? "blessé" : x ? "sur le banc" : "hors groupe"}; });
      fj.matchs.filter(x => !x.psg && x.min > 0).forEach(x => l.push(x));
      return l.sort((a, b) => a.date.localeCompare(b.date)).slice(-6).reverse();
    })();
    const pen = n ? [["Fatigue", n.fatigue, PEN.fatigue[1]], ["Enchaînement", n.enchainement, PEN.enchainement[1]], ["Retour de blessure", n.retour, PEN.retour[1]]] : [];
    const dC = s => new Date(s).toLocaleDateString("fr-FR", {day: "2-digit", month: "2-digit"});
    const ref = fj && fj.ref;
    z.classList.remove("entre"); void z.offsetWidth; z.classList.add("entre");
    z.innerHTML = `<div class="ex-tete">${av(j)}<div><h3>${j.nom}</h3>
        <p>${j.postes.map(p => `<span class="ex-poste">${p}</span>`).join("")}${fj && fj.age ? `<span>${fj.age} ans</span>` : ""}</p></div>
        <button class="fermer" aria-label="Fermer l'extrait">×</button></div>
      ${e.type === "incertain" ? `<p class="ex-etat incertain">Incertain · ${e.motif}<small>${e.detail || ""}</small></p>` : ""}
      ${e.type === "suspendu" ? `<p class="ex-etat blesse">${e.motif}<small>${e.detail || ""}</small></p>` : ""}
      ${e.type === "blesse" ? `<p class="ex-etat blesse">Blessé · ${e.motif}<small>depuis le ${new Date(e.depuis).toLocaleDateString("fr-FR", {day: "numeric", month: "long"})}</small></p>`
        : e.type === "repos" ? `<p class="ex-etat">${e.motif}</p>` : ""}
      ${n ? `<div class="ex-note"><span class="niv grand" style="--c:${NIV[n.niveau]}">${n.note}</span><div><b>Fraîcheur ${n.niveau}</b>
          ${pen.map(([l, v, c]) => `<div class="ex-pen"><span>${l}</span><i style="--l:${Math.abs(v) * 2}%;--c:${c}"></i><b>${v ? "−" + Math.abs(v) : "0"}</b></div>`).join("")}</div></div>`
        : j.gardien ? `<p class="ex-etat">Gardien : pas de note de fraîcheur.</p>` : ""}
      <div class="ex-chiffres">
        <div><small>Matchs</small><b>${m.length}</b></div><div><small>Minutes</small><b>${m.reduce((s, x) => s + x.min, 0).toLocaleString("fr-FR")}</b></div>
        <div><small>Titulaire</small><b>${j.titularisations}/${j.sur}</b><em>10 derniers</em></div>
        <div><small>Km / 90</small><b>${f1(moy("km90"))}</b>${ref && ref.km90 ? `<em>habitude ${f1(ref.km90[0])}–${f1(ref.km90[1])}</em>` : ""}</div>
        <div><small>&gt; 20 km/h</small><b>${km ? f1(hi / km * 100) + " %" : "–"}</b></div>
        <div><small>Sprints / 90</small><b>${f1(moy("sp90"))}</b></div></div>
      ${der.length ? `<p class="ligne-titre">Ses derniers matchs</p><div class="ex-matchs">${der.map(x => x.nj ? `<div class="ex-m nj">
          <span class="tv-d">${dC(x.date)}</span><span class="ex-adv">${x.adversaire}</span><span class="tv-b"></span>
          <span class="tv-v">${x.raison}</span></div>` : `<div class="ex-m">
          <span class="tv-d">${dC(x.date)}</span><span class="ex-adv">${x.adversaire}${x.psg ? "" : " (sél.)"}</span><span class="tv-b"><i style="width:${Math.min(x.min, 90) / 90 * 100}%"></i></span>
          <span class="tv-v"><b>${x.min}'</b>${x.km != null ? ` · ${x.est ? "≈ " : ""}${f1(x.km)} km` : ""}</span></div>`).join("")}</div>` : ""}
      <button class="bouton-clair ex-fiche">Ouvrir la fiche complète ›</button>`;
    $(".fermer", z).onclick = () => { enCours = null; $$("#lb-compo .pion").forEach(x => x.classList.remove("consulte"));
      z.innerHTML = `<p class="zone-vide">Clique sur un joueur pour voir un extrait de sa fiche.</p>`; };
    $(".ex-fiche", z).onclick = () => { Joueur.preparer(nom); history.pushState(null, "", "#joueur-fiche"); allerA("joueur-fiche"); };
  }

  /* ---------------- visuel PNG « Mon onze » (1080 × 1350, charte du site) ---------------- */
  const OPT_V = {fraicheur: false, changements: true, absents: true};
  // placement sur le terrain du visuel (plus serré en hauteur que celui du Laboratoire)
  const POS_V = {AG: [17, 15], BU: [50, 11], AD: [83, 15], MRG: [29, 40], MRD: [71, 40], MDC: [50, 52],
    DG: [12, 64], DCG: [36, 70], DCD: [64, 70], DD: [88, 64], GB: [50, 86]};
  const ORDRE_LIGNE = {Gardiens: 0, Défenseurs: 1, Milieux: 2, Attaquants: 3, Autres: 4};
  function visuelOnze(opt) {
    const p = L.prochain, d = new Date(p.date);
    const [g, dr] = p.domicile ? [["PSG", L.psg_logo], [p.adversaire, p.logo]] : [[p.adversaire, p.logo], ["PSG", L.psg_logo]];
    const ph = (j, cls) => j.photo ? `<span class="v-ph ${cls || ""}" style="background-image:url('${j.photo}')"></span>`
      : `<span class="v-ph v-init ${cls || ""}">${j.court.slice(0, 2).toUpperCase()}</span>`;
    const anneau = j => opt.fraicheur && j.note ? `--a:${NIV[j.note.niveau]}` : "--a:rgba(238,241,247,.85)";
    const terrain = Object.entries(POSTES).map(([poste, [x, y]]) => {
      const j = compo.postes[poste] && parNom(compo.postes[poste]); if (!j) return "";
      const c = opt.changements && compo.changes.find(c => c.sort === j.nom), e = c && parNom(c.entre);
      const [vx, vy] = POS_V[poste];
      return `<div class="v-j" style="left:${vx}%;top:${vy}%;${anneau(j)}">${ph(j)}
        ${opt.fraicheur && j.note ? `<b class="v-note">${j.note.note}</b>` : ""}
        ${e ? `<span class="v-chg">${ph(e, "mini")}<b>${minute(c)}'</b></span>` : ""}
        <span class="v-nom">${j.court}</span></div>`;
    }).join("");
    const banc = compo.banc.filter(Boolean).map(parNom).sort((a, b) => ORDRE_LIGNE[a.ligne] - ORDRE_LIGNE[b.ligne]);
    const hors = compo.hors.map(parNom).filter(Boolean).sort((a, b) => ORDRE_LIGNE[a.ligne] - ORDRE_LIGNE[b.ligne]);
    const abs = L.joueurs.filter(j => j.etat.type === "blesse" || j.etat.type === "suspendu" || (j.etat.type === "incertain" && !place(j.nom)));
    return `<div class="visuel" id="visuel-onze">
      <div class="v-halo h1"></div><div class="v-halo h2"></div>
      <div class="v-haut">
        <div><h1 class="v-titre">MON <em>ONZE</em></h1>
          <p class="v-match"><b>${g[0]} – ${dr[0]}</b></p><p class="v-comp">${p.competition}</p></div>
        <div class="v-droite"><span class="v-logos">${g[1] ? `<img src="${g[1]}" alt="">` : ""}${dr[1] ? `<img src="${dr[1]}" alt="">` : ""}</span>
          <p class="v-date">${(s => s[0].toUpperCase() + s.slice(1))(d.toLocaleDateString("fr-FR", {weekday: "long", day: "numeric", month: "long"}))} · ${d.toLocaleTimeString("fr-FR", {hour: "2-digit", minute: "2-digit"}).replace(":", "h")}</p>
          ${p.stade ? `<p class="v-stade">${p.stade}</p>` : ""}</div>
      </div>
      <div class="v-terrain"><svg viewBox="0 0 100 100" preserveAspectRatio="none"><rect x="1" y="1" width="98" height="98" rx="1.5"/>
        <line x1="1" y1="50" x2="99" y2="50"/><circle cx="50" cy="50" r="9"/><rect x="27" y="1" width="46" height="15"/><rect x="27" y="84" width="46" height="15"/>
        <rect x="39" y="1" width="22" height="5"/><rect x="39" y="94" width="22" height="5"/></svg>${terrain}</div>
      <p class="v-rub">Remplaçants <span>${banc.length}</span></p>
      <div class="v-banc">${banc.map(j => { const c = opt.changements && compo.changes.find(c => c.entre === j.nom);
        return `<div class="v-r" style="${anneau(j)}">${ph(j)}<span>${j.court}</span>${c ? `<em>↑ ${minute(c)}'</em>` : ""}</div>`; }).join("")}</div>
      <div class="v-bas">
        ${hors.length ? `<div><p class="v-rub">Hors groupe <span>${hors.length}</span></p><p class="v-liste">${hors.map(j => j.court).join(" · ")}</p></div>` : ""}
        ${opt.absents && abs.length ? `<div><p class="v-rub">Absents <span>${abs.length}</span></p><p class="v-abs-l">${abs.map(j => `<span class="v-abs ${j.etat.type}"><i>${j.etat.type === "blesse" ? "+" : j.etat.type === "suspendu" ? "" : "?"}</i><b>${j.court}</b>${j.etat.type === "suspendu" ? "suspendu" : j.etat.motif.toLowerCase()}</span>`).join("")}</p></div>` : ""}
      </div>
      <p class="v-pied">Données : Sofascore, psg.fr${opt.fraicheur ? " · anneau : note de fraîcheur (frais, à gérer, à préserver)" : ""}</p>
    </div>`;
  }
  function chargerScript(src) {
    return new Promise((ok, ko) => { if (window.htmlToImage) return ok();
      const s = document.createElement("script"); s.src = src; s.onload = ok; s.onerror = ko; document.head.appendChild(s); });
  }
  function ouvrirVisuel() {
    const fond = document.createElement("div");
    fond.className = "loupe-fond";
    fond.innerHTML = `<div class="loupe verre v-boite"><div class="loupe-tete"><h3>Visuel « Mon onze »</h3>
        <span class="loupe-aide">1080 × 1350 · Instagram</span><button class="fermer" aria-label="Fermer">×</button></div>
      <div class="v-options">${[["fraicheur", "Anneaux de fraîcheur"], ["changements", "Changements"], ["absents", "Absents"]].map(([k, n]) =>
        `<label class="v-opt"><input type="checkbox" data-k="${k}" ${OPT_V[k] ? "checked" : ""}><span>${n}</span></label>`).join("")}
        <button class="bouton-rouge v-dl">⤓ Télécharger le PNG</button></div>
      <div class="v-apercu"><div class="v-echelle"></div></div><p class="v-msg"></p></div>`;
    document.body.appendChild(fond);
    requestAnimationFrame(() => fond.classList.add("ouvert"));
    const zone = $(".v-echelle", fond);
    const rendre = () => { zone.innerHTML = visuelOnze(OPT_V);
      const k = Math.min(($(".v-apercu", fond).clientWidth) / 1080, (innerHeight * .68) / 1350);
      zone.style.transform = `scale(${k})`; zone.parentNode.style.height = 1350 * k + "px"; zone.parentNode.style.width = 1080 * k + "px"; };
    rendre();
    $$(".v-opt input", fond).forEach(i => i.onchange = () => { OPT_V[i.dataset.k] = i.checked; rendre(); });
    $(".v-dl", fond).onclick = async () => {
      const msg = $(".v-msg", fond); msg.textContent = "Préparation de l'image…";
      try {
        await chargerScript("lib/html-to-image.js");   // bibliothèque gardée dans le site (pas besoin d internet)
        const noeud = $("#visuel-onze", fond);
        const url = await htmlToImage.toPng(noeud, {width: 1080, height: 1350, pixelRatio: 1, style: {transform: "none"}});
        const a = document.createElement("a");
        a.href = url; a.download = `mon_onze_${L.prochain.jour}_${L.prochain.adversaire.replace(/\s+/g, "_")}.png`;
        document.body.appendChild(a); a.click(); a.remove();
        msg.textContent = "Image téléchargée.";
      } catch (e) { msg.textContent = "Le téléchargement n'a pas pu se faire ici : ouvre le site en local (python3 serveur.py)."; }
    };
    const fermer = () => { fond.classList.remove("ouvert"); setTimeout(() => fond.remove(), 300); removeEventListener("keydown", ech); };
    const ech = e => e.key === "Escape" && fermer();
    addEventListener("keydown", ech);
    $(".fermer", fond).onclick = fermer;
    fond.onclick = e => { if (e.target === fond) fermer(); };
  }

  /* ---------------- après le match : fraîcheur prévue au match suivant ---------------- */
  const HP_ = () => matchMedia("(max-width:600px)").matches ? 66 : 52;
  function minutesPrevues(nom) {
    if (Object.values(compo.postes).includes(nom)) { const c = compo.changes.find(c => c.sort === nom); return c ? minute(c) : 90; }
    const e = compo.changes.find(c => c.entre === nom); return e ? 90 - minute(e) : 0;
  }
  function role(nom) {
    const p = Object.keys(compo.postes).find(k => compo.postes[k] === nom);
    if (p) { const c = compo.changes.find(c => c.sort === nom); return c ? `Titulaire, sort à ${minute(c)}'` : "Titulaire, 90'"; }
    const e = compo.changes.find(c => c.entre === nom); if (e) return `Entre à ${minute(e)}' (${90 - minute(e)} min)`;
    return compo.banc.includes(nom) ? "Banc, ne joue pas" : compo.hors.includes(nom) ? "Hors groupe" : "Pas placé";
  }
  function projection() {
    if (!L.suivant) return `<section class="bloc verre"><h2>Après le match</h2><p class="meta-g">Pas de match suivant au calendrier.</p></section>`;
    const s = L.suivant, d = new Date(s.date), j_ = Math.round((jourMs(s.jour) - jourMs(L.prochain.jour)) / 864e5);
    const js = L.joueurs.filter(j => !j.gardien && j.proj && dispo(j));
    return `<section class="bloc verre" id="lb-proj">
      <div class="bloc-tete"><div><h2>Après le match</h2><p>Fraîcheur prévue avant <b>${s.domicile ? "PSG – " + s.adversaire : s.adversaire + " – PSG"}</b>
        (${d.toLocaleDateString("fr-FR", {weekday: "long", day: "numeric", month: "long"})}, ${j_} jours après), si chacun joue les minutes prévues ci-dessus.</p></div>
        <div class="segment" id="lb-intens">${Object.entries(INTENS).map(([k, [, n]]) => `<button data-p="${k}">${n}</button>`).join("")}</div></div>
      <div class="lb-resume" id="lb-proj-resume"></div>
      <div class="pj-entete"><span></span><span>Match préparé</span><span>Aujourd'hui</span><span></span><span>Avant ${s.adversaire}</span><span>Écart</span></div>
      <div class="pj-liste" style="height:${js.length * HP_()}px">${js.map(j => `<div class="pj-l" data-nom="${j.nom}">
        <div class="bj-qui">${av(j)}<span><b>${j.court}</b><small>${j.postes[0] || ""}</small></span></div>
        <span class="pj-role"></span><span class="pj-n avant"></span><span class="pj-fl">→</span><span class="pj-n apres"></span><span class="pj-d"></span></div>`).join("")}</div>
      <p class="note-bas">Projection : la note du match suivant est recalculée avec la même formule que partout sur le site, en ajoutant le match préparé
        (minutes prévues ; intensité ${INTENS.standard[1].toLowerCase()} = 1, ou 1,2 pour un match intense). Un joueur qui ne joue pas récupère.</p>
    </section>`;
  }
  const pastille = n => n == null ? `<span class="niv vide">–</span>` : `<span class="niv" style="--c:${NIV[n.niveau]}">${n.note}</span>`;
  function majProjection() {
    const z = $("#lb-proj"); if (!z || !L.suivant) return;
    const D1 = jourMs(L.prochain.jour), i = INTENS[intensite][0];
    const lignes = $$(".pj-l", z).map(el => { const j = parNom(el.dataset.nom), m = minutesPrevues(j.nom);
      const apres = noteA(j, L.suivant.jour, m ? [{t: D1, m, i}] : []);
      return {el, j, m, apres}; });
    const ordre = [...lignes].sort((a, b) => (a.apres.note ?? 999) - (b.apres.note ?? 999) || b.m - a.m);
    lignes.forEach(x => { const r = ordre.indexOf(x), av_ = x.j.note, ap = x.apres.note == null ? null : x.apres;
      x.el.style.transform = `translateY(${r * HP_()}px)`;
      $(".pj-role", x.el).textContent = role(x.j.nom);
      $(".pj-role", x.el).classList.toggle("joue", x.m > 0);
      $(".pj-n.avant", x.el).innerHTML = pastille(av_);
      $(".pj-n.apres", x.el).innerHTML = pastille(ap);
      const d = ap && av_ ? ap.note - av_.note : null;
      $(".pj-d", x.el).innerHTML = d == null ? "" : `<b class="${d < 0 ? "baisse" : d > 0 ? "hausse" : ""}">${d > 0 ? "+" : d < 0 ? "−" : ""}${Math.abs(d)}</b>`;
      x.el.onmousemove = e => montrerBulle(bulleProj(x), e.clientX, e.clientY); x.el.onmouseleave = cacherBulle; });
    const n = k => lignes.filter(x => x.apres.niveau === k).length;
    $("#lb-proj-resume").innerHTML = `<div><small>Frais</small><b style="color:${NIV.frais}">${n("frais")}</b></div>
      <div><small>À gérer</small><b style="color:${n("à gérer") ? NIV["à gérer"] : ""}">${n("à gérer")}</b></div>
      <div><small>À préserver</small><b style="color:${n("à préserver") ? NIV["à préserver"] : ""}">${n("à préserver")}</b></div>
      <div><small>Minutes prévues</small><b>${lignes.reduce((s, x) => s + x.m, 0)}</b><em>joueurs de champ</em></div>
      ${lignes.filter(x => x.apres.niveau === "à préserver").map(x => `<span class="al rouge">${x.j.court} arriverait « à préserver » (${x.apres.note})</span>`).join("")}`;
  }
  function bulleProj(x) {
    const a = x.apres;
    if (a.note == null) return `<b>${x.j.nom}</b><br>Blessé au match suivant`;
    const l = [[PEN.fatigue[0], a.fatigue], [PEN.enchainement[0] + (a.serie > 1 ? ` (${a.serie} matchs, ${a.repos} j de repos)` : ""), a.enchainement], [PEN.retour[0], a.retour]];
    return `<b>${x.j.nom} · ${a.note}/100 avant ${L.suivant.adversaire}</b><br><span class="bulle-doux">${role(x.j.nom)}</span>
      <table class="bulle-t">${l.map(([t_, v]) => `<tr><td>${t_}</td><td><b>${v ? "−" + Math.abs(v) : "0"}</b></td></tr>`).join("")}</table>`;
  }

  /* ---------------- fraîcheur du groupe ---------------- */
  function fraicheur() {
    const js = L.joueurs.filter(j => j.note).sort((a, b) => b.note.note - a.note.note);
    return `<section class="bloc verre">
      <div class="bloc-tete"><div><h2>Fraîcheur du groupe</h2><p>Chaque barre part de 100 : la partie claire est la note, les segments de couleur ce qui a été retiré. Survole pour le détail.</p></div></div>
      <div class="legende-match">${Object.values(PEN).map(([n, c]) => `<span><i style="background:${c}"></i>${n}</span>`).join("")}
        <span><i class="pt-niv" style="background:${NIV.frais}"></i>frais ≥ 80</span><span><i class="pt-niv" style="background:${NIV["à gérer"]}"></i>à gérer 65–79</span><span><i class="pt-niv" style="background:${NIV["à préserver"]}"></i>à préserver &lt; 65</span></div>
      <div class="fr-liste">${js.map(j => { const n = j.note;
        return `<div class="fr-l" data-nom="${j.nom}"><div class="bj-qui">${av(j)}<span><b>${j.court}</b><small>${j.postes[0] || ""}</small></span></div>
          <div class="fr-barre"><i class="fr-note" data-l="${n.note}%"></i>${Object.keys(PEN).map(k => n[k] ? `<i class="fr-pen" data-l="${Math.abs(n[k])}%" style="background:${PEN[k][1]}"></i>` : "").join("")}</div>
          <div class="fr-val"><b>${n.note}</b><span class="niv" style="--c:${NIV[n.niveau]}">${n.niveau}</span></div></div>`; }).join("")}</div>
    </section>`;
  }
  function bulleNote(j) {
    const n = j.note;
    const l = [[PEN.fatigue[0], n.fatigue], [PEN.enchainement[0] + (n.serie > 1 ? ` (${n.serie} matchs, ${n.repos} j de repos)` : ""), n.enchainement],
      [PEN.retour[0] + (n.retour_txt ? ` (${n.retour_txt.replace("revient de blessure ", "").replace(/[()]/g, "")})` : ""), n.retour]];
    return `<b>${j.nom} · ${n.note}/100</b><table class="bulle-t">${l.map(([t, v]) => `<tr><td>${t}</td><td><b>${v ? "−" + Math.abs(v) : "0"}</b></td></tr>`).join("")}</table>
      ${n.derniers.length ? `<span class="bulle-doux">Matchs des 10 derniers jours : ${n.derniers.map(([d, m, i]) => `${d} (${m}', intensité ${f(i, 2)})`).join(", ")}</span>` : ""}`;
  }

  /* ---------------- état du groupe ---------------- */
  function etat() {
    const bl = L.joueurs.filter(j => j.etat.type === "blesse"), inc = L.joueurs.filter(j => j.etat.type === "incertain");
    const su = L.joueurs.filter(j => j.etat.type === "suspendu");
    const rt = L.joueurs.filter(j => j.note && j.note.retour);
    const carte = (j, cls, sous) => `<button class="tv-reste ${cls}" data-nom="${j.nom}" ${j.etat.detail ? `title="${j.etat.detail.replace(/"/g, "'")}"` : ""}>${av(j)}<span><b>${j.court}</b><small>${sous}</small></span></button>`;
    const dL = s => new Date(s).toLocaleDateString("fr-FR", {day: "numeric", month: "long"});
    const col = (titre, js, rendu) => `<div><p class="ligne-titre">${titre} <span>${js.length}</span></p><div class="lb-col">${js.map(rendu).join("") || `<p class="zone-vide">Aucun</p>`}</div></div>`;
    return `<section class="bloc verre">
      <div class="bloc-tete"><div><h2>État du groupe</h2><p>D'après les communiqués médicaux du club et les sanctions (carton rouge au dernier match de la compétition, liste des suspendus Sofascore). Incertain : gêne, repos ou soins par précaution, ou absent du dernier match sans avoir rejoué depuis.</p></div></div>
      <div class="lb-etat${su.length ? " quatre" : ""}">
        ${col("Blessés", bl, j => carte(j, "blesse", `${j.etat.motif} · depuis le ${dL(j.etat.depuis)}`))}
        ${su.length ? col("Suspendus", su, j => carte(j, "blesse suspendu", j.etat.detail || j.etat.motif)) : ""}
        ${col("Incertains", inc, j => carte(j, "incertain", `${j.etat.motif} · depuis le ${dL(j.etat.depuis)}`))}
        ${col("Retours de blessure", rt, j => carte(j, "", j.note.retour_txt.replace("revient de blessure", "de retour") + ` · ${j.note.retour}`))}
      </div></section>`;
  }

  function segmentLb(el, actif, rappel) {
    const maj = v => { $$("button", el).forEach(b => b.classList.toggle("on", b.dataset.p === v));
      const b = $(`button[data-p="${v}"]`, el); el.style.setProperty("--x", b.offsetLeft + "px"); el.style.setProperty("--w", b.offsetWidth + "px"); };
    el.onclick = e => { const b = e.target.closest("button"); if (!b) return; maj(b.dataset.p); rappel(b.dataset.p); };
    requestAnimationFrame(() => maj(actif));
  }

  /* ---------------- page ---------------- */
  async function afficher() {
    if (!L) L = await fetch("data/labo.json").then(r => r.json());
    const c = $("#labo-contenu");
    if (!L.prochain) { c.innerHTML = `<p class="meta-g">Aucun match à venir dans le calendrier.</p>`; return; }
    BANC = /champions league/i.test(L.prochain.competition) ? 12 : 9;
    compo = charger();
    CADRES = new Set(Object.values(cadres()));
    const [objDef, raison] = objectifParDefaut();
    if (!compo.objectif) compo.objectif = objDef;
    if (!compo.fen) compo.fen = (L.fenetres || [{minute: 60}, {minute: 70}, {minute: 80}]).map(f => f.minute);
    // anciennes compositions (minute libre) : rattachées à la fenêtre la plus proche
    compo.changes.forEach(c => { if (c.w == null) { const m = c.min || 65; c.w = m <= 46 ? 0 : 1 + [0, 1, 2].reduce((b_, k) => Math.abs(compo.fen[k] - m) < Math.abs(compo.fen[b_] - m) ? k : b_, 0); delete c.min; } });
    // un joueur blessé depuis la dernière visite quitte la composition
    Object.entries(compo.postes).forEach(([p, n]) => { const j = parNom(n); if (!j || !dispo(j)) delete compo.postes[p]; });
    compo.banc = compo.banc.map(n => { const j = n && parNom(n); return j && dispo(j) ? n : undefined; });
    compo.hors = compo.hors.filter(n => { const j = parNom(n); return j && dispo(j); });
    c.innerHTML = `${entete()}
      ${etat()}
      <section class="bloc verre" id="lb-compo">
        <div class="bloc-tete"><div><h2>Ma composition</h2><p>Glisse les joueurs sur le terrain, le banc ou hors du groupe (ou clique un joueur puis une place). L'anneau donne la fraîcheur.</p></div>
          <div class="lb-boutons"><button class="bouton-rouge" id="lb-auto">Proposer un onze</button><button class="bouton-clair" id="lb-vider">Vider</button><button class="bouton-clair" id="lb-png">⤓ Visuel PNG</button></div></div>
        <div class="lb-objectif"><span class="lb-obj-lib">Objectif du match</span>
          <div class="segment" id="lb-obj">${Object.entries(OBJ).map(([k, n]) => `<button data-p="${k}">${n}</button>`).join("")}</div>
          <span class="lb-obj-raison">Proposé : <b>${OBJ[objDef].toLowerCase()}</b> (${raison})${L.classement ? ` · Ligue 1 : ${L.classement.rang}${L.classement.rang === 1 ? "er" : "e"}, ${L.classement.points} pts` : ""}</span>
          <p class="lb-obj-aide" id="lb-obj-aide"></p></div>
        <div class="lb-resume" id="lb-resume"></div>
        <div class="lb-grille">
          <div><div class="terrain" id="lb-terrain"></div>
            <p class="ligne-titre">Banc</p><div class="lb-banc" id="lb-banc"></div>
            <div class="lb-chgts" id="lb-chgts"></div>
            <p class="ligne-titre">Hors groupe</p><div class="lb-hors" data-zone="hors" id="lb-hors"></div></div>
          <div class="lb-droite"><div class="lb-reservoir" data-zone="reservoir" id="lb-reservoir"></div>
            <div class="lb-extrait verre" id="lb-extrait"><p class="zone-vide">Clique sur un joueur pour voir un extrait de sa fiche.</p></div></div>
        </div>
      </section>
      ${projection()}
      ${fraicheur()}`;
    $("#lb-auto").onclick = proposer;
    $("#lb-png").onclick = ouvrirVisuel;
    const aide = () => $("#lb-obj-aide").innerHTML = compo.objectif === "important"
      ? "Le meilleur onze (les cadres, même « à gérer »), changements surtout en 2e et 3e fenêtres avec les remplaçants les plus utilisés en LDC."
      : `Le meilleur onze, mais les cadres qui ne sont pas assez frais (moins de ${L.important && L.important.entre === 0 ? 90 : 85}) soufflent ; un cadre aligné sort à la 1re fenêtre.${L.important ? ` Prochain match important : <b>${L.important.adversaire}</b> (${new Date(L.important.date).toLocaleDateString("fr-FR", {day: "numeric", month: "long"})}${L.important.entre ? `, dans ${L.important.entre + 1} matchs` : ", juste après"}).` : ""}`;
    aide();
    segmentLb($("#lb-obj"), compo.objectif, k => { compo.objectif = k; sauver(); aide(); });
    if ($("#lb-intens")) segmentLb($("#lb-intens"), intensite, k => { intensite = k; majProjection(); });
    $("#lb-vider").onclick = () => { compo = Object.assign(vide(), {objectif: compo.objectif, fen: compo.fen}); sauver(); dessinerCompo(); };
    dessinerCompo();
    majProjection();
    // la zone « réservoir » remet un joueur hors composition
    const res = $("#lb-reservoir");
    $$(".fr-l", c).forEach(el => { const j = parNom(el.dataset.nom);
      el.onmousemove = e => montrerBulle(bulleNote(j), e.clientX, e.clientY); el.onmouseleave = cacherBulle;
      el.onclick = () => { cacherBulle(); Joueur.preparer(j.nom); history.pushState(null, "", "#joueur-fiche"); allerA("joueur-fiche"); }; });
    $$(".lb-etat .tv-reste", c).forEach(el => el.onclick = () => { Joueur.preparer(el.dataset.nom); history.pushState(null, "", "#joueur-fiche"); allerA("joueur-fiche"); });
    // barres de fraîcheur : remplissage progressif
    requestAnimationFrame(() => $$(".fr-l", c).forEach((l, n) => setTimeout(() => $$(".fr-barre i", l).forEach(b => b.style.width = b.dataset.l), 150 + n * 35)));
  }
  return {afficher, _visuel: () => visuelOnze(OPT_V), _noteA: (nom, jour, extra) => noteA(parNom(nom), jour, extra), _charge: async () => { if (!L) L = await fetch("data/labo.json").then(r => r.json()); return L; }};
})();
