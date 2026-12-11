/* Rubrique Période : choix de la plage, tuiles, courbes d'évolution, charge des joueurs */
const Periode = (() => {
  const CATS = {L1: ["Ligue 1", "#4f8bff"], LDC: ["Ligue des champions", "#f0b429"], CDF: ["Coupe de France", "#ff6a5c"],
    autres: ["Autres", "#2dd4bf"], selection: ["Sélection", "#a78bfa"]};
  const COUL_J = ["#5aa9ff", "#ff7a59", "#43d19e", "#c792ff"];     // couleurs des joueurs superposés (ordre fixe)
  const MET = {   // indicateurs des courbes : [équipe, joueur]
    min: {nom: "Temps de jeu", eq: null, j: "min", unite: " min", dec: 0},
    km: {nom: "Distance", eq: "km", j: "km", unite: " km", dec: 1},
    hip: {nom: "Course > 20 km/h", eq: "hi_pct", j: "hip", unite: " %", dec: 1},
    sp: {nom: "Sprints", eq: "sprints", j: "sp", unite: "", dec: 0},
  };
  const CHARGE = {
    expo: {nom: "Temps de jeu", u: " %", dec: 0},
    km: {nom: "Distance", u: " km", dec: 1},
    hi: {nom: "Course > 20 km/h", u: " km", dec: 1},
    sp: {nom: "Sprints", u: "", dec: 0},
  };
  const HL_ = () => matchMedia("(max-width:600px)").matches ? 70 : 54;
  let M = null, J = null, a = null, b = null, met = "km", charge = "expo", choisis = [], raccourci = "5", comps = null;
  const ok = m => comps.has(m.cat);                       // filtre de compétition

  const f = (x, d = 0) => x == null || isNaN(x) ? "–" : Number(x).toLocaleString("fr-FR", {minimumFractionDigits: d, maximumFractionDigits: d});
  const dC = s => new Date(s).toLocaleDateString("fr-FR", {day: "2-digit", month: "2-digit"});
  const dL = s => new Date(s).toLocaleDateString("fr-FR", {day: "numeric", month: "long"});
  const av = j => j.photo ? `<span class="avatar" style="background-image:url('${j.photo}')"></span>`
    : `<span class="avatar initiales">${j.court.slice(0, 2).toUpperCase()}</span>`;
  const charger = () => (M && J) ? Promise.resolve() : Promise.all([
    fetch("data/matchs.json").then(r => r.json()), fetch("data/joueurs.json").then(r => r.json())]).then(([m, j]) => { M = m; J = j; });
  const dansPeriode = () => M.matchs.slice(a, b + 1).filter(ok);
  const tousCats = () => comps.size === new Set(M.matchs.map(m => m.cat)).size;
  const score = m => m.domicile ? `${m.score_psg}-${m.score_adv}` : `${m.score_adv}-${m.score_psg}`;

  /* ---------------- choix de la période ---------------- */
  function raccourcis() {
    const n = M.matchs.length, r = [["5", "5 derniers"], ["10", "10 derniers"]];
    // dernière trêve : dernier écart d'au moins 10 jours entre deux matchs (toutes compétitions)
    let t = null;
    for (let i = n - 1; i > 0; i--) if ((new Date(M.matchs[i].date) - new Date(M.matchs[i - 1].date)) / 864e5 >= 10) { t = i; break; }
    if (t != null && M.matchs.slice(t).some(ok)) r.push(["treve", "Depuis la dernière trêve"]);
    const mois = [...new Set(M.matchs.filter(ok).map(m => m.date.slice(0, 7)))];
    mois.forEach(x => r.push(["m" + x, new Date(x + "-01").toLocaleDateString("fr-FR", {month: "long"})]));
    r.push(["saison", "Saison"]);
    return {liste: r, treve: t};
  }
  function appliquer(k) {
    raccourci = k;
    const n = M.matchs.length, {treve} = raccourcis();
    const idx = M.matchs.map((m, i) => ok(m) ? i : -1).filter(i => i >= 0);    // matchs de la compétition choisie
    if (k === "5" || k === "10") { b = idx.at(-1); a = idx[Math.max(0, idx.length - +k)]; }
    else if (k === "treve" && treve != null) { a = treve; b = n - 1; }
    else if (k === "saison" || k === "treve") { a = 0; b = n - 1; }
    else { const ids = idx.filter(i => M.matchs[i].date.startsWith(k.slice(1))); if (!ids.length) return appliquer("saison"); a = ids[0]; b = ids.at(-1); }
  }
  function boutonsRaccourcis() {
    $("#p-raccourcis").innerHTML = raccourcis().liste.map(([k, t]) => `<button data-k="${k}">${t}</button>`).join("");
  }
  let clicA = null;   // premier clic dans le bandeau
  function bandeau(root) {
    const bd = $("#p-bandeau", root);
    bd.innerHTML = M.matchs.map((m, i) => `<button class="bm" data-i="${i}" style="--c:${CATS[m.cat][1]}"
        title="${m.domicile ? "PSG – " + m.adversaire : m.adversaire + " – PSG"} · ${m.competition}">
        <span class="bm-logo">${m.logo ? `<img src="${m.logo}" alt="">` : m.adversaire.slice(0, 3)}</span>
        <b class="r-${m.resultat}">${score(m)}</b><small>${dC(m.date)}</small></button>`).join("");
    bd.onclick = e => {
      const x = e.target.closest(".bm"); if (!x) return;
      const i = +x.dataset.i;
      if (clicA == null) { clicA = i; a = b = i; } else { a = Math.min(clicA, i); b = Math.max(clicA, i); clicA = null; }
      raccourci = null; majChoix(); rafraichir();
    };
    bd.onmouseover = e => {     // aperçu de la plage pendant la sélection
      if (clicA == null) return; const x = e.target.closest(".bm"); if (!x) return;
      const i = +x.dataset.i, lo = Math.min(clicA, i), hi = Math.max(clicA, i);
      $$(".bm", bd).forEach(el => el.classList.toggle("apercu", +el.dataset.i >= lo && +el.dataset.i <= hi));
    };
  }
  function majChoix() {
    $$("#p-raccourcis button").forEach(x => x.classList.toggle("on", x.dataset.k === raccourci));
    $$("#p-bandeau .bm").forEach(x => { const i = +x.dataset.i;
      x.classList.toggle("hors", !ok(M.matchs[i]));
      x.classList.toggle("dans", i >= a && i <= b && ok(M.matchs[i])); x.classList.toggle("bord", i === a || i === b);
      x.classList.toggle("attente", i === clicA); x.classList.remove("apercu"); });
    const pp = dansPeriode(), n = pp.length, m0 = pp[0] || M.matchs[a], m1 = pp.at(-1) || M.matchs[b];
    $("#p-resume").innerHTML = clicA != null ? `Clique le dernier match de la période`
      : `<b>${n} match${n > 1 ? "s" : ""}</b> · ${n > 1 ? `du ${dL(m0.date)} au ${dL(m1.date)}` : dL(m0.date)}`;
    const x = $(`#p-bandeau .bm[data-i="${b}"]`), bd = $("#p-bandeau");
    if (x && clicA == null) bd.scrollTo({left: x.offsetLeft - bd.clientWidth + x.offsetWidth + 40, behavior: "smooth"});
  }

  /* ---------------- tuiles ---------------- */
  function moy(ms, k) { const v = ms.map(m => m.equipe && m.equipe[k]).filter(x => x != null); return v.length ? v.reduce((s, x) => s + x, 0) / v.length : null; }
  function tuiles(c) {
    const p = dansPeriode(), reste = M.matchs.filter((m, i) => (i < a || i > b) && ok(m));
    const v = p.filter(m => m.resultat === "V").length, n = p.filter(m => m.resultat === "N").length, d = p.filter(m => m.resultat === "D").length;
    const ec = (k, pts) => {
      const x = moy(p, k), y = moy(reste, k);
      if (x == null) return "<em>pas de données mesurées</em>";
      if (!reste.length || y == null) return "<em>moyenne de la saison</em>";
      const e = pts ? x - y : (x / y - 1) * 100;
      return `<em>${Math.abs(e) < (pts ? .05 : .5) ? "comme le reste de la saison" : `${e > 0 ? "▲ +" : "▼ −"}${f(Math.abs(e), 1)} ${pts ? "pt" : "%"} vs reste de la saison`}</em>`;
    };
    c.innerHTML = `
      <div class="tuile verre"><small>Bilan</small><b class="vnd"><span class="v">${v}</span><span class="n">${n}</span><span class="d">${d}</span></b><em>victoires · nuls · défaites</em></div>
      <div class="tuile verre"><small>Distance par match</small><b>${f(moy(p, "km"), 1)} km</b>${ec("km")}</div>
      <div class="tuile verre"><small>Course &gt; 20 km/h</small><b>${f(moy(p, "hi_pct"), 1)} %</b>${ec("hi_pct", true)}</div>
      <div class="tuile verre"><small>Sprints par match</small><b>${f(moy(p, "sprints"))}</b>${ec("sprints")}</div>`;
  }

  /* ---------------- courbes d'évolution ---------------- */
  function series() {
    const p = dansPeriode(), x = MET[met];
    if (!choisis.length) return {pts: p, series: [{nom: "Équipe", coul: "#d6def0", vals: p.map(m => m.equipe ? m.equipe[x.eq] : null), equipe: true}]};
    const s = choisis.map((nom, n) => ({nom: (J.joueurs.find(j => j.nom === nom) || {}).court || nom, coul: COUL_J[n],
      vals: p.map(m => { const l = m.joueurs.find(j => j.nom === nom);
        return !l ? {nj: "Pas dans le groupe"} : !l.min ? {nj: "Sur le banc"} : l[x.j] != null ? {v: l[x.j], min: l.min, est: l.estime && met !== "min"} : {nd: true, min: l.min}; })}));
    // en % > 20 km/h, la moyenne de l'équipe sert de repère (même échelle)
    if (met === "hip") s.push({nom: "Équipe", coul: "#8f98ab", vals: p.map(m => m.equipe ? m.equipe.hi_pct : null), equipe: true, pointille: true});
    return {pts: p, series: s};
  }
  function trace(zone, {H = 260, anim = true} = {}) {
    const {pts, series: S} = series(), x = MET[met];
    if (met === "min" && !choisis.length) { zone.innerHTML = `<p class="meta-g vide-c">Choisis un ou plusieurs joueurs ci-dessus pour voir leurs minutes jouées à chaque match.</p>`; return; }
    const L = zone.clientWidth || 900, g = 46, dr = 14, h = 18, bas = 30;
    const val = o => o == null ? null : typeof o === "number" ? o : o.v != null ? o.v : o.nj ? 0 : null;
    const toutes = S.flatMap(s => s.vals.map(val)).filter(v => v != null);
    if (!toutes.length) { zone.innerHTML = `<p class="meta-g">Pas de données mesurées sur cette période.</p>`; return; }
    let mn = Math.min(...toutes), mx = Math.max(...toutes); const pad = (mx - mn) * .15 || 1;
    const y0 = mn - pad < 0 || mn === 0 ? 0 : mn - pad, y1 = mx + pad;
    const n = pts.length, X = i => n === 1 ? (g + L - dr) / 2 : g + i * (L - g - dr) / (n - 1);
    const Y = v => h + (1 - (v - y0) / (y1 - y0)) * (H - h - bas);
    // graduations « rondes » (1, 2, 2,5 ou 5 × 10^k)
    const brut = (y1 - y0) / 4, p10 = 10 ** Math.floor(Math.log10(brut));
    const pas = [1, 2, 2.5, 5, 10].map(q => q * p10).find(q => q >= brut);
    const graduations = []; for (let v = Math.ceil(y0 / pas) * pas; v <= y1 + 1e-9; v += pas) graduations.push(v);
    const decG = pas >= 1 ? 0 : pas >= .1 && Number.isInteger(+(pas * 10).toFixed(6)) ? 1 : 2;
    const pasDate = Math.ceil(n / Math.max(2, Math.floor(L / 70)));
    let svg = `<svg viewBox="0 0 ${L} ${H}" style="height:${H}px">
      <g class="axe">${graduations.map(v => `<line x1="${g}" x2="${L - dr}" y1="${Y(v)}" y2="${Y(v)}"/><text x="${g - 8}" y="${Y(v) + 4}" text-anchor="end">${f(v, decG)}</text>`).join("")}
      ${pts.map((m, i) => i % pasDate && i !== n - 1 ? "" : `<text x="${X(i)}" y="${H - 8}" text-anchor="middle">${dC(m.date)}</text>`).join("")}</g>
      <line class="viseur" y1="${h}" y2="${H - bas}" x1="0" x2="0"/>`;
    S.forEach((s, k) => {
      const v = s.vals.map(val);
      let d = "", lever = true;
      v.forEach((z, i) => { if (z == null) { lever = true; return; } d += `${lever ? "M" : "L"}${X(i).toFixed(1)},${Y(z).toFixed(1)}`; lever = false; });
      const joues = s.vals.map((o, i) => [o, v[i]]).filter(([o, z]) => z != null && !(o && o.nj)).map(([, z]) => z);
      const m_ = joues.length ? joues.reduce((q, z) => q + z, 0) / joues.length : null;
      if (m_ != null && S.length === 1) svg += `<line class="moy-c" x1="${g}" x2="${L - dr}" y1="${Y(m_)}" y2="${Y(m_)}"/>
        <text class="moy-t" x="${g + 6}" y="${Y(m_) - 6}">moyenne ${f(m_, x.dec)}${x.unite}</text>`;
      svg += `<path class="serie ${s.pointille ? "pointille" : ""}" d="${d}" stroke="${s.coul}"/>`;
      svg += v.map((z, i) => z == null ? "" : (s.vals[i] && s.vals[i].nj)
        ? `<circle cx="${X(i)}" cy="${Y(z)}" r="4" fill="#0b0f19" stroke="${s.coul}" stroke-width="2"/>`
        : (s.vals[i] && s.vals[i].est) ? `<circle class="pt-est" cx="${X(i)}" cy="${Y(z)}" r="5" fill="#0b0f19" stroke="${s.coul}" stroke-width="2" stroke-dasharray="2.5 2"/><circle cx="${X(i)}" cy="${Y(z)}" r="1.8" fill="${s.coul}"/>`
        : (s.equipe && pts[i].equipe && pts[i].equipe.estimes && pts[i].equipe.estimes === pts[i].equipe.mesures)
          ? `<circle cx="${X(i)}" cy="${Y(z)}" r="5" fill="#0b0f19" stroke="${S.length === 1 ? CATS[pts[i].cat][1] : s.coul}" stroke-width="2" stroke-dasharray="2.5 2"/>`
        : `<circle cx="${X(i)}" cy="${Y(z)}" r="${s.equipe && S.length === 1 ? 5 : 4}" fill="${s.equipe && S.length === 1 ? CATS[pts[i].cat][1] : s.coul}" stroke="#0b0f19" stroke-width="2"/>`).join("");
    });
    zone.innerHTML = svg + "</svg>";
    if (anim) $$(".serie", zone).forEach(l => { const lg = l.getTotalLength(); if (!lg) return;
      if (!l.classList.contains("pointille")) { l.style.strokeDasharray = lg; l.style.strokeDashoffset = lg; l.getBoundingClientRect();
        l.style.transition = "stroke-dashoffset 1.2s cubic-bezier(.22,1,.36,1)"; l.style.strokeDashoffset = 0; } });
    // viseur + bulle
    const sv = $("svg", zone), vi = $(".viseur", zone);
    sv.onmousemove = e => {
      const r = sv.getBoundingClientRect(), px = (e.clientX - r.left) * L / r.width;
      const i = n === 1 ? 0 : Math.max(0, Math.min(n - 1, Math.round((px - g) / ((L - g - dr) / (n - 1)))));
      vi.setAttribute("x1", X(i)); vi.setAttribute("x2", X(i)); vi.style.opacity = 1;
      const m = pts[i];
      montrerBulle(`<b>${m.domicile ? "PSG – " + m.adversaire : m.adversaire + " – PSG"}</b> ${score(m)}<br><span class="bulle-doux">${dL(m.date)} · ${m.competition}</span>
        <table class="bulle-t">${S.map(s => { const o = s.vals[i];
          const t = o == null ? "–" : typeof o === "number" ? f(o, x.dec) + x.unite : o.nj ? o.nj : o.nd ? `pas de données <span class="bulle-doux">(${o.min}')</span>` : met === "min" ? `${o.v} min` : `${f(o.v, x.dec)}${x.unite} <span class="bulle-doux">(${o.min}'${o.est ? ", estimé" : ""})</span>`;
          const est = s.equipe && m.equipe && m.equipe.estimes ? ` <span class="bulle-doux">(${m.equipe.estimes === m.equipe.mesures ? "estimé" : `dont ${m.equipe.estimes} estimé${m.equipe.estimes > 1 ? "s" : ""}`})</span>` : "";
          return `<tr><td><i class="pastille" style="background:${s.coul}"></i>${s.nom}</td><td><b>${t}</b>${est}</td></tr>`; }).join("")}</table>`, e.clientX, e.clientY);
    };
    sv.onmouseleave = () => { vi.style.opacity = 0; cacherBulle(); };
  }
  function legendeCourbes(c) {
    const {series: S} = series();
    $("#p-legende", c).innerHTML = choisis.length
      ? S.map(s => `<span><i style="background:${s.coul}${s.pointille ? ";height:2px" : ""}"></i>${s.nom}${s.equipe ? " (moyenne des joueurs mesurés)" : ""}</span>`).join("")
        + `<span><i class="creux"></i>non joué (0)</span>` + (met !== "min" && S.some(s => s.vals.some(o => o && o.est)) ? `<span><i class="est"></i>estimé (pas de données Sofascore)</span>` : "")
      : [...new Set(dansPeriode().map(m => m.cat))].map(k => `<span><i class="rond" style="background:${CATS[k][1]}"></i>${CATS[k][0]}</span>`).join("")
        + `<span><i class="tiret"></i>moyenne de la période</span>` + (dansPeriode().some(m => m.equipe && m.equipe.estimes && m.equipe.estimes === m.equipe.mesures) ? `<span><i class="est"></i>estimé (pas de données Sofascore)</span>` : "");
    $("#p-courbe-titre", c).textContent = choisis.length || met === "min" ? `${MET[met].nom} par match` : `${MET[met].nom} de l'équipe par match`;
  }
  function puces(c) {
    // joueurs utilisés sur la période, par minutes jouées
    const mins = {};
    dansPeriode().forEach(m => m.joueurs.forEach(j => { if (j.min) mins[j.nom] = (mins[j.nom] || 0) + j.min; }));
    const noms = Object.keys(mins).sort((x, y) => mins[y] - mins[x]);
    choisis = choisis.filter(n => noms.includes(n));
    $("#p-puces", c).innerHTML = noms.map(nom => { const j = J.joueurs.find(x => x.nom === nom) || {court: nom, photo: null};
      const k = choisis.indexOf(nom);
      return `<button class="pj ${k >= 0 ? "on" : ""}" data-nom="${nom}" style="${k >= 0 ? `--c:${COUL_J[k]}` : ""}" title="${nom}">${av(j)}<span>${j.court}</span></button>`; }).join("");
    $("#p-puces", c).onclick = e => {
      const x = e.target.closest(".pj"); if (!x) return;
      const nom = x.dataset.nom, k = choisis.indexOf(nom);
      if (k >= 0) choisis.splice(k, 1); else if (choisis.length < 4) choisis.push(nom); else { x.classList.add("refus"); setTimeout(() => x.classList.remove("refus"), 500); return; }
      puces(c); legendeCourbes(c); trace($("#p-courbe", c));
    };
  }
  function agrandir(c) {
    const fond = document.createElement("div");
    fond.className = "loupe-fond";
    fond.innerHTML = `<div class="loupe verre"><div class="loupe-tete"><h3>${$("#p-courbe-titre", c).textContent}</h3>
      <span class="loupe-aide">${$("#p-resume").textContent}</span><button class="fermer" aria-label="Fermer">×</button></div>
      <div class="legende-courbe">${$("#p-legende", c).innerHTML}</div><div class="p-courbe"></div></div>`;
    document.body.appendChild(fond);
    requestAnimationFrame(() => fond.classList.add("ouvert"));
    setTimeout(() => trace($(".p-courbe", fond), {H: Math.min(innerHeight * .62, 480)}), 80);
    const fermer = () => { fond.classList.remove("ouvert"); cacherBulle(); setTimeout(() => fond.remove(), 300); removeEventListener("keydown", ech); };
    const ech = e => e.key === "Escape" && fermer();
    addEventListener("keydown", ech);
    $(".fermer", fond).onclick = fermer;
    fond.onclick = e => { if (e.target === fond) fermer(); };
  }

  /* ---------------- charge des joueurs ---------------- */
  function donneesCharge() {
    const p = dansPeriode(), ids = new Set(p.map(m => m.id));
    const d0 = p[0].date, d1 = p.at(-1).date;
    const possibles = J.matchs_psg.filter(m => ids.has(m.id)).reduce((s, m) => s + m.duree, 0);
    return J.joueurs.map(j => {
      const club = j.matchs.filter(m => ids.has(m.id));
      const tous = j.matchs.filter(m => m.min > 0 && (ids.has(m.id) || (!m.psg && tousCats() && m.date >= d0 && m.date <= d1)));   // club + sélection
      const sel = tous.filter(m => !m.psg).length;
      const mes = tous.filter(m => m.km != null);
      const dern = tous.at(-1);
      return {j, min: club.reduce((s, m) => s + m.min, 0), expo: possibles ? club.reduce((s, m) => s + m.min, 0) / possibles * 100 : 0,
        matchs: tous.length, sel, km: mes.length ? mes.reduce((s, m) => s + m.km, 0) : null,
        hi: mes.length ? mes.reduce((s, m) => s + (m.hi || 0), 0) : null,
        sp: mes.some(m => m.sp != null) ? mes.reduce((s, m) => s + (m.sp || 0), 0) : null,
        incomplet: mes.length < tous.length, estimes: mes.filter(m => m.est).length, dern};
    });
  }
  function chargeBloc(c) {
    const d = donneesCharge(), ut = d.filter(x => x.matchs > 0), non = d.filter(x => !x.matchs && x.j.ligne !== "Autres");
    const z = $("#p-barres", c);
    z.style.height = ut.length * HL_() + "px";
    z.innerHTML = ut.map(x => `<div class="bj" data-nom="${x.j.nom}">
      <div class="bj-qui">${av(x.j)}<span><b>${x.j.court}</b><small>${x.matchs} match${x.matchs > 1 ? "s" : ""}${x.sel ? ` dont ${x.sel} en sélection` : ""}</small></span></div>
      <div class="bj-piste"><span class="bj-barre zb"></span></div><div class="bj-val"><b></b><small></small></div></div>`).join("");
    z._d = ut;
    $$(".bj", z).forEach((el, n) => { const x = ut[n];
      el.onclick = () => { cacherBulle(); Joueur.preparer(x.j.nom); history.pushState(null, "", "#joueur-fiche"); allerA("joueur-fiche"); };
      el.onmousemove = e => montrerBulle(`<b>${x.j.nom}</b><br>${f(x.min)} min avec le PSG (${f(x.expo)} % du temps possible)<br>
        ${x.matchs} match${x.matchs > 1 ? "s" : ""} joué${x.matchs > 1 ? "s" : ""}${x.sel ? `, dont ${x.sel} en sélection` : ""}${x.estimes ? `<br><span class="bulle-doux">Dont ${x.estimes} match${x.estimes > 1 ? "s" : ""} aux données estimées</span>` : ""}${x.incomplet && x.km != null ? `<br><span class="bulle-doux">Certains matchs sans données</span>` : ""}`, e.clientX, e.clientY);
      el.onmouseleave = cacherBulle; });
    $("#p-non", c).innerHTML = non.length ? `<p class="ligne-titre">Pas utilisés sur la période <span>${non.length}</span></p><div class="banc">${non.map(x =>
      `<button class="chip discret" data-nom="${x.j.nom}">${av(x.j)}<b>${x.j.court}</b></button>`).join("")}</div>` : "";
    $$("#p-non .chip", c).forEach(x => x.onclick = () => { Joueur.preparer(x.dataset.nom); history.pushState(null, "", "#joueur-fiche"); allerA("joueur-fiche"); });
    dessinerCharge(c, true);
  }
  function dessinerCharge(c, premier = false) {
    const z = $("#p-barres", c), ut = z._d, x = CHARGE[charge], fin = M.matchs[b].date;
    const vmax = charge === "expo" ? 100 : Math.max(...ut.map(u => u[charge] || 0)) || 1;
    const ordre = [...ut].sort((p, q) => (q[charge] ?? -1) - (p[charge] ?? -1));
    $$(".bj", z).forEach((el, n) => { const u = ut[n], v = u[charge], r = ordre.indexOf(u);
      el.style.transform = `translateY(${r * HL_()}px)`; el.style.transitionDelay = premier ? `${r * 30}ms` : "0ms";
      $(".bj-barre", el).style.width = v == null ? 0 : `${v / vmax * 100}%`;
      $(".bj-val b", el).textContent = v == null ? "–" : f(v, x.dec) + x.u;
      const j_ = u.dern ? Math.round((new Date(fin) - new Date(u.dern.date)) / 864e5) : null;
      $(".bj-val small", el).textContent = charge === "expo" ? `${f(u.min)} min`
        : u.dern ? (j_ === 0 ? "a joué le dernier match" : `dernier match ${j_} j avant la fin`) : "";
    });
  }

  /* ---------------- page ---------------- */
  function rafraichir() {
    const c = $("#periode-contenu");
    c.classList.add("change");
    setTimeout(() => {
      tuiles($("#p-tuiles", c)); puces(c); legendeCourbes(c); trace($("#p-courbe", c)); chargeBloc(c);
      c.classList.remove("change");
    }, premierAffichage ? 0 : 200);
    premierAffichage = false;
  }
  let premierAffichage = true, construit = false;
  function segment(el, actif, rappel) {
    const maj = v => { $$("button", el).forEach(x => x.classList.toggle("on", x.dataset.p === v));
      const x = $(`button[data-p="${v}"]`, el);
      el.style.setProperty("--x", x.offsetLeft + "px"); el.style.setProperty("--w", x.offsetWidth + "px"); };
    el.onclick = e => { const x = e.target.closest("button"); if (!x) return; maj(x.dataset.p); rappel(x.dataset.p); };
    requestAnimationFrame(() => maj(actif));
  }
  async function afficher() {
    await charger();
    const root = $("#page-periode"), c = $("#periode-contenu");
    if (comps == null) comps = new Set(M.matchs.map(m => m.cat));
    if (a == null) appliquer("5");
    boutonsRaccourcis();
    if (!construit) {
      $("#p-raccourcis").onclick = e => { const x = e.target.closest("button"); if (!x) return; clicA = null; appliquer(x.dataset.k); majChoix(); rafraichir(); };
      const cats = [...new Set(M.matchs.map(m => m.cat))];
      $("#p-comps").innerHTML = cats.map(k => `<button class="on" data-c="${k}" style="--c:${CATS[k][1]}"><i></i>${CATS[k][0]}</button>`).join("");
      $("#p-comps").onclick = e => {
        const x = e.target.closest("button"); if (!x) return;
        const k = x.dataset.c;
        if (comps.has(k) && comps.size === 1) return;          // au moins une compétition
        comps.has(k) ? comps.delete(k) : comps.add(k);
        x.classList.toggle("on", comps.has(k));
        clicA = null; boutonsRaccourcis();
        if (raccourci && raccourcis().liste.some(([q]) => q === raccourci)) appliquer(raccourci);
        else if (!dansPeriode().length) appliquer("saison");
        majChoix(); rafraichir();
      };
      bandeau(root);
      $("#p-met").innerHTML = Object.entries(MET).map(([k, x]) => `<button data-p="${k}">${x.nom}</button>`).join("");
      $("#p-charge").innerHTML = Object.entries(CHARGE).map(([k, x]) => `<button data-p="${k}">${x.nom}</button>`).join("");
      $("#p-courbe").onclick = () => agrandir(c);
      construit = true;
    }
    segment($("#p-met"), met, k => { met = k; legendeCourbes(c); trace($("#p-courbe", c)); });
    segment($("#p-charge"), charge, k => { charge = k; dessinerCharge(c); });
    majChoix();
    premierAffichage = true;
    rafraichir();
  }
  return {afficher};
})();
