"""
Export des données pour le nouveau site (dossier site/data/).
Lancer depuis le dossier data_sofascore :  python export_site.py
(le bouton « Mettre à jour » du site le relancera automatiquement plus tard)
"""
import json
import os
import re
import unicodedata

import numpy as np
import pandas as pd

import outils_rapport as r
import outils_psg as psg
import visuels as v

SORTIE = os.path.join("site", "data")
PSG = "Paris Saint-Germain"
nfc = lambda x: unicodedata.normalize("NFC", str(x))


def photo(nom):
    """Portrait carré du joueur pour le site (photo_site/), découpé une fois dans la photo d'origine :
    le navigateur n'a plus à réduire une grande image, ce qui la garde nette sur les écrans 2K et Retina."""
    ch = v.photo_joueur(nom)
    if not ch:
        return None
    sortie = os.path.join("photo_site", os.path.basename(ch))
    if not os.path.exists(sortie) or os.path.getmtime(sortie) < os.path.getmtime(ch):
        from PIL import Image
        os.makedirs("photo_site", exist_ok=True)
        im = Image.open(ch).convert("RGBA")
        w, h = im.size
        c = int(w * 0.4)                                  # même cadrage que l'ancien zoom à 250 % (tête et épaules)
        x0, y0 = (w - c) // 2, int((h - c) * 0.06)
        im.crop((x0, y0, x0 + c, y0 + c)).save(sortie, optimize=True)
    return "/" + sortie.replace(os.sep, "/")


def logo(team_id):
    if pd.isna(team_id):
        return None
    ch = os.path.join(r.DOSSIER_LOGOS, f"{int(team_id)}.png")
    return "/" + ch.replace(os.sep, "/") if os.path.exists(ch) else None


def court(nom):
    return nom.split(" ", 1)[-1] if " " in nom else nom


def num(x, d=1):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), d)


def stats_equipe(base, event_id):
    """Totaux de l'équipe sur un match (joueurs mesurés seulement)."""
    m = base[(base["event_id"] == event_id) & (base["minutesPlayed"] > 0)]
    mes = m[m["kilometersCovered"].notna()]
    if not len(mes):
        return None
    est = int(mes["physique_estime"].astype(bool).sum()) if "physique_estime" in mes.columns else 0
    km = mes["kilometersCovered"].sum()
    hi = (mes["metersCoveredHighSpeedRunningKm"] + mes["metersCoveredSprintingKm"]).sum()
    top = mes.sort_values("kilometersCovered", ascending=False).head(3)
    return {"km": num(km), "hi_pct": num(hi / km * 100), "sprints": int(mes["numberOfSprints"].fillna(0).sum()),
            "mesures": int(len(mes)), "estimes": est, "joueurs": int(len(m)),
            "top": [{"nom": court(j), "photo": photo(j), "km": num(k, 2)}
                    for j, k in zip(top["joueur"], top["kilometersCovered"])]}


def main():
    os.makedirs(SORTIE, exist_ok=True)
    base = r.charger()
    base["joueur"] = base["joueur"].map(nfc)
    cal = r.charger_calendrier().sort_values("date")
    # données non mesurées : estimées (minutes × rythme habituel du joueur), signalées physique_estime
    bc = r.completer_physique(base)
    auj = pd.Timestamp.today().normalize()
    debut = pd.Timestamp(auj.year if auj.month >= 7 else auj.year - 1, 7, 1)
    officiel = ~cal["competition"].astype(str).str.contains("Friendly", case=False)
    saison = cal[cal["termine"] & officiel & (cal["date"] >= debut)].copy()

    # ---- matchs de la saison (pour les chiffres et la courbe) ----
    matchs = []
    for _, m in saison.iterrows():
        s = stats_equipe(bc, m["event_id"])
        res = "V" if m["score_psg"] > m["score_adv"] else "N" if m["score_psg"] == m["score_adv"] else "D"
        matchs.append({"date": f"{m['date']:%Y-%m-%d}", "adversaire": m["adversaire"], "logo": logo(m["adversaire_id"]),
                       "domicile": bool(m["domicile"]), "competition": str(m["competition"]).split(",")[0],
                       "score": f"{int(m['score_psg'])}-{int(m['score_adv'])}", "resultat": res,
                       "km": s["km"] if s else None, "hi_pct": s["hi_pct"] if s else None,
                       "sprints": s["sprints"] if s else None, "estimes": s["estimes"] if s else 0,
                       "mesures": s["mesures"] if s else 0})
    mesures = [x for x in matchs if x["km"]]
    dernier = saison.iloc[-1]
    s_der = stats_equipe(bc, dernier["event_id"])

    # ---- prochain match : indisponibles (communiqués du club) et fraîcheur ----
    a_venir = cal[~cal["termine"]]
    prochain = None
    if len(a_venir):
        p = a_venir.iloc[0]
        D = p["jour"]
        bl = psg.blessures_combinees()
        indispo = bl[(bl["debut"] <= D) & (bl["fin"].isna() | (bl["fin"] > D))]
        indispo = indispo.sort_values("source", key=lambda s: s != "PSG").drop_duplicates("joueur")
        postes = pd.read_csv("postes_joueurs.csv", sep=";")
        postes.columns = ["joueur", "postes"]
        gardiens = set(postes.loc[postes["postes"].astype(str).str.startswith("GB"), "joueur"].map(nfc))
        effectif = sorted(set(base[base["dans_effectif"]]["joueur"]))
        niveaux = {"frais": 0, "à gérer": 0, "à préserver": 0}
        notes = []
        for j in effectif:
            if j in gardiens or j in set(indispo["joueur"]):
                continue
            n = r.note_fraicheur(base, j, D, bl)
            if n.get("note") is None:
                continue
            niv = "frais" if n["note"] >= 80 else "à gérer" if n["note"] >= 65 else "à préserver"
            niveaux[niv] += 1
            notes.append({"nom": court(j), "photo": photo(j), "note": n["note"], "niveau": niv})
        prochain = {"date": f"{p['date']:%Y-%m-%dT%H:%M}", "adversaire": p["adversaire"],
                    "logo": logo(p["adversaire_id"]), "domicile": bool(p["domicile"]),
                    "competition": str(p["competition"]).split(",")[0],
                    "indisponibles": [{"nom": court(j), "photo": photo(j), "motif": str(b)}
                                      for j, b in zip(indispo["joueur"], indispo["blessure"])],
                    "fraicheur": niveaux, "a_surveiller": sorted(notes, key=lambda x: x["note"])[:4]}

    # ---- effectif : les plus utilisés de la saison (club, matchs officiels) ----
    club = base[base["event_id"].isin(saison["event_id"]) & (base["minutesPlayed"] > 0)]
    mins = club.groupby("joueur")["minutesPlayed"].sum().sort_values(ascending=False)
    effectif_top = [{"nom": court(j), "complet": j, "photo": photo(j), "minutes": int(m_),
                     "matchs": int((club["joueur"] == j).sum())} for j, m_ in mins.head(14).items()]

    data = {
        "maj": f"{pd.Timestamp.now():%Y-%m-%d %H:%M}",
        "saison": f"{debut.year}-{str(debut.year + 1)[2:]}",
        "psg_logo": logo(v.PSG_ID),
        "bilan": {"matchs": len(matchs), "V": sum(x["resultat"] == "V" for x in matchs),
                  "N": sum(x["resultat"] == "N" for x in matchs), "D": sum(x["resultat"] == "D" for x in matchs),
                  "km_total": num(sum(x["km"] for x in mesures), 0),
                  "km_match": num(np.mean([x["km"] for x in mesures])),
                  "hi_pct": num(np.mean([x["hi_pct"] for x in mesures])),
                  "sprints_match": num(np.mean([x["sprints"] for x in mesures]), 0),
                  "sprints_total": int(sum(x["sprints"] for x in mesures))},
        "dernier": {"date": f"{dernier['date']:%Y-%m-%d}", "adversaire": dernier["adversaire"],
                    "logo": logo(dernier["adversaire_id"]), "domicile": bool(dernier["domicile"]),
                    "competition": str(dernier["competition"]).split(",")[0],
                    "score_psg": int(dernier["score_psg"]), "score_adv": int(dernier["score_adv"]),
                    "stats": s_der},
        "prochain": prochain,
        "matchs": matchs,
        "effectif": effectif_top,
    }
    with open(os.path.join(SORTIE, "accueil.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    mt = export_matchs(base, saison)
    with open(os.path.join(SORTIE, "matchs.json"), "w", encoding="utf-8") as f:
        json.dump(mt, f, ensure_ascii=False, separators=(",", ":"))
    print(f"site/data/matchs.json écrit ({len(mt['matchs'])} matchs)")
    lb = export_labo(base, cal)
    with open(os.path.join(SORTIE, "labo.json"), "w", encoding="utf-8") as f:
        json.dump(lb, f, ensure_ascii=False, separators=(",", ":"))
    print(f"site/data/labo.json écrit ({len(lb['joueurs'])} joueurs)")
    tr = export_treves(base, bc, cal)
    with open(os.path.join(SORTIE, "treves.json"), "w", encoding="utf-8") as f:
        json.dump(tr, f, ensure_ascii=False, separators=(",", ":"))
    print(f"site/data/treves.json écrit ({len(tr['treves'])} trêves)")
    jo = export_joueurs(base, cal)
    with open(os.path.join(SORTIE, "joueurs.json"), "w", encoding="utf-8") as f:
        json.dump(jo, f, ensure_ascii=False, separators=(",", ":"))
    print(f"site/data/joueurs.json écrit ({len(jo['joueurs'])} joueurs)")
    print(f"site/data/accueil.json écrit ({len(matchs)} matchs, prochain : "
          f"{prochain['adversaire'] if prochain else '—'})")


# ---------------------------------------------------------------------------
# Rubrique Laboratoire : prochain match, composition, fraîcheur, état du groupe
# ---------------------------------------------------------------------------

def export_labo(base, cal):
    a_venir = cal[~cal["termine"]]
    if not len(a_venir):
        return {"prochain": None, "joueurs": []}
    p = a_venir.iloc[0]
    D = p["jour"]
    termines = cal[cal["termine"] & ~cal["competition"].astype(str).str.contains("Friendly", case=False)]
    dernier = termines.iloc[-1]
    bl = psg.blessures_combinees()
    # une absence se termine au premier match rejoué (club ou sélection), même si la source dit encore « blessé »
    joues = base[base["minutesPlayed"] > 0].groupby("joueur")["date"].apply(lambda s_: sorted(pd.to_datetime(s_).dt.normalize()))
    for i, x in bl.iterrows():
        apres = [t for t in joues.get(x["joueur"], []) if t > pd.Timestamp(x["debut"]).normalize()]
        if apres and (pd.isna(x["fin"]) or apres[0] < x["fin"]):
            bl.loc[i, "fin"] = apres[0]
    en_cours = bl[(bl["debut"] <= D) & (bl["fin"].isna() | (bl["fin"] > D))]
    en_cours = en_cours.sort_values("source", key=lambda s_: s_ != "PSG").drop_duplicates("joueur")
    postes = pd.read_csv("postes_joueurs.csv", sep=";")
    postes.columns = ["joueur", "postes"]
    postes["joueur"] = postes["joueur"].map(nfc)
    postes_de = {j: str(x).replace(",", " ").split() for j, x in zip(postes["joueur"], postes["postes"])}
    effectif = sorted(set(base.loc[base["dans_effectif"].astype(bool), "joueur"]))
    feuille = set(base.loc[base["event_id"] == dernier["event_id"], "joueur"])
    # titularisations sur les 10 derniers matchs officiels du PSG (compositions gardées en mémoire)
    derniers10 = termines.tail(10)
    ids_j = base.drop_duplicates("joueur").set_index("joueur")["joueur_id"]
    tit_compte = {j: 0 for j in effectif}
    n_compo = 0
    for eid in derniers10["event_id"]:
        t = r.titulaires(eid)
        if not t:
            continue
        n_compo += 1
        for j in effectif:
            if pd.notna(ids_j.get(j)) and t.get(int(ids_j[j])):
                tit_compte[j] += 1
    susp = r.suspendus(p, termines)                 # suspendus pour le prochain match (cartons rouges, liste Sofascore)
    joueurs = []
    for j in effectif:
        ps = postes_de.get(j, [])
        d = {"nom": j, "court": court(j), "photo": photo(j), "postes": ps,
             "ligne": LIGNES.get(ps[0], "Autres") if ps else "Autres", "gardien": bool(ps and ps[0] == "GB"),
             "titularisations": tit_compte[j], "sur": n_compo}
        ec = en_cours[en_cours["joueur"] == j]
        bl_j = bl
        if len(ec):
            x = ec.iloc[0]
            # gêne, repos ou travail individuel « par précaution » : incertain (orange) ; vraie blessure : blessé
            grav = "blesse" if x["source"] != "PSG" else gravite(str(x["blessure"]))
            d["etat"] = {"type": grav, "motif": motif_court(str(x["blessure"])), "detail": str(x["blessure"]),
                         "depuis": f"{x['debut']:%Y-%m-%d}", "source": x["source"]}
            if grav == "incertain":
                bl_j = bl.drop(ec.index)          # un incertain peut jouer : sa note se calcule normalement
        elif pd.notna(ids_j.get(j)) and int(ids_j[j]) in susp:
            motif, detail = susp[int(ids_j[j])]
            d["etat"] = {"type": "suspendu", "motif": motif, "detail": detail, "depuis": f"{dernier['jour']:%Y-%m-%d}", "source": "Sofascore"}
        else:
            d["etat"] = {"type": "dispo"} if j in feuille else {"type": "repos", "motif": f"Absent de la feuille contre {dernier['adversaire']}"}
            # absent du dernier match pour blessure ou précaution, sans avoir rejoué depuis : retour à confirmer
            avant = bl[(bl["joueur"] == j) & (bl["debut"] <= dernier["jour"]) & (bl["fin"].isna() | (bl["fin"] > dernier["jour"]))]
            rejoue = ((base["joueur"] == j) & (base["date"] > dernier["date"]) & (base["minutesPlayed"] > 0)).any()
            if len(avant) and j not in feuille and not rejoue:
                x = avant.iloc[0]
                d["etat"] = {"type": "incertain", "motif": f"Retour à confirmer ({motif_court(str(x['blessure'])).lower()})",
                             "detail": f"Absent contre {dernier['adversaire']} : {x['blessure']}", "depuis": f"{x['debut']:%Y-%m-%d}",
                             "source": x["source"]}
        if d["etat"]["type"] != "blesse" and not d["gardien"]:
            n = r.note_fraicheur(base, j, D, bl_j)
            if n.get("note") is not None:
                d["note"] = {"note": n["note"], "niveau": "frais" if n["note"] >= 80 else "à gérer" if n["note"] >= 65 else "à préserver",
                             "fatigue": n["p_fatigue"], "enchainement": n["p_enchainement"], "retour": n["p_retour"],
                             "retour_txt": n["retour"], "serie": n["serie_matchs"], "repos": n["repos_serie"],
                             "derniers": n["derniers"]}
        if not d["gardien"]:
            d["proj"] = r.donnees_projection(base, j, D, bl_j)       # pour la projection après le match
        joueurs.append(d)
    # minute habituelle du 1er, 2e… 5e changement du PSG cette saison (médiane), d'après les feuilles de match
    saison_m = termines[termines["date"] >= r.debut_saison(D)]
    rangs = [[] for _ in range(5)]
    for eid in saison_m["event_id"]:
        t = r.titulaires(eid)
        if not t:
            continue
        ent = base[(base["event_id"] == eid) & (base["minutesPlayed"] > 0)]
        ent = ent[ent["joueur_id"].map(lambda x: pd.notna(x) and t.get(int(x)) is False)]
        duree = max(90, base.loc[base["event_id"] == eid, "minutesPlayed"].max())
        for k, m in enumerate(sorted((duree - ent["minutesPlayed"]).clip(lower=1))[:5]):
            rangs[k].append(m)
    minutes_chgts = [int(round(float(np.median(x)))) if x else d for x, d in zip(rangs, [60, 65, 70, 75, 80])]
    # fenêtres de changements : minute habituelle de la 1re, 2e et 3e fenêtre (changements à la même minute = une fenêtre ;
    # la mi-temps ne compte pas), et nombre moyen de joueurs par fenêtre
    fen = [[] for _ in range(3)]
    for eid in saison_m["event_id"]:
        t = r.titulaires(eid)
        if not t:
            continue
        ent = base[(base["event_id"] == eid) & (base["minutesPlayed"] > 0)]
        ent = ent[ent["joueur_id"].map(lambda x: pd.notna(x) and t.get(int(x)) is False)]
        duree = max(90, base.loc[base["event_id"] == eid, "minutesPlayed"].max())
        groupes = []
        for m in sorted((duree - ent["minutesPlayed"]).clip(lower=1)):
            if m <= 46:
                continue
            if groupes and m - groupes[-1][-1] <= 1:
                groupes[-1].append(m)
            else:
                groupes.append([m])
        for k, g in enumerate(groupes[:3]):
            fen[k].append((g[0], len(g)))
    fenetres = [{"minute": int(np.median([x[0] for x in f])) if f else d, "joueurs": round(float(np.mean([x[1] for x in f])), 1) if f else 2}
                for f, d in zip(fen, [60, 70, 80])]
    # cadres : minutes en Ligue des champions, saison en cours (×1), précédente (×0,6), celle d'avant (×0,3)
    debut = r.debut_saison(D)
    ldc = base[base["competition"].astype(str).str.contains("Champions League") & ~base["competition"].astype(str).str.contains("Qualif")
               & (base["minutesPlayed"] > 0)].copy()
    ldc["poids"] = np.select([ldc["date"] >= debut, ldc["date"] >= debut - pd.DateOffset(years=1),
                              ldc["date"] >= debut - pd.DateOffset(years=2)], [1.0, 0.6, 0.3], 0)
    score_ldc = (ldc["minutesPlayed"] * ldc["poids"]).groupby(ldc["joueur"]).sum()
    for d_ in joueurs:
        d_["ldc"] = int(round(score_ldc.get(d_["nom"], 0)))
    # classement de Ligue 1 et prochain match important (Ligue des champions ou finale, après celui-ci)
    cl = r.classement_l1(cal)
    classement = None
    if cl is not None and len(cl):
        cl = cl.sort_values("rang")
        moi = cl[cl["equipe_id"] == v.PSG_ID] if "equipe_id" in cl.columns else cl[cl["equipe"].str.contains("Paris Saint")]
        if len(moi):
            m_ = moi.iloc[0]
            autre = cl.iloc[1] if int(m_["rang"]) == 1 else cl.iloc[0]
            classement = {"rang": int(m_["rang"]), "points": int(m_["points"]), "joues": int(m_["joues"]),
                          "ecart": int(m_["points"] - autre["points"]), "rival": str(autre["equipe"]), "maj": str(m_["maj"])}
    imp = None
    for k in range(1, len(a_venir)):
        x = a_venir.iloc[k]
        if re.search(r"champions league|super cup|intercontinental|club world cup|trophee des champions", str(x["competition"]), re.I):
            imp = {"date": f"{x['date']:%Y-%m-%dT%H:%M}", "jour": f"{x['jour']:%Y-%m-%d}", "adversaire": x["adversaire"],
                   "logo": logo(x["adversaire_id"]), "domicile": bool(x["domicile"]), "competition": str(x["competition"]).split(",")[0],
                   "entre": k - 1}
            break
    suiv = a_venir.iloc[1] if len(a_venir) > 1 else None
    return {"maj": f"{pd.Timestamp.now():%Y-%m-%d %H:%M}", "psg_logo": logo(v.PSG_ID),
            "minutes_chgts": minutes_chgts, "fenetres": fenetres, "classement": classement, "important": imp,
            "nf": {"demi_vie": r.NF_DEMI_VIE_J, "fenetre": r.NF_FENETRE_J, "ecart": r.NF_ECART_COURT_J,
                   "repos_serie": r.NF_REPOS_SERIE, "retour_duree": r.NF_RETOUR_DUREE_MIN,
                   "retour_semaines": r.NF_RETOUR_SEMAINES, "retour_minutes": r.NF_RETOUR_MINUTES,
                   "retour_grave_j": r.NF_RETOUR_GRAVE_J, "retour_minutes_grave": r.NF_RETOUR_MINUTES_GRAVE},
            "suivant": None if suiv is None else {"date": f"{suiv['date']:%Y-%m-%dT%H:%M}", "jour": f"{suiv['jour']:%Y-%m-%d}",
                         "adversaire": suiv["adversaire"], "logo": logo(suiv["adversaire_id"]), "domicile": bool(suiv["domicile"]),
                         "competition": str(suiv["competition"]).split(",")[0]},
            "prochain": {"jour": f"{D:%Y-%m-%d}", "stade": r.stade_match(p["event_id"]) or ("Parc des Princes" if p["domicile"] else None), "date": f"{p['date']:%Y-%m-%dT%H:%M}", "adversaire": p["adversaire"], "logo": logo(p["adversaire_id"]),
                         "domicile": bool(p["domicile"]), "competition": str(p["competition"]).split(",")[0],
                         "repos": int((D - dernier["date"].normalize()).days)},
            "dernier": {"adversaire": dernier["adversaire"], "date": f"{dernier['date']:%Y-%m-%d}"},
            "joueurs": joueurs}


# ---------------------------------------------------------------------------
# Rubrique Trêve internationale
# ---------------------------------------------------------------------------

GRAVE = r"lesion|rupture|entorse|fracture|opere|chirurg|ligament|dechirure|semaines|reeducation|protocole de soins|soins ces"
PRECAUTION = r"precaution|gene|menage|incertain|evalue|fatigue|recuperation|repos"


def gravite(texte):
    """« incertain » pour une gêne, du repos ou un travail individuel par précaution ; « blesse » sinon."""
    t = psg._sans_accents(texte).lower()
    if re.search(GRAVE, t):
        return "blesse"
    return "incertain" if re.search(PRECAUTION, t) else "blesse"


def motif_court(texte):
    """« Victime d'une lésion à la cuisse gauche… » -> « Lésion · cuisse gauche » (le texte complet reste au survol)."""
    import re
    if not texte:
        return None
    t = texte.lower()
    m = re.search(r"(cuisse|mollet|genou|cheville|ischio[- ]jambiers?|adducteurs?|pied|épaule|dos|hanche|aine|ménisque|tendon d.achille|quadriceps)"
                  r"(\s+(gauche|droite|droit))?", t)
    nature = ("Lésion" if "lésion" in t else "Entorse" if "entorse" in t else "Contusion" if "contusion" in t
              else "Rupture" if "rupture" in t else "Gêne" if "gêne" in t else "Blessure")
    if m:
        return f"{nature} · {m.group(0)}"
    return "En soins" if "soins" in t else texte[:40]


def _nation(joueur, t, hors):
    """Sa sélection : l'équipe présente dans tous ses matchs de la trêve (même règle que le visuel PNG)."""
    h = t[t["joueur"] == joueur]
    communes = None
    for _, l in h.iterrows():
        eq = {l["domicile"], l["exterieur"]}
        communes = eq if communes is None else communes & eq
    if communes and len(communes) == 1:
        return communes.pop()
    inter = hors[(hors["joueur"] == joueur) & hors["competition"].astype(str).str.contains(
        "Nations League|Qualification|International|U1\\d|U2\\d|Euro|World Cup|Africa Cup|Copa Am", case=False)]
    cand = pd.concat([inter["domicile"], inter["exterieur"]])
    if communes:
        cand = cand[cand.isin(communes)]
    return cand.mode().iloc[0] if len(cand) else (communes.pop() if communes else "")


def export_treves(base, bc, cal):
    """Trêves de la saison : chaque international du PSG, ses matchs, son retour et sa fraîcheur à la reprise."""
    debut_s = r.debut_saison(pd.Timestamp.today())
    bl = psg.blessures_combinees()
    effectif = sorted(set(base.loc[base["dans_effectif"].astype(bool), "joueur"]))
    sortie = []
    for tv in v.treves(cal):
        if tv["debut"] < debut_s:
            continue
        t, hors = v.matchs_treve(bc, tv)
        if t.empty:
            continue
        av_, ap = tv["avant"], tv["apres"]
        reprise = ap["jour"] if "jour" in ap.index else ap["date"].normalize()
        joueurs = []
        for j in t["joueur"].unique():
            nat = _nation(j, t, hors)
            mj = t[t["joueur"] == j]
            sel = t[(t["domicile"] == nat) | (t["exterieur"] == nat)][["event_id", "date", "domicile", "exterieur"]]
            morceaux = [sel, mj[["event_id", "date", "domicile", "exterieur"]]]
            if nat:   # matchs de sa sélection où il n'était pas sur la feuille (calendrier Sofascore, gardé en mémoire)
                connu = sel["event_id"].iloc[0] if len(sel) else mj["event_id"].iloc[0]
                res = r.matchs_selection(connu, nat, tv["debut"], tv["fin"])
                if res:
                    morceaux.append(pd.DataFrame(res))
            tous = pd.concat(morceaux).drop_duplicates("event_id").sort_values("date")
            matchs = []
            for _, x in tous.iterrows():
                l = mj[mj["event_id"] == x["event_id"]]
                adv = x["exterieur"] if x["domicile"] == nat else x["domicile"]
                d = {"date": f"{x['date']:%Y-%m-%d}", "adversaire": v.pays_fr(adv), "domicile": x["domicile"] == nat,
                     "feuille": bool(len(l)), "min": 0}
                if len(l):
                    l = l.iloc[0]
                    mn = float(l["minutesPlayed"]) if pd.notna(l["minutesPlayed"]) else 0
                    d["min"] = int(mn)
                    if mn > 0 and pd.notna(l["kilometersCovered"]):
                        d.update({"km": num(l["kilometersCovered"], 2),
                                  "hip": num(l["hi_km"] / l["kilometersCovered"] * 100, 1) if l["kilometersCovered"] else None,
                                  "est": bool(l.get("physique_estime", False))})
                matchs.append(d)
            mins = int(mj["minutesPlayed"].fillna(0).sum())
            retour = tous["date"].max().normalize() + pd.Timedelta(days=1)
            n = r.note_fraicheur(base, j, reprise, bl)
            fr = ({"note": n["note"], "niveau": "frais" if n["note"] >= 80 else "à gérer" if n["note"] >= 65 else "à préserver",
                   "fatigue": n["p_fatigue"], "enchainement": n["p_enchainement"], "retour": n["p_retour"], "retour_txt": n["retour"],
                   "serie": n["serie_matchs"], "repos": n["repos_serie"]}
                  if n.get("note") is not None else {"note": None, "raison": n.get("raison") or n.get("statut")})
            joueurs.append({"nom": j, "court": court(j), "photo": photo(j), "nation": v.pays_fr(nat), "matchs": matchs,
                            "minutes": mins, "expo": round(mins / (len(mj) * 90) * 100) if len(mj) else 0,
                            "km": num(mj["kilometersCovered"].sum(), 1) if mj["kilometersCovered"].notna().any() else None,
                            "retour": f"{retour:%Y-%m-%d}", "j_avant": int((reprise - retour).days), "fraicheur": fr})
        partis = {x["nom"] for x in joueurs}
        # restés au club : blessés pendant la trêve (communiqués du club + longues blessures) ou non appelés
        def motif(j):
            x = bl[(bl["joueur"] == j) & (bl["debut"] <= tv["fin"]) & (bl["fin"].isna() | (bl["fin"] >= tv["debut"]))]
            return str(x["blessure"].iloc[0]) if len(x) else None
        rest = [{"nom": j, "court": court(j), "photo": photo(j), "blessure": motif_court(motif(j)), "detail": motif(j)}
                for j in effectif if j not in partis]
        info = lambda m: {"date": f"{m['date']:%Y-%m-%d}", "adversaire": m["adversaire"], "logo": logo(m["adversaire_id"]),
                          "domicile": bool(m["domicile"]), "competition": str(m["competition"]).split(",")[0],
                          "score": f"{int(m['score_psg'])}-{int(m['score_adv'])}" if pd.notna(m.get("score_psg")) else None}
        sortie.append({"debut": f"{tv['debut']:%Y-%m-%d}", "fin": f"{tv['fin']:%Y-%m-%d}", "avant": info(av_), "apres": info(ap),
                       "reprise_jouee": bool(ap.get("termine", False)), "joueurs": joueurs, "restes": rest})
    return {"maj": f"{pd.Timestamp.now():%Y-%m-%d %H:%M}", "psg_logo": logo(v.PSG_ID), "treves": sortie}


# ---------------------------------------------------------------------------
# Rubrique Match
# ---------------------------------------------------------------------------

def export_matchs(base, saison):
    """Chaque match officiel de la saison : en-tête, totaux, et pour chaque joueur ses valeurs
    et sa fourchette habituelle (quartiles de ses 15 derniers matchs mesurés AVANT ce match)."""
    coefs = r.coefs_temps_de_jeu(base)
    # matchs joués sans données Sofascore : volumes estimés (minutes × son rythme habituel), signalés « estime »
    b = r.completer_physique(base)
    b["hi"] = b["metersCoveredHighSpeedRunningKm"] + b["metersCoveredSprintingKm"]
    estime = b["physique_estime"].astype(bool) if "physique_estime" in b.columns else pd.Series(False, index=b.index)
    b["mesure"] = b["kilometersCovered"].notna() & ~estime
    postes = pd.read_csv("postes_joueurs.csv", sep=";")
    postes.columns = ["joueur", "postes"]
    gardiens = set(postes.loc[postes["postes"].astype(str).str.startswith("GB"), "joueur"].map(nfc))
    hist = b[(b["minutesPlayed"] >= 20) & b["mesure"]]
    sortie = []
    for _, m in saison.iterrows():
        eid = m["event_id"]
        lignes = b[b["event_id"] == eid]
        if lignes.empty:
            continue
        tit = r.titulaires(eid) or {}
        joueurs = []
        for _, l in lignes.iterrows():
            mn = float(l["minutesPlayed"]) if pd.notna(l["minutesPlayed"]) else 0
            d = {"nom": l["joueur"], "court": court(l["joueur"]), "photo": photo(l["joueur"]), "min": int(mn),
                 # None : composition inconnue (Sofascore injoignable)
                 "titulaire": (bool(tit.get(int(l["joueur_id"]), False)) if pd.notna(l["joueur_id"]) else False) if tit else None,
                 "gardien": l["joueur"] in gardiens, "estime": bool(mn > 0 and pd.notna(l["kilometersCovered"]) and not l["mesure"])}
            if mn > 0 and pd.notna(l["kilometersCovered"]):
                fk = r.facteur_temps_de_jeu(mn, coefs["km"])
                fs = r.facteur_temps_de_jeu(mn, coefs["sprints"])
                sp = l["numberOfSprints"]
                d.update({"km": num(l["kilometersCovered"], 2), "hi": num(l["hi"], 3), "sp": int(sp) if pd.notna(sp) else None,
                          "km90": num(l["kilometersCovered"] / mn * 90 / fk, 2),
                          "sp90": num(sp / mn * 90 / fs, 1) if pd.notna(sp) else None,
                          "hip": num(l["hi"] / l["kilometersCovered"] * 100, 1) if l["kilometersCovered"] else None})
                # fourchette habituelle (pas pour les gardiens ni les valeurs estimées)
                if l["mesure"] and d["gardien"] is False:
                    h = hist[(hist["joueur_id"] == l["joueur_id"]) & (hist["date"] < l["date"]) & (hist["event_id"] != eid)]
                    h = r.matchs_reference(h, l["date"], 15, 5)
                    if len(h) >= 5:
                        hm = h["minutesPlayed"]
                        k90 = h["kilometersCovered"] / hm * 90 / r.facteur_temps_de_jeu(hm, coefs["km"])
                        s90 = h["numberOfSprints"] / hm * 90 / r.facteur_temps_de_jeu(hm, coefs["sprints"])
                        hp = h["hi"] / h["kilometersCovered"] * 100
                        qq = lambda s_: [s_.quantile(.25), s_.quantile(.75)]
                        d["ref"] = {"km90": [num(x, 2) for x in qq(k90)], "sp90": [num(x, 1) for x in qq(s90)],
                                    "hip": [num(x, 1) for x in qq(hp)],
                                    # en valeur brute : ramenée à ses minutes du jour
                                    "km": [num(x * mn / 90 * fk, 2) for x in qq(k90)],
                                    "sp": [num(x * mn / 90 * fs, 1) for x in qq(s90)]}
            joueurs.append(d)
        s = stats_equipe(b, eid)
        res = "V" if m["score_psg"] > m["score_adv"] else "N" if m["score_psg"] == m["score_adv"] else "D"
        sortie.append({"id": int(eid), "date": f"{m['date']:%Y-%m-%d}", "heure": f"{m['date']:%H:%M}",
                       "adversaire": m["adversaire"], "logo": logo(m["adversaire_id"]), "domicile": bool(m["domicile"]),
                       "competition": str(m["competition"]).split(",")[0], "cat": categorie(m["competition"]),
                       "score_psg": int(m["score_psg"]), "score_adv": int(m["score_adv"]), "resultat": res,
                       "stade": r.stade_match(eid), "duree": int(max(90, lignes["minutesPlayed"].max() or 90)),
                       "equipe": s, "joueurs": joueurs})
    return {"maj": f"{pd.Timestamp.now():%Y-%m-%d %H:%M}", "psg_logo": logo(v.PSG_ID), "matchs": sortie}


# ---------------------------------------------------------------------------
# Rubrique Joueur
# ---------------------------------------------------------------------------

def categorie(nom):
    """Même découpage que les filtres du tableau de bord."""
    n = str(nom).lower()
    if any(k in n for k in ["u17", "u18", "u19", "u20", "u21", "u23", "youth", "primavera", "olympic"]):
        return "selection"
    if "friendly" in n:
        return "amical"
    if any(k in n for k in ["nations league", "world cup", "euro", "africa cup", "copa am", "asian cup",
                            "gold cup"]) and "club world cup" not in n:
        return "selection"
    if n.startswith("ligue 1"):
        return "L1"
    if n.startswith("uefa champions league"):
        return "LDC"
    if n.startswith("coupe de france"):
        return "CDF"
    return "autres"


LIGNES = {"GB": "Gardiens", "DD": "Défenseurs", "DCD": "Défenseurs", "DCG": "Défenseurs", "DG": "Défenseurs",
          "MDC": "Milieux", "MRD": "Milieux", "MRG": "Milieux", "AD": "Attaquants", "BU": "Attaquants",
          "AG": "Attaquants"}


def q(serie):
    s = pd.Series(serie).dropna()
    return [num(s.quantile(.25), 2), num(s.quantile(.75), 2)] if len(s) >= 5 else None


def export_joueurs(base, cal):
    auj = pd.Timestamp.today().normalize()
    debut = r.debut_saison(auj)
    coefs = r.coefs_temps_de_jeu(base)
    bc = r.completer_physique(base)      # matchs non mesurés : valeurs estimées
    b = bc[~bc["competition"].astype(str).str.contains("Club Friendly", case=False)].copy()
    b["cat"] = b["competition"].map(categorie)
    b["hi"] = b["metersCoveredHighSpeedRunningKm"] + b["metersCoveredSprintingKm"]
    # durée réelle de chaque match (prolongations comprises)
    duree = b.groupby("event_id")["minutesPlayed"].max().clip(lower=90)

    postes = pd.read_csv("postes_joueurs.csv", sep=";")
    postes.columns = ["joueur", "postes"]
    postes["joueur"] = postes["joueur"].map(nfc)
    postes_de = {j: str(p).replace(",", " ").split() for j, p in zip(postes["joueur"], postes["postes"])}

    # état du moment : blessures (communiqués du club + longues blessures) et dernier match du PSG
    a_venir = cal[~cal["termine"]]
    D = a_venir.iloc[0]["jour"] if len(a_venir) else auj
    bl_all = psg.blessures_combinees()
    en_cours = bl_all[(bl_all["debut"] <= D) & (bl_all["fin"].isna() | (bl_all["fin"] > D))]
    en_cours = en_cours.sort_values("source", key=lambda s: s != "PSG").drop_duplicates("joueur")
    dernier_psg = cal[cal["termine"]].iloc[-1]
    feuille = b[b["event_id"] == dernier_psg["event_id"]]
    tm = r._blessures_reelles(pd.read_csv("blessures_transfermarkt.csv", sep=";")) \
        if os.path.exists("blessures_transfermarkt.csv") else pd.DataFrame(columns=["joueur", "blessure", "debut", "fin"])

    psg_saison = cal[cal["termine"] & (cal["date"] >= debut)
                     & ~cal["competition"].astype(str).str.contains("Friendly", case=False)]
    matchs_psg = [{"id": int(m["event_id"]), "date": f"{m['date']:%Y-%m-%d}", "adversaire": m["adversaire"],
                   "domicile": bool(m["domicile"]), "cat": categorie(m["competition"]),
                   "score": f"{int(m['score_psg'])}-{int(m['score_adv'])}",
                   "duree": int(duree.get(m["event_id"], 90))} for _, m in psg_saison.iterrows()]

    joueurs = []
    for nom in sorted(set(b.loc[b["dans_effectif"].astype(bool), "joueur"])):
        h = b[b["joueur"] == nom].sort_values("date")
        hs = h[h["date"] >= debut]
        lignes = []
        for _, x in hs.iterrows():
            mn = float(x["minutesPlayed"]) if pd.notna(x["minutesPlayed"]) else 0
            mes = mn > 0 and pd.notna(x["kilometersCovered"])
            fk = r.facteur_temps_de_jeu(mn, coefs["km"]) if mn else 1
            fs = r.facteur_temps_de_jeu(mn, coefs["sprints"]) if mn else 1
            psg_m = bool(x.get("match_psg", False))
            adv = (x["exterieur"] if x["domicile"] == PSG else x["domicile"]) if psg_m else f"{x['domicile']} – {x['exterieur']}"
            lignes.append({"id": int(x["event_id"]), "date": f"{x['date']:%Y-%m-%d}", "cat": x["cat"],
                           "adversaire": adv, "psg": psg_m, "min": int(mn), "duree": int(duree.get(x["event_id"], 90)),
                           "km": num(x["kilometersCovered"], 2) if mes else None,
                           "hi": num(x["hi"], 3) if mes else None,
                           "sp": int(x["numberOfSprints"]) if mes and pd.notna(x["numberOfSprints"]) else None,
                           "km90": num(x["kilometersCovered"] / mn * 90 / fk, 2) if mes else None,
                           "sp90": num(x["numberOfSprints"] / mn * 90 / fs, 1) if mes and pd.notna(x["numberOfSprints"]) else None,
                           "hip": num(x["hi"] / x["kilometersCovered"] * 100, 1) if mes and x["kilometersCovered"] else None,
                           "est": bool(mes and x["physique_estime"])})
        # habitudes : ses matchs de référence (mesurés, au moins 20 min)
        # habitudes : uniquement ses matchs réellement mesurés
        mesures = h[(h["minutesPlayed"] >= 20) & h["kilometersCovered"].notna() & ~h["physique_estime"].astype(bool)].copy()
        ref = r.matchs_reference(mesures, auj) if len(mesures) else mesures
        if len(ref):
            mn = ref["minutesPlayed"]
            km90 = ref["kilometersCovered"] / mn * 90 / r.facteur_temps_de_jeu(mn, coefs["km"])
            sp90 = ref["numberOfSprints"] / mn * 90 / r.facteur_temps_de_jeu(mn, coefs["sprints"])
            hip = ref["hi"] / ref["kilometersCovered"] * 100
        else:
            km90 = sp90 = hip = mn = []
        p = postes_de.get(nom, [])
        # état
        ec = en_cours[en_cours["joueur"] == nom]
        if len(ec):
            etat = {"type": "blesse", "texte": str(ec["blessure"].iloc[0])}
        else:
            # absent de la feuille du dernier match sans être blessé : laissé au repos ou non retenu
            absent = not (feuille["joueur"] == nom).any()
            if absent:
                etat = {"type": "repos", "texte": f"Non convoqué contre {dernier_psg['adversaire']}"}
            else:
                etat = {"type": "dispo", "texte": "Disponible"}
            if p and p[0] != "GB":
                n_ = r.note_fraicheur(base, nom, D, bl_all)
                if n_.get("note") is not None:
                    etat["note"] = n_["note"]
                    etat["niveau"] = "frais" if n_["note"] >= 80 else "à gérer" if n_["note"] >= 65 else "à préserver"
        # blessures depuis juillet 2023 (Transfermarkt) + épisode en cours d'après le club
        bj = tm[(tm["joueur"].map(nfc) == nom) & (tm["debut"] >= "2023-07-01")].sort_values("debut", ascending=False)
        blessures = [{"debut": f"{x['debut']:%Y-%m-%d}", "fin": f"{x['fin']:%Y-%m-%d}" if pd.notna(x["fin"]) else None,
                      "blessure": x["blessure"], "jours": int(x["jours"]) if pd.notna(x.get("jours")) else None,
                      "matchs": int(x["matchs_manques"]) if pd.notna(x.get("matchs_manques")) else None}
                     for _, x in bj.iterrows()]
        jid = h["joueur_id"].dropna()
        naiss = r.date_naissance(jid.iloc[-1]) if len(jid) else None
        joueurs.append({
            "nom": nom, "court": court(nom), "photo": photo(nom), "postes": p,
            "ligne": LIGNES.get(p[0], "Autres") if p else "Autres",
            "age": int((auj - naiss).days // 365.25) if naiss is not None else None,
            "etat": etat, "matchs": lignes, "blessures": blessures,
            "ref": {"km90": q(km90), "sp90": q(sp90), "hip": q(hip), "min": q(mn)}})
    return {"maj": f"{pd.Timestamp.now():%Y-%m-%d %H:%M}", "saison": f"{debut.year}-{str(debut.year + 1)[2:]}",
            "matchs_psg": matchs_psg, "joueurs": joueurs}


if __name__ == "__main__":
    main()
