"""
Rapports d'avant-match pour la base PSG.

Deux modes :
  - rapport_treve : bilan des matchs joués pendant une trêve internationale
  - rapport_club  : dernier match + volume sur une période choisie

Ce fichier doit être dans le même dossier que outils_sofascore.py et psg_base_matchs.csv.
Il ne modifie jamais la base, sauf via mettre_a_jour().
"""

import shutil
from datetime import date, timedelta

import numpy as np
import pandas as pd

import outils_sofascore as o

PSG = "Paris Saint-Germain"
cache_lieux = {}


# ---------------------------------------------------------------------------
# Mise à jour et chargement
# ---------------------------------------------------------------------------

def mettre_a_jour():
    """Même chose que la cellule 3 de mise_a_jour.ipynb."""
    # Le tableau de bord garde les modules en mémoire entre deux clics : sans ce vidage, les compositions
    # lues lors d'une mise à jour précédente (avant que Sofascore ajoute les données physiques) seraient réutilisées.
    o.cache_lineups.clear()
    o.cache_incidents.clear()
    shutil.copy(o.FICHIER_BASE, o.FICHIER_BACKUP)
    base = pd.read_csv(o.FICHIER_BASE, parse_dates=["date"])
    print("Base actuelle :", len(base), "lignes")

    limite = pd.Timestamp(date.today() - timedelta(days=5))
    base = base[base["date"] < limite]
    deja = set(zip(base["joueur_id"], base["event_id"]))

    joueurs = o.effectif()
    nouveaux = [pid for pid in joueurs if pid not in set(base["joueur_id"])]
    print("Nouveaux joueurs :", [joueurs[p] for p in nouveaux])

    ajouts = []
    for pid, nom in joueurs.items():
        df_j = o.historique_joueur(pid, nom) if pid in nouveaux else o.historique_joueur(pid, nom, pages_max=1)
        if not df_j.empty:
            df_j = df_j[[(pid, e) not in deja for e in df_j["event_id"]]]
            ajouts.append(df_j)

    if ajouts:
        base = pd.concat([base] + ajouts, ignore_index=True)
    base["date"] = pd.to_datetime(base["date"])
    base["dans_effectif"] = base["joueur_id"].isin(joueurs)
    base = base.drop_duplicates(["joueur_id", "event_id"]).sort_values(["joueur", "date"])
    o.enregistrer(base)
    print("Ajouts :", sum(len(a) for a in ajouts), "lignes. Base :", len(base), "lignes.")


def charger():
    base = pd.read_csv(o.FICHIER_BASE, parse_dates=["date"])
    base["hi_km"] = base["metersCoveredHighSpeedRunningKm"] + base["metersCoveredSprintingKm"]
    base["affiche"] = base["domicile"] + " - " + base["exterieur"]
    # Matchs de l'équipe première uniquement (pas les U19 / U16 « Paris Saint-Germain U19 »)
    base["match_psg"] = (base["domicile"] == PSG) | (base["exterieur"] == PSG)
    # Effectif : liste Sofascore + joueurs ayant joué un match officiel avec l'équipe première cette saison
    # (certains jeunes qui jouent avec les pros ne figurent pas dans la liste Sofascore)
    aujourd_hui = pd.Timestamp.today()
    debut_saison = pd.Timestamp(aujourd_hui.year if aujourd_hui.month >= 7 else aujourd_hui.year - 1, 7, 1)
    officiel = ~base["competition"].str.contains("Friendly", case=False, na=False)
    pros = base.loc[base["match_psg"] & officiel & (base["date"] >= debut_saison)
                    & (base["minutesPlayed"] > 0), "joueur_id"].unique()
    base["dans_effectif"] = base["dans_effectif"].astype(bool) | base["joueur_id"].isin(pros)
    return base


# ---------------------------------------------------------------------------
# Correction du « par 90 min » selon le temps de jeu
# ---------------------------------------------------------------------------
# Un joueur qui entre 20 min court plus PAR MINUTE qu'un titulaire (il est frais) :
# sur les données du PSG, environ +30 % sous 15 min et +15 % entre 15 et 30 min.
# On mesure ce coefficient par tranche de minutes (chaque match comparé au rythme
# habituel du même joueur quand il joue au moins 75 min), puis on divise le km/90
# (et les sprints/90) par ce coefficient avant de le comparer à ses standards.

TRANCHES_MIN = [15, 30, 45, 60]     # tranches : <15, 15-30, 30-45, 45-60, 60 et plus (coefficient 1)
MINI_TRANCHE = 20                   # en dessous de 20 matchs dans une tranche : pas de correction


def coefs_temps_de_jeu(base):
    """{'km': [c1..c5], 'sprints': [c1..c5]} recalculés sur toute la base à chaque chargement."""
    d = base[base["match_psg"] & base["kilometersCovered"].notna() & (base["minutesPlayed"] > 0)]
    if "physique_estime" in d.columns:
        d = d[~d["physique_estime"].astype(bool)]
    tranche = np.digitize(d["minutesPlayed"], TRANCHES_MIN)
    coefs = {}
    for nom, col in [("km", "kilometersCovered"), ("sprints", "numberOfSprints")]:
        p90 = d[col] / d["minutesPlayed"] * 90
        habituel = p90[d["minutesPlayed"] >= 75].groupby(d["joueur_id"]).median()
        ratio = p90 / d["joueur_id"].map(habituel)
        c = []
        for t in range(len(TRANCHES_MIN) + 1):
            r_t = ratio[(tranche == t) & ratio.notna() & np.isfinite(ratio)]
            # jamais en dessous de 1 : on ne corrige que l'effet « entrée courte », pas le bruit
            c.append(max(1.0, float(r_t.median())) if t < len(TRANCHES_MIN) and len(r_t) >= MINI_TRANCHE else 1.0)
        coefs[nom] = c
    return coefs


def facteur_temps_de_jeu(minutes, coefs):
    """Coefficient à appliquer pour un temps de jeu (nombre ou colonne)."""
    t = np.digitize(np.asarray(minutes, dtype=float), TRANCHES_MIN)
    f = np.asarray(coefs)[t]
    return f if np.ndim(f) else float(f)


# ---------------------------------------------------------------------------
# Lieu d'un match (une requête Sofascore par match, mise en mémoire)
# ---------------------------------------------------------------------------

def lieu_match(event_id):
    if event_id in cache_lieux:
        return cache_lieux[event_id]
    lieu = None
    try:
        ev = o.get(f"/event/{int(event_id)}").get("event", {})
        venue = ev.get("venue") or {}
        stade = (venue.get("stadium") or {}).get("name") or venue.get("name")
        ville = (venue.get("city") or {}).get("name")
        pays = (venue.get("country") or {}).get("name")
        morceaux = [m for m in [stade, ville] if m]
        lieu = ", ".join(morceaux) + (f" ({pays})" if pays else "") if morceaux or pays else None
    except Exception as e:
        print("  Lieu indisponible pour", event_id, ":", e)
    cache_lieux[event_id] = lieu
    return lieu


# ---------------------------------------------------------------------------
# Outils communs
# ---------------------------------------------------------------------------

def _effectif_avant(base, match):
    return base[base["dans_effectif"] & (base["date"] < match)]


def _dernier_match(avant, match, avec_lieu):
    """Dernier match JOUÉ (minutes > 0) de chaque joueur, toutes compétitions."""
    joues = avant[avant["minutesPlayed"] > 0].sort_values("date")
    der = joues.groupby("joueur").tail(1).set_index("joueur")
    out = pd.DataFrame({
        "dernier_match_date": der["date"].dt.date,
        "dernier_match": der["affiche"],
        "dernier_match_compet": der["competition"],
        "jours_depuis_dernier_match": (match - der["date"]).dt.days,
        "dernier_match_minutes": der["minutesPlayed"],
        "dernier_match_km": der["kilometersCovered"],
        "dernier_match_hi_km": der["hi_km"],
        "dernier_match_sprints": der["numberOfSprints"],
        "dernier_match_vmax": der["topSpeed"],
    })
    if avec_lieu:
        print("Récupération du lieu des derniers matchs…")
        out["dernier_match_lieu"] = [lieu_match(e) for e in der["event_id"]]
    return out


def _volume(df):
    """Volume cumulé (le physique ne compte que les matchs où il est mesuré)."""
    g = df.groupby("joueur")
    return pd.DataFrame({
        "matchs_feuille": g["event_id"].count(),
        "matchs_joues": g["minutesPlayed"].apply(lambda m: (m > 0).sum()),
        "minutes": g["minutesPlayed"].sum(),
        "km": g["kilometersCovered"].sum(min_count=1),
        "hi_km": g["hi_km"].sum(min_count=1),
        "sprints": g["numberOfSprints"].sum(min_count=1),
        "vmax": g["topSpeed"].max(),
        "matchs_avec_physique": g["kilometersCovered"].count(),
    })


# ---------------------------------------------------------------------------
# Rapports
# ---------------------------------------------------------------------------

def rapport_treve(base, match, avec_lieu=True):
    """Bilan de la trêve : du lendemain du dernier match du PSG jusqu'à la veille du match."""
    match = pd.Timestamp(match)
    avant = _effectif_avant(base, match)
    debut = base.loc[base["match_psg"] & (base["date"] < match), "date"].max() + pd.Timedelta(days=1)
    print("Trêve du", debut.date(), "au", (match - pd.Timedelta(days=1)).date())

    treve = avant[(avant["date"] >= debut) & ~avant["match_psg"]]
    vol = _volume(treve)
    # Temps de jeu maximal possible = 90 min x matchs où le joueur était sur la feuille
    vol["minutes_max"] = vol["matchs_feuille"] * 90
    vol["pct_temps_jeu"] = (vol["minutes"] / vol["minutes_max"] * 100).round(0)

    rapport = pd.DataFrame(index=sorted(avant["joueur"].unique())).join(vol)
    rapport[["matchs_feuille", "matchs_joues", "minutes"]] = rapport[["matchs_feuille", "matchs_joues", "minutes"]].fillna(0)
    rapport["statut"] = np.where(rapport["matchs_feuille"] > 0, "en sélection", "resté au club")
    rapport = rapport.join(_dernier_match(avant, match, avec_lieu))

    colonnes = ["statut", "matchs_feuille", "matchs_joues", "minutes", "minutes_max", "pct_temps_jeu",
                "km", "hi_km", "sprints", "vmax", "matchs_avec_physique",
                "dernier_match_date", "jours_depuis_dernier_match", "dernier_match",
                "dernier_match_compet", "dernier_match_lieu"]
    colonnes = [c for c in colonnes if c in rapport.columns]
    rapport = rapport[colonnes].sort_values(["minutes", "jours_depuis_dernier_match"], ascending=[False, True])
    rapport.index.name = "joueur"
    return rapport.round(2), treve


def rapport_club(base, match, periode_jours=14, avec_lieu=False):
    """Dernier match + volume sur les `periode_jours` jours avant le match."""
    match = pd.Timestamp(match)
    avant = _effectif_avant(base, match)
    debut = match - pd.Timedelta(days=periode_jours)
    print(f"Période : du {debut.date()} au {(match - pd.Timedelta(days=1)).date()} ({periode_jours} jours)")

    periode = avant[avant["date"] >= debut]
    vol = _volume(periode).add_prefix("periode_")
    # Temps de jeu maximal possible = 90 min x (matchs du PSG sur la période
    #                                  + matchs de sélection où le joueur était sur la feuille)
    nb_matchs_psg = base.loc[base["match_psg"] & (base["date"] >= debut) & (base["date"] < match), "event_id"].nunique()
    print("Matchs du PSG sur la période :", nb_matchs_psg)
    autres = periode[~periode["match_psg"]].groupby("joueur")["event_id"].count()
    vol["periode_minutes_max"] = (nb_matchs_psg + autres.reindex(vol.index).fillna(0)) * 90
    vol["periode_pct_temps_jeu"] = np.where(vol["periode_minutes_max"] > 0,
                                            (vol["periode_minutes"] / vol["periode_minutes_max"] * 100).round(0), np.nan)
    vol["periode_km_par_90"] = np.where(vol["periode_minutes"] > 0,
                                        vol["periode_km"] / vol["periode_minutes"] * 90, np.nan)

    rapport = pd.DataFrame(index=sorted(avant["joueur"].unique()))
    rapport = rapport.join(_dernier_match(avant, match, avec_lieu)).join(vol)
    rapport["periode_minutes"] = rapport["periode_minutes"].fillna(0)
    rapport = rapport.sort_values("periode_minutes", ascending=False)
    rapport.index.name = "joueur"
    return rapport.round(2), periode


# ---------------------------------------------------------------------------
# Estimation des données physiques manquantes
# ---------------------------------------------------------------------------

COLONNES_VOLUME = ["kilometersCovered", "metersCoveredRunningKm", "metersCoveredHighSpeedRunningKm",
                   "metersCoveredSprintingKm", "numberOfSprints"]


def completer_physique(base, n_matchs=10, seuil_long=60, min_matchs=3):
    """
    Estime les volumes physiques des matchs joués sans données Sofascore :
      minutes jouées x rythme par minute du joueur sur ses `n_matchs` derniers matchs mesurés
      (avant le match si possible), en séparant temps de jeu longs (>= seuil_long min) et courts.
    La vitesse max n'est pas estimée. La colonne `physique_estime` vaut True pour les lignes estimées.
    """
    b = base.copy()
    b["physique_estime"] = False
    for pid, g in b.groupby("joueur_id"):
        g = g.sort_values("date")
        mesures = g[(g["minutesPlayed"] > 0) & g["kilometersCovered"].notna()]
        if len(mesures) < min_matchs:
            continue
        a_estimer = g[(g["minutesPlayed"] > 0) & g["kilometersCovered"].isna()]
        for idx, row in a_estimer.iterrows():
            long_ = row["minutesPlayed"] >= seuil_long
            meme_type = mesures[(mesures["minutesPlayed"] >= seuil_long) == long_]
            ref = meme_type if len(meme_type) >= min_matchs else mesures
            avant = ref[ref["date"] < row["date"]]
            ref = avant.tail(n_matchs) if len(avant) >= min_matchs else ref.head(n_matchs)
            minutes_ref = ref["minutesPlayed"].sum()
            for col in COLONNES_VOLUME:
                b.loc[idx, col] = row["minutesPlayed"] * ref[col].sum() / minutes_ref
            b.loc[idx, "physique_estime"] = True
    b["hi_km"] = b["metersCoveredHighSpeedRunningKm"] + b["metersCoveredSprintingKm"]
    return b


# ---------------------------------------------------------------------------
# Calendrier du PSG (matchs passés et à venir) + logos des adversaires
# ---------------------------------------------------------------------------

import os
import time as _time
from datetime import datetime as _dt

FICHIER_CALENDRIER = "calendrier_psg.csv"
DOSSIER_LOGOS = "logos"


def _ligne_event(ev):
    dom = ev["homeTeam"]["id"] == o.PSG_ID
    adv = ev["awayTeam"] if dom else ev["homeTeam"]
    hs = (ev.get("homeScore") or {}).get("current")
    as_ = (ev.get("awayScore") or {}).get("current")
    return {
        "event_id": ev["id"],
        "date": _dt.fromtimestamp(ev["startTimestamp"]),
        "adversaire": adv.get("shortName") or adv["name"],
        "adversaire_id": adv["id"],
        "domicile": dom,
        "competition": ev["tournament"]["name"],
        "statut": (ev.get("status") or {}).get("type"),
        "score_psg": hs if dom else as_,
        "score_adv": as_ if dom else hs,
    }


def telecharger_logos(ids):
    """Télécharge une fois pour toutes le logo de chaque équipe dans le dossier logos/."""
    os.makedirs(DOSSIER_LOGOS, exist_ok=True)
    sources = ["https://www.sofascore.com/api/v1/team/{}/image",
               "https://img.sofascore.com/api/v1/team/{}/image",
               "https://api.sofascore.app/api/v1/team/{}/image"]
    for tid in ids:
        fichier = os.path.join(DOSSIER_LOGOS, f"{int(tid)}.png")
        if os.path.exists(fichier):
            continue
        for src in sources:
            try:
                rep = o.requests.get(src.format(int(tid)), headers=o.HEADERS, impersonate="chrome", timeout=15)
                if rep.status_code == 200 and rep.content:
                    with open(fichier, "wb") as f:
                        f.write(rep.content)
                    break
            except Exception:
                pass
        _time.sleep(0.5)


def maj_calendrier(depuis=o.DATE_DEBUT):
    """Récupère tous les matchs du PSG depuis `depuis` + les prochains matchs, et les logos."""
    lignes = []
    for page in range(20):
        try:
            data = o.get(f"/team/{o.PSG_ID}/events/last/{page}")
        except Exception as e:
            print("Calendrier (passé) :", e)
            break
        evs = data.get("events", [])
        lignes += [_ligne_event(e) for e in evs]
        if not evs or not data.get("hasNextPage") or \
                min(_dt.fromtimestamp(e["startTimestamp"]).date() for e in evs) < depuis:
            break
    for page in range(2):
        try:
            data = o.get(f"/team/{o.PSG_ID}/events/next/{page}")
        except Exception as e:
            print("Calendrier (à venir) :", e)
            break
        lignes += [_ligne_event(e) for e in data.get("events", [])]
        if not data.get("hasNextPage"):
            break
    cal = pd.DataFrame(lignes).drop_duplicates("event_id")
    cal = cal[(cal["date"].dt.date >= depuis) & ~cal["statut"].isin(["canceled", "postponed"])].sort_values("date")
    cal.to_csv(FICHIER_CALENDRIER, index=False)
    print("Calendrier :", len(cal), "matchs. Téléchargement des logos…")
    telecharger_logos(list(cal["adversaire_id"].unique()) + [o.PSG_ID])
    return cal


def charger_calendrier():
    cal = pd.read_csv(FICHIER_CALENDRIER, parse_dates=["date"])
    cal["jour"] = cal["date"].dt.normalize()
    cal["termine"] = cal["statut"] == "finished"
    return cal.sort_values("date").reset_index(drop=True)


# ---------------------------------------------------------------------------
# Postes joués match par match (position moyenne + ligne de la composition)
# ---------------------------------------------------------------------------

FICHIER_POSTES = "postes_matchs.csv"
# Si les latéraux sortent inversés (ex. Hakimi classé latéral gauche), passer à True
INVERSER_COTES = False

POSTES = {  # code : (libellé, x, y) sur un terrain 105 x 68, équipe attaquant vers la droite
    "GB": ("Gardien", 6, 34),
    "DG": ("Latéral gauche", 24, 58), "DC": ("Défenseur central", 22, 34), "DD": ("Latéral droit", 24, 10),
    "MDC": ("Milieu défensif", 38, 34),
    "MG": ("Milieu gauche", 54, 58), "MC": ("Milieu central", 52, 34), "MD": ("Milieu droit", 54, 10),
    "MOC": ("Milieu offensif", 66, 34),
    "AG": ("Ailier gauche", 80, 58), "BU": ("Avant-centre", 88, 34), "AD": ("Ailier droit", 80, 10),
}


def _cote(y, gauche, droite):
    gauche_haut = (y > 50) != INVERSER_COTES
    return gauche if gauche_haut else droite


def _postes_equipe(joueurs):
    """joueurs : liste de dicts {pid, ligne, titulaire, x, y} d'une équipe -> {pid: poste}."""
    # Remet l'équipe dans le sens d'attaque vers x = 100 (gardien côté x = 0)
    gb = [j for j in joueurs if j["ligne"] == "G" and j["x"] is not None]
    if gb and gb[0]["x"] > 50:
        for j in joueurs:
            if j["x"] is not None:
                j["x"], j["y"] = 100 - j["x"], 100 - j["y"]
    postes = {}
    defs = sorted([j for j in joueurs if j["ligne"] == "D" and j["titulaire"] and j["x"] is not None],
                  key=lambda j: j["y"])
    milieux_axe = [j for j in joueurs if j["ligne"] == "M" and j["x"] is not None and abs(j["y"] - 50) <= 22]
    moy_mil = np.mean([j["x"] for j in milieux_axe]) if milieux_axe else None
    for j in joueurs:
        if j["ligne"] == "G":
            postes[j["pid"]] = "GB"
            continue
        if j["x"] is None:
            continue
        dy = abs(j["y"] - 50)
        if j["ligne"] == "D":
            if j["titulaire"] and len(defs) >= 4:
                lateral = j["pid"] in (defs[0]["pid"], defs[-1]["pid"])
            else:
                lateral = dy > 26
            postes[j["pid"]] = _cote(j["y"], "DG", "DD") if lateral else "DC"
        elif j["ligne"] == "M":
            if dy > 22:
                postes[j["pid"]] = _cote(j["y"], "MG", "MD")
            elif len(milieux_axe) >= 2:
                postes[j["pid"]] = "MDC" if j["x"] < moy_mil - 4 else ("MOC" if j["x"] > moy_mil + 4 else "MC")
            else:
                postes[j["pid"]] = "MDC" if j["x"] < 45 else ("MOC" if j["x"] > 58 else "MC")
        elif j["ligne"] == "F":
            postes[j["pid"]] = _cote(j["y"], "AG", "AD") if dy > 15 else "BU"
    return postes


def postes_match(event_id, pids):
    """Postes des joueurs `pids` dans un match."""
    lu = o.get(f"/event/{int(event_id)}/lineups")
    try:
        ap = o.get(f"/event/{int(event_id)}/average-positions")
    except Exception:
        ap = {}
    lignes = []
    for side in ("home", "away"):
        compo = lu.get(side, {}).get("players", [])
        if not any(p["player"]["id"] in pids for p in compo):
            continue
        moy = {e["player"]["id"]: (e.get("averageX"), e.get("averageY")) for e in ap.get(side, []) if "player" in e}
        joueurs = []
        for p in compo:
            pid = p["player"]["id"]
            x, y = moy.get(pid, (None, None))
            joueurs.append({"pid": pid, "ligne": p.get("position") or p["player"].get("position"),
                            "titulaire": not p.get("substitute", False), "x": x, "y": y})
        postes = _postes_equipe(joueurs)
        for j in joueurs:
            if j["pid"] in pids:
                lignes.append({"event_id": int(event_id), "joueur_id": j["pid"], "ligne": j["ligne"],
                               "avg_x": j["x"], "avg_y": j["y"], "poste": postes.get(j["pid"])})
    return lignes


def maj_postes(base, depuis=None, progression=None):
    """Calcule le poste des joueurs pour les matchs pas encore traités (reprenable)."""
    deja = pd.read_csv(FICHIER_POSTES) if os.path.exists(FICHIER_POSTES) else pd.DataFrame(
        columns=["event_id", "joueur_id", "ligne", "avg_x", "avg_y", "poste"])
    faits = set(deja["event_id"])
    joues = base[(base["minutesPlayed"] > 0) & ~base["event_id"].isin(faits)]
    if depuis is not None:
        joues = joues[joues["date"] >= pd.Timestamp(depuis)]
    a_faire = joues.groupby("event_id")["joueur_id"].apply(set)
    nouvelles = []
    for k, (eid, pids) in enumerate(a_faire.items(), 1):
        try:
            nouvelles += postes_match(eid, pids)
        except Exception as e:
            print("Postes indisponibles pour", eid, ":", e)
            nouvelles.append({"event_id": int(eid), "joueur_id": None, "ligne": None,
                              "avg_x": None, "avg_y": None, "poste": None})
        if progression:
            progression(k, len(a_faire))
        if k % 25 == 0 or k == len(a_faire):
            pd.concat([deja, pd.DataFrame(nouvelles)], ignore_index=True).to_csv(FICHIER_POSTES, index=False)
    return len(a_faire)


def charger_postes():
    if not os.path.exists(FICHIER_POSTES):
        return None
    p = pd.read_csv(FICHIER_POSTES)
    return p[p["poste"].notna()]


# ---------------------------------------------------------------------------
# Postes joués d'après Transfermarkt (liste des postes de chaque joueur)
# ---------------------------------------------------------------------------

import re
import unicodedata
from urllib.parse import quote

FICHIER_POSTES_TM = "postes_joueurs.csv"
TM = "https://www.transfermarkt.fr"

POSTES["SA"] = ("Second attaquant", 76, 34)

LIBELLES_TM = {
    "gardien de but": "GB", "gardien": "GB",
    "defenseur central": "DC", "arriere gauche": "DG", "arriere droit": "DD",
    "milieu defensif": "MDC", "milieu central": "MC", "milieu gauche": "MG", "milieu droit": "MD",
    "milieu offensif": "MOC", "ailier gauche": "AG", "ailier droit": "AD",
    "avant-centre": "BU", "avant centre": "BU",
    "second attaquant": "SA", "deuxieme attaquant": "SA", "attaquant de soutien": "SA",
}


def _normaliser(txt):
    txt = unicodedata.normalize("NFKD", str(txt)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", txt).strip()


def _tm_get(url):
    rep = o.requests.get(url, impersonate="chrome", timeout=20,
                         headers={"Accept-Language": "fr-FR,fr;q=0.9"})
    _time.sleep(2)  # Transfermarkt bloque les requêtes trop rapides
    rep.raise_for_status()
    return rep.text


def tm_chercher(nom):
    """Renvoie (tm_id, chemin du profil) du premier joueur trouvé (essaie aussi sans accents, puis le nom seul)."""
    sans_accents = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode()
    for essai in dict.fromkeys([nom, sans_accents, sans_accents.split()[-1]]):
        html = _tm_get(f"{TM}/schnellsuche/ergebnis/schnellsuche?query={quote(essai)}")
        m = re.search(r'href="(/[^"/]+/profil/spieler/(\d+))"', html)
        if m:
            return int(m.group(2)), m.group(1)
    return None, None


# Identifiants de poste Transfermarkt -> codes de la carte
POSTES_TM_ID = {1: "GB", 2: "DC", 3: "DC", 4: "DG", 5: "DD", 6: "MDC", 7: "MC", 8: "MD", 9: "MG",
                10: "MOC", 11: "AG", 12: "AD", 13: "SA", 14: "BU"}
TMAPI = "https://tmapi.transfermarkt.technology"


def _ids_postes(donnees):
    """Parcourt la réponse JSON et récupère les identifiants de poste des matchs joués."""
    avec_match, tous = [], []

    def parcourir(x):
        if isinstance(x, dict):
            pid = x.get("positionId")
            if pid is None and isinstance(x.get("position"), dict):
                pid = x["position"].get("id")
            if pid is not None:
                tous.append(pid)
                cles = " ".join(x.keys()).lower()
                if any(m in cles for m in ("game", "match", "minute")):
                    avec_match.append(pid)
            for v in x.values():
                parcourir(v)
        elif isinstance(x, list):
            for v in x:
                parcourir(v)

    parcourir(donnees)
    return avec_match or tous


def tm_postes(chemin_profil, tm_id):
    """Codes des postes joués, d'après l'API utilisée par l'encadré « Postes joués » de Transfermarkt."""
    rep = o.requests.get(f"{TMAPI}/player/{int(tm_id)}/performance-game", impersonate="chrome", timeout=20,
                         headers={"Accept": "application/json", "Origin": TM, "Referer": TM + "/"})
    _time.sleep(2)
    rep.raise_for_status()
    donnees = rep.json()
    trouves = []
    for pid in _ids_postes(donnees):
        try:
            code = POSTES_TM_ID.get(int(pid))
        except (TypeError, ValueError):
            code = None
        if code and code not in trouves:
            trouves.append(code)
    if not trouves:
        import json
        with open(f"debug_tmapi_{tm_id}.json", "w", encoding="utf-8") as f:
            json.dump(donnees, f, ensure_ascii=False, indent=1)
    return trouves


def maj_postes_tm(joueurs, progression=None):
    """
    joueurs : {identifiant Sofascore: nom}. Met à jour postes_joueurs.csv.
    Les postes ne sont jamais retirés : un nouveau poste joué s'ajoute à la liste.
    Pour corriger une erreur de correspondance, modifie tm_id / tm_profil dans le fichier.
    """
    cols = ["joueur_id", "joueur", "tm_id", "tm_profil", "postes", "maj"]
    fiches = {}
    if os.path.exists(FICHIER_POSTES_TM):
        ancien = pd.read_csv(FICHIER_POSTES_TM, dtype=str, keep_default_na=False)
        for rec in ancien.to_dict("records"):
            fiches[int(float(rec["joueur_id"]))] = rec
    problemes = []
    for k, (pid, nom) in enumerate(joueurs.items(), 1):
        f = fiches.get(int(pid), {"tm_id": "", "tm_profil": "", "postes": ""})
        try:
            if not f.get("tm_id") or not f.get("tm_profil"):
                tid, profil = tm_chercher(nom)
                f["tm_id"], f["tm_profil"] = (str(tid), profil) if tid else ("", "")
            if f["tm_id"]:
                anciens = [p for p in str(f.get("postes") or "").split(";") if p in POSTES]
                nouveaux = tm_postes(f["tm_profil"], int(float(f["tm_id"])))
                f["postes"] = ";".join(dict.fromkeys(anciens + nouveaux))
                if not nouveaux:
                    problemes.append(f"{nom} : aucun poste trouvé")
            else:
                problemes.append(f"{nom} : introuvable sur Transfermarkt")
        except Exception as e:
            problemes.append(f"{nom} : {e}")
        f.update({"joueur_id": str(pid), "joueur": nom, "maj": date.today().isoformat()})
        fiches[int(pid)] = f
        pd.DataFrame(list(fiches.values())).reindex(columns=cols).to_csv(FICHIER_POSTES_TM, index=False)
        if progression:
            progression(k, len(joueurs))
    return problemes


def charger_postes_tm():
    if not os.path.exists(FICHIER_POSTES_TM):
        return None
    tab = pd.read_csv(FICHIER_POSTES_TM, dtype=str, keep_default_na=False)
    tab["liste_postes"] = tab["postes"].fillna("").astype(str).apply(
        lambda s: [p for p in s.split(";") if p in POSTES])
    return tab


# ---------------------------------------------------------------------------
# Infos pour les visuels : stade d'un match, date de naissance d'un joueur
# (une requête Sofascore la première fois, puis gardées dans un petit fichier)
# ---------------------------------------------------------------------------

FICHIER_STADES = "stades_matchs.csv"
FICHIER_NAISSANCES = "naissances_joueurs.csv"


def _lire_cache(fichier, cle, valeur):
    if os.path.exists(fichier):
        t = pd.read_csv(fichier, sep=";", dtype=str, keep_default_na=False)
        return dict(zip(t[cle].astype(int), t[valeur]))
    return {}


def _ecrire_cache(fichier, cle, valeur, d):
    pd.DataFrame({cle: list(d.keys()), valeur: list(d.values())}).to_csv(fichier, sep=";", index=False)


def stade_match(event_id):
    """Nom du stade d'un match (None si Sofascore ne le donne pas)."""
    event_id = int(event_id)
    cache = _lire_cache(FICHIER_STADES, "event_id", "stade")
    if event_id in cache:
        return cache[event_id] or None
    stade = ""
    try:
        ev = o.get(f"/event/{event_id}").get("event", {})
        venue = ev.get("venue") or {}
        stade = (venue.get("stadium") or {}).get("name") or venue.get("name") or ""
    except Exception as e:
        print("  Stade indisponible pour", event_id, ":", e)
        return None           # pas mis en cache : on réessaiera
    cache[event_id] = stade
    _ecrire_cache(FICHIER_STADES, "event_id", "stade", cache)
    return stade or None


def date_naissance(joueur_id):
    """Date de naissance d'un joueur (pd.Timestamp, ou None)."""
    joueur_id = int(joueur_id)
    cache = _lire_cache(FICHIER_NAISSANCES, "joueur_id", "date_naissance")
    if joueur_id not in cache:
        try:
            ts = o.get(f"/player/{joueur_id}").get("player", {}).get("dateOfBirthTimestamp")
        except Exception as e:
            print("  Date de naissance indisponible pour", joueur_id, ":", e)
            return None
        cache[joueur_id] = pd.Timestamp(ts, unit="s").strftime("%Y-%m-%d") if ts is not None else ""
        _ecrire_cache(FICHIER_NAISSANCES, "joueur_id", "date_naissance", cache)
    return pd.Timestamp(cache[joueur_id]) if cache[joueur_id] else None


# ---------------------------------------------------------------------------
# Matchs de référence d'un joueur (pour ses quartiles)
# ---------------------------------------------------------------------------

def debut_saison(d):
    d = pd.Timestamp(d)
    return pd.Timestamp(d.year if d.month >= 7 else d.year - 1, 7, 1)


def matchs_reference(h, date_ref, n_max=15, n_mini=5):
    """
    h : ses matchs mesurés (>= 20 min, non estimés) AVANT le match étudié, toutes saisons confondues.
    Règle : ses n_max derniers matchs de la saison en cours (club + sélection).
    S'il en a moins de n_mini, on complète avec ses derniers matchs AVEC LE PSG de la saison
    précédente, jusqu'à n_mini (une recrue n'en a pas : elle reste sans référence).
    """
    h = h.sort_values("date")
    debut = debut_saison(date_ref)
    saison = h[h["date"] >= debut]
    if len(saison) >= n_mini:
        return saison.tail(n_max)
    precedente = h[(h["date"] < debut) & (h["date"] >= debut - pd.DateOffset(years=1))]
    if "match_psg" in precedente.columns:
        precedente = precedente[precedente["match_psg"].astype(bool)]
    return pd.concat([precedente.tail(n_mini - len(saison)), saison])


FICHIER_TITULAIRES = "titulaires_matchs.csv"


def titulaires(event_id):
    """{joueur_id: titulaire ?} d'un match, d'après la compo Sofascore (gardé en mémoire). None si indisponible."""
    event_id = int(event_id)
    if os.path.exists(FICHIER_TITULAIRES):
        t = pd.read_csv(FICHIER_TITULAIRES, sep=";")
        t = t[t["event_id"] == event_id]
        if len(t):
            return dict(zip(t["joueur_id"].astype(int), t["titulaire"].astype(bool)))
    try:
        lu = o.get(f"/event/{event_id}/lineups")
    except Exception as e:
        print("  Compo indisponible pour", event_id, ":", e)
        return None
    res = {p["player"]["id"]: not p.get("substitute", False)
           for side in ("home", "away") for p in lu.get(side, {}).get("players", [])}
    if res:
        nouv = pd.DataFrame({"event_id": event_id, "joueur_id": list(res), "titulaire": list(res.values())})
        if os.path.exists(FICHIER_TITULAIRES):
            nouv = pd.concat([pd.read_csv(FICHIER_TITULAIRES, sep=";"), nouv])
        nouv.to_csv(FICHIER_TITULAIRES, sep=";", index=False)
    return res or None


FICHIER_CAL_SELECTIONS = "calendriers_selections.csv"


def matchs_selection(event_id_connu, equipe, debut, fin):
    """
    Tous les matchs de la sélection `equipe` entre debut et fin (inclus), d'après Sofascore, même ceux
    où aucun joueur du PSG n'était sur la feuille. event_id_connu : un match de cette sélection déjà en base.
    Renvoie une liste de dicts {event_id, date, domicile, exterieur} ; gardé en mémoire dans un fichier.
    """
    debut, fin = pd.Timestamp(debut).normalize(), pd.Timestamp(fin).normalize()
    cle = f"{equipe}|{debut:%Y-%m-%d}|{fin:%Y-%m-%d}"
    if os.path.exists(FICHIER_CAL_SELECTIONS):
        c = pd.read_csv(FICHIER_CAL_SELECTIONS, sep=";", dtype={"cle": str})
        c = c[c["cle"] == cle]
        if len(c):
            c = c[c["event_id"] > 0]           # ligne vide = sélection déjà vérifiée, aucun match trouvé
            return [{"event_id": int(r_["event_id"]), "date": pd.Timestamp(r_["date"]),
                     "domicile": r_["domicile"], "exterieur": r_["exterieur"]} for _, r_ in c.iterrows()]
    try:
        ev = o.get(f"/event/{int(event_id_connu)}")["event"]
        equipe_sofa = ev["homeTeam"] if ev["homeTeam"]["name"] == equipe else ev["awayTeam"]
        tid = equipe_sofa["id"]
        trouves = {}
        for page in range(6):
            evts = o.get(f"/team/{tid}/events/last/{page}").get("events", [])
            if not evts:
                break
            for e in evts:
                d = pd.Timestamp(e["startTimestamp"], unit="s").normalize()
                if debut <= d <= fin and e.get("status", {}).get("type") == "finished":
                    trouves[e["id"]] = {"event_id": e["id"], "date": d, "domicile": e["homeTeam"]["name"],
                                        "exterieur": e["awayTeam"]["name"]}
            plus_ancien = min(pd.Timestamp(e["startTimestamp"], unit="s") for e in evts)
            if plus_ancien < debut:
                break
    except Exception as e:
        print("  Calendrier indisponible pour", equipe, ":", e)
        return None                            # pas mis en cache : on réessaiera
    lignes = list(trouves.values()) or [{"event_id": 0, "date": debut, "domicile": "", "exterieur": ""}]
    nouv = pd.DataFrame(lignes).assign(cle=cle)
    if os.path.exists(FICHIER_CAL_SELECTIONS):
        nouv = pd.concat([pd.read_csv(FICHIER_CAL_SELECTIONS, sep=";", dtype={"cle": str}), nouv])
    nouv.to_csv(FICHIER_CAL_SELECTIONS, sep=";", index=False)
    return sorted(trouves.values(), key=lambda x: x["date"])


# ---------------------------------------------------------------------------
# Joueurs partis : compléter les matchs passés du PSG avec toute la composition
# ---------------------------------------------------------------------------

def completer_anciens(depuis=None, jusqu_a=None):
    """
    Pour chaque match du PSG terminé (amicaux compris) depuis `depuis`, récupère la composition complète
    et ajoute les joueurs du PSG absents de la base (joueurs partis depuis). Ils sont marqués hors effectif,
    donc masqués par le filtre « Effectif actuel » du tableau de bord, mais comptés dans les totaux d'équipe.
    Environ 1 seconde par match ; les matchs déjà complets sont sautés si on relance.
    """
    depuis = pd.Timestamp(depuis or o.DATE_DEBUT)
    jusqu_a = pd.Timestamp(jusqu_a or date.today())
    shutil.copy(o.FICHIER_BASE, o.FICHIER_BACKUP)
    base = pd.read_csv(o.FICHIER_BASE, parse_dates=["date"])
    cal = pd.read_csv(FICHIER_CALENDRIER, parse_dates=["date"])
    cal = cal[(cal["statut"] == "finished") & (cal["date"] >= depuis) & (cal["date"] <= jusqu_a)].sort_values("date")
    deja = set(zip(base["joueur_id"], base["event_id"]))
    faits = set(base.loc[base.get("minutes_source", pd.Series(dtype=str)) == "compo_complete", "event_id"])
    print(f"{len(cal)} matchs du PSG à vérifier ({depuis:%d/%m/%Y} – {jusqu_a:%d/%m/%Y})")

    ajouts, sans_compo = [], 0
    for k, (_, m) in enumerate(cal.iterrows()):
        if m["event_id"] in faits:
            continue
        try:
            lu = o.get(f"/event/{int(m['event_id'])}/lineups")
        except Exception:
            sans_compo += 1
            continue
        cote = "home" if m["domicile"] else "away"
        dom, ext = (PSG, m["adversaire"]) if m["domicile"] else (m["adversaire"], PSG)
        for p in lu.get(cote, {}).get("players", []):
            pid = p["player"]["id"]
            if (pid, m["event_id"]) in deja:
                continue
            st = {c: v for c, v in p.get("statistics", {}).items() if not isinstance(v, dict)}
            if "minutesPlayed" not in st:
                st["minutesPlayed"] = o.minutes_via_incidents(m["event_id"], pid, not p.get("substitute", False))
            ligne = {"joueur": p["player"].get("name", str(pid)), "joueur_id": pid, "date": m["date"].normalize(),
                     "competition": m["competition"], "domicile": dom, "exterieur": ext,
                     "event_id": m["event_id"], "compo_dispo": True, "dans_effectif": False,
                     "minutes_source": "compo_complete"}
            ligne.update({c: v for c, v in st.items() if c not in ligne})
            ajouts.append(ligne)
            deja.add((pid, m["event_id"]))
        if (k + 1) % 20 == 0:
            print(f"  {k + 1}/{len(cal)} matchs · {len(ajouts)} lignes ajoutées")

    if ajouts:
        base = pd.concat([base, pd.DataFrame(ajouts)], ignore_index=True)
        base["date"] = pd.to_datetime(base["date"])
        base = base.drop_duplicates(["joueur_id", "event_id"]).sort_values(["joueur", "date"])
        o.enregistrer(base)
    print(f"Terminé : {len(ajouts)} lignes ajoutées ({len({a['joueur'] for a in ajouts})} joueurs), "
          f"{sans_compo} matchs sans composition. Base : {len(base)} lignes. Sauvegarde : {o.FICHIER_BACKUP}")


# ---------------------------------------------------------------------------
# Fraîcheur avant un match (rubrique Composition)
# ---------------------------------------------------------------------------
# Modèle de « dette de récupération » : chaque match laisse une dette proportionnelle à ce qu'il a coûté
# (minutes / 90, ajustées par l'intensité au-dessus de 20 km/h quand elle est mesurée), qui diminue de moitié
# tous les DEMI_VIE_J jours. La fatigue résiduelle = somme des dettes des FENETRE_J derniers jours.
# Repères : récupération incomplète à 72 h après un match (Silva et al., 2018) ; la distance > 19,8 km/h est
# le meilleur indicateur de la fatigue post-match (Hader et al., 2019). Ce sont des réglages, pas des mesures.

DEMI_VIE_J = 2.0           # la dette d'un match diminue de moitié tous les 2 jours
FENETRE_J = 10             # matchs pris en compte pour la fatigue résiduelle
PLANCHER_DETTE = 0.15      # un match où il est entré coûte au moins ça (déplacement, échauffement)
INTENSITE_MIN, INTENSITE_MAX = 0.7, 1.4
SEUIL_ROUGE_ABSOLU = 1.0   # au-dessus : l'équivalent d'un match complet non récupéré
SEUIL_MIN7 = 180           # deux matchs complets en 7 jours
ACWR_MIN7 = 120            # le ratio aigu/chronique n'est pris en compte qu'à partir de 120 min sur 7 jours
REPRISE_ABSENCE_J = 21     # en reprise : de retour après au moins 21 jours sans jouer…
REPRISE_MINUTES = 180      # … et moins de 180 min jouées depuis le retour


def _cout_matchs(h):
    """Coût de chaque match (en « matchs complets ») : minutes/90 × intensité relative à son habitude."""
    h = h[h["minutesPlayed"] > 0].copy()
    hi = h["metersCoveredHighSpeedRunningKm"] + h["metersCoveredSprintingKm"]
    hi90 = hi / h["minutesPlayed"] * 90
    ref = hi90[h["kilometersCovered"].notna() & (h["minutesPlayed"] >= 45)].median()
    intensite = (hi90 / ref).clip(INTENSITE_MIN, INTENSITE_MAX) if ref and ref == ref else pd.Series(1.0, h.index)
    h["cout"] = (h["minutesPlayed"].clip(upper=120) / 90 * intensite.fillna(1.0)).clip(lower=PLANCHER_DETTE)
    return h


def _dette(couts, date_ref):
    """Fatigue résiduelle à la date date_ref (matchs strictement avant)."""
    ecart = (date_ref - couts["date"].dt.normalize()).dt.days
    ok = (ecart > 0) & (ecart <= FENETRE_J)
    return float((couts.loc[ok, "cout"] * 0.5 ** (ecart[ok] / DEMI_VIE_J)).sum())


def fraicheur(base, joueur, date_match, cal=None):
    """
    Indicateurs de fraîcheur d'un joueur avant un match (club + sélection, amicaux de club exclus).
    cal : calendrier du PSG ; sert à ne pas compter les semaines de trêve dans la charge chronique.
    """
    D = pd.Timestamp(date_match).normalize()
    h = base[(base["joueur"] == joueur) & (base["date"] < D)
             & ~base["competition"].astype(str).str.contains("Club Friendly", case=False)].sort_values("date")
    joues = h[h["minutesPlayed"] > 0]
    res = {"joueur": joueur}
    if not len(joues):
        return {**res, "statut": "manque de rythme", "raison": "aucun match joué", "repos": None, "min7": 0,
                "min14": 0, "n14": 0, "hebdo28": 0, "acwr": None, "fatigue": 0.0, "fatigue_q3": None,
                "dernier_min": None, "dernier_km": None, "dernier_date": None, "dernier_adv": None,
                "hi7": None, "hi7_q": None, "dernier_km_q": None}
    der = joues.iloc[-1]
    fenetre = lambda j: joues[joues["date"] >= D - pd.Timedelta(days=j)]
    min7, min14, min28 = fenetre(7)["minutesPlayed"].sum(), fenetre(14)["minutesPlayed"].sum(), fenetre(28)["minutesPlayed"].sum()
    # Charge chronique : moyenne des 4 dernières semaines, sans les semaines où le PSG n'a pas joué (trêves)
    semaines = []
    for k in range(4):
        s0, s1 = D - pd.Timedelta(days=7 * (k + 1)), D - pd.Timedelta(days=7 * k)
        if cal is not None and not ((cal["date"] >= s0) & (cal["date"] < s1)).any():
            continue
        semaines.append(joues[(joues["date"] >= s0) & (joues["date"] < s1)]["minutesPlayed"].sum())
    hebdo28 = float(np.mean(semaines)) if semaines else min28 / 4
    acwr = min7 / hebdo28 if hebdo28 > 0 else None
    acwr_fiable = acwr is not None and min7 >= ACWR_MIN7
    couts = _cout_matchs(h)
    fatigue = _dette(couts, D)
    # Son habitude : la fatigue avec laquelle il abordait ses 15 derniers matchs (saison en cours et dernière)
    avant = joues[joues["date"] >= D - pd.Timedelta(days=365)].tail(15)
    hab = [_dette(couts, d.normalize()) for d in avant["date"]]
    q3 = float(np.percentile(hab, 75)) if len(hab) >= 5 else None
    adv = der["exterieur"] if str(der["domicile"]) in ("Paris Saint-Germain",) else der["domicile"]
    # Haute intensité sur 7 jours (distance > 20 km/h, matchs mesurés) comparée à ses semaines habituelles
    hi_m = joues.assign(hi=joues["metersCoveredHighSpeedRunningKm"] + joues["metersCoveredSprintingKm"])
    hi7 = hi_m[(hi_m["date"] >= D - pd.Timedelta(days=7))]["hi"].sum(min_count=1)
    hab_hi = [hi_m[(hi_m["date"] >= d - pd.Timedelta(days=7)) & (hi_m["date"] < d)]["hi"].sum()
              for d in avant["date"].dt.normalize()]
    hab_hi = [x for x in hab_hi if x > 0]
    hi_q = (float(np.percentile(hab_hi, 25)), float(np.percentile(hab_hi, 75))) if len(hab_hi) >= 5 else None
    # Dernier match : sa distance comparée à sa fourchette habituelle ramenée à ses minutes
    km_ref = joues[(joues["kilometersCovered"].notna()) & (joues["minutesPlayed"] >= 20)].tail(15)
    km90 = km_ref["kilometersCovered"] / km_ref["minutesPlayed"] * 90
    km_q = ((km90.quantile(0.25) * der["minutesPlayed"] / 90, km90.quantile(0.75) * der["minutesPlayed"] / 90)
            if len(km_ref) >= 5 else None)
    res.update({"hi7": None if pd.isna(hi7) else float(hi7), "hi7_q": hi_q, "dernier_km_q": km_q})
    res.update({"repos": (D - der["date"].normalize()).days, "min7": min7, "min14": min14,
                "n14": int((fenetre(14)["minutesPlayed"] > 0).sum()), "hebdo28": hebdo28, "acwr": acwr,
                "fatigue": fatigue, "fatigue_q3": q3, "dernier_min": der["minutesPlayed"],
                "dernier_km": der["kilometersCovered"] if pd.notna(der["kilometersCovered"]) else None,
                "dernier_date": der["date"], "dernier_adv": adv})

    # Statut (dans cet ordre)
    # Reprise : de retour après au moins REPRISE_ABSENCE_J jours sans jouer, avec encore peu de minutes depuis
    dates = list(joues["date"].dt.normalize())
    retour, absence = None, 0
    for d0, d1 in zip(dates[:-1], dates[1:]):
        if (d1 - d0).days >= REPRISE_ABSENCE_J:
            retour, absence = d1, (d1 - d0).days
    depuis_retour = joues[joues["date"] >= retour]["minutesPlayed"].sum() if retour is not None else None
    if min14 == 0:
        res["statut"], res["raison"] = "manque de rythme", f"aucune minute depuis {res['repos']} jours"
    elif retour is not None and (D - retour).days <= 28 and depuis_retour < REPRISE_MINUTES:
        res["statut"], res["raison"] = "en reprise", (f"retour après {absence} jours sans jouer · "
                                                      f"{depuis_retour:.0f} min depuis")
    elif fatigue >= SEUIL_ROUGE_ABSOLU or min7 > SEUIL_MIN7 or (acwr_fiable and acwr > 1.5):
        motif = (f"{min7:.0f} min sur 7 jours" if min7 > SEUIL_MIN7 else
                 f"charge en forte hausse (×{acwr:.1f})" if acwr_fiable and acwr > 1.5 else
                 f"fatigue résiduelle élevée ({res['n14']} matchs en 14 jours)")
        res["statut"], res["raison"] = "chargé", motif
    elif (q3 is not None and fatigue > q3 * 1.15 and fatigue >= 0.2) or (acwr_fiable and acwr > 1.3):
        motif = (f"plus de fatigue que d'habitude avant un match" if q3 is not None and fatigue > q3 * 1.15
                 else f"charge en hausse (×{acwr:.1f})")
        res["statut"], res["raison"] = "à surveiller", motif
    else:
        res["statut"], res["raison"] = "frais", f"{res['repos']} jours depuis son dernier match ({der['minutesPlayed']:.0f}')"
    return res


# ---------------------------------------------------------------------------
# Note de fraîcheur sur 100 (version 2, novembre 2026)
# 100 - fatigue des derniers matchs (max 50) - enchaînement (max 20) - retour de blessure (max 20)
# Références : Silva 2018, Hader 2019 (fatigue) ; Bengtsson 2013, Carling 2015, Page 2023 (enchaînement) ;
# Carling 2011, Morgans 2023 (retour de blessure). Voir le document « Indicateur de fatigue ».
# ---------------------------------------------------------------------------
NF_DEMI_VIE_J, NF_FENETRE_J = 2, 10
NF_INTENSITE = (0.7, 1.6)
NF_ECART_COURT_J = 4                     # récupération courte : 4 jours ou moins entre deux matchs
# part de la pénalité d'enchaînement gardée selon les jours de repos entre la fin de la série et le match
NF_REPOS_SERIE = {5: 0.75, 6: 0.5, 7: 0.25}   # ≤ 4 j : 100 % ; ≥ 8 j : 0 %
NF_RETOUR_DUREE_MIN = 14                 # blessures d'au moins 14 jours
NF_RETOUR_SEMAINES, NF_RETOUR_MINUTES = 8, 270
# blessure grave (plus de 28 jours) : 4 matchs pour retrouver son niveau au lieu de 3 (Moreno-Pérez 2026)
NF_RETOUR_GRAVE_J, NF_RETOUR_MINUTES_GRAVE = 28, 360


def _blessures_reelles(bl):
    """Retire les absences qui ne sont pas des blessures (maladie, repos…)."""
    lib = bl["blessure"].astype(str).str.lower()
    autre = lib.str.contains("repos|manque d'entra|quarantaine|suspension|malade|infection|grippe|corona|covid|"
                             "gastr|rhume|fièvre|virus|appendicite")
    bl = bl[~autre].copy()
    bl["debut"], bl["fin"] = pd.to_datetime(bl["debut"]), pd.to_datetime(bl["fin"])
    bl["duree"] = (bl["fin"] - bl["debut"]).dt.days
    return bl


def note_fraicheur(base, joueur, date_match, blessures):
    """
    Note de fraîcheur d'un joueur de champ avant un match (club + sélection, amicaux de club exclus).
    blessures : contenu de blessures_transfermarkt.csv. Renvoie un dict (note None si blessé).
    """
    D = pd.Timestamp(date_match).normalize()
    bl = _blessures_reelles(blessures)
    bj = bl[bl["joueur"] == joueur].copy()
    # un joueur qui rejoue un match (club ou sélection) n'est plus blessé, même si le communiqué de reprise arrive plus tard
    joues = pd.to_datetime(base.loc[(base["joueur"] == joueur) & (base["minutesPlayed"] > 0), "date"]).dt.normalize()
    for i, x in bj.iterrows():
        apres = joues[joues > x["debut"].normalize()]
        if len(apres) and (pd.isna(x["fin"]) or apres.min() < x["fin"]):
            bj.loc[i, "fin"] = apres.min()
    bj["duree"] = (bj["fin"] - bj["debut"]).dt.days
    en_cours = bj[(bj["debut"] <= D) & (bj["fin"].isna() | (bj["fin"] > D))]
    if len(en_cours):
        return {"joueur": joueur, "note": None, "statut": "blessé", "raison": en_cours["blessure"].iloc[0]}
    h = base[(base["joueur"] == joueur) & (base["minutesPlayed"] > 0)
             & ~base["competition"].astype(str).str.contains("Club Friendly", case=False)].copy()
    h["date"] = pd.to_datetime(h["date"]).dt.normalize()
    h = h[h["date"] < D].sort_values("date")
    hi90 = (h["metersCoveredHighSpeedRunningKm"] + h["metersCoveredSprintingKm"]) / h["minutesPlayed"] * 90
    mesure = h["kilometersCovered"].notna() & (h["minutesPlayed"] >= 45)
    intens = []
    for k in range(len(h)):
        ref = hi90[:k][mesure.iloc[:k].values].tail(15)
        ok = pd.notna(hi90.iloc[k]) and h["minutesPlayed"].iloc[k] >= 20 and len(ref) >= 5
        intens.append(float(np.clip(hi90.iloc[k] / ref.median(), *NF_INTENSITE)) if ok else 1.0)
    h["intensite"] = intens
    h["charge"] = h["minutesPlayed"].clip(upper=120) / 90 * h["intensite"]

    # 1. fatigue des derniers matchs
    recents = h[h["date"] >= D - pd.Timedelta(days=NF_FENETRE_J)]
    F = float((recents["charge"] * 0.5 ** ((D - recents["date"]).dt.days / NF_DEMI_VIE_J)).sum())
    p_fatigue = 50 * min(F, 1.0)

    # 2. enchaînement : la dernière série de matchs à 4 jours ou moins d'écart ; la pénalité diminue
    #    avec les jours de repos entre la fin de cette série et le match (100 % jusqu'à 4 j, 0 % dès 8 j)
    dates = list(h["date"])
    serie = []
    repos = (D - dates[-1]).days if dates else None
    if dates:
        serie = [len(h) - 1]
        for k in range(len(h) - 2, -1, -1):
            if (dates[k + 1] - dates[k]).days <= NF_ECART_COURT_J:
                serie.append(k)
            else:
                break
    S = float(h["charge"].iloc[serie].sum()) if serie else 0.0
    if repos is None or repos > NF_ECART_COURT_J and repos not in NF_REPOS_SERIE:
        p_ench, serie, S = 0, [], 0.0           # assez de repos : la série ne pèse plus
    else:
        part = 1.0 if repos <= NF_ECART_COURT_J else NF_REPOS_SERIE[repos]
        if len(serie) == 1:
            # un match isolé : −5 au plus, pondéré par sa charge (minutes / 90 × intensité) ; rien après 5 j de repos
            base_p = 5 * min(S, 1.0) if repos <= NF_ECART_COURT_J else 0
        else:
            base_p = 5 if S < 1.5 else 12 if S <= 2.5 else 20
        p_ench = round(base_p * part)

    # 3. retour de blessure : −20 au retour, puis baisse linéaire avec les minutes rejouées,
    #    jusqu'à 0 à 270 min (360 min si la blessure a duré plus de 28 jours) ; plus rien après 8 semaines
    bf = bj[(bj["duree"] >= NF_RETOUR_DUREE_MIN) & (bj["fin"] <= D)]
    p_retour, retour_txt = 0, ""
    if len(bf):
        fin = bf["fin"].max()
        duree = float(bf.loc[bf["fin"] == fin, "duree"].max())
        seuil = NF_RETOUR_MINUTES_GRAVE if duree > NF_RETOUR_GRAVE_J else NF_RETOUR_MINUTES
        minutes_depuis = float(h[h["date"] >= fin]["minutesPlayed"].sum())
        if (D - fin).days < NF_RETOUR_SEMAINES * 7 and minutes_depuis < seuil:
            p_retour = round(20 * (1 - minutes_depuis / seuil))
            if p_retour:
                retour_txt = f"revient de blessure ({minutes_depuis:.0f} / {seuil} min rejouées)"

    note = round(100 - p_fatigue - p_ench - p_retour)
    return {"joueur": joueur, "note": note, "statut": "ok",
            "p_fatigue": -round(p_fatigue), "p_enchainement": -p_ench, "p_retour": -p_retour,
            "fatigue_matchs": round(F, 2), "serie_matchs": len(serie), "serie_charge": round(S, 2),
            "repos_serie": repos,
            "repos_j": (D - h["date"].iloc[-1]).days if len(h) else None, "retour": retour_txt,
            "derniers": [(d.strftime("%d/%m"), int(m), round(i, 2)) for d, m, i in
                         zip(recents["date"], recents["minutesPlayed"], recents["intensite"])]}


def donnees_projection(base, joueur, date_match, blessures, jours=70):
    """
    Ce qu'il faut au site pour recalculer la note de fraîcheur à une date future (même formule que note_fraicheur) :
    ses matchs des `jours` derniers jours avant date_match [date, minutes, intensité] et ses blessures réelles
    [début, fin (bornée au premier match rejoué), durée en jours].
    """
    D = pd.Timestamp(date_match).normalize()
    bl = _blessures_reelles(blessures)
    bj = bl[bl["joueur"] == joueur].copy()
    joues = pd.to_datetime(base.loc[(base["joueur"] == joueur) & (base["minutesPlayed"] > 0), "date"]).dt.normalize()
    for i, x in bj.iterrows():
        apres = joues[joues > x["debut"].normalize()]
        if len(apres) and (pd.isna(x["fin"]) or apres.min() < x["fin"]):
            bj.loc[i, "fin"] = apres.min()
    bj["duree"] = (bj["fin"] - bj["debut"]).dt.days
    h = base[(base["joueur"] == joueur) & (base["minutesPlayed"] > 0)
             & ~base["competition"].astype(str).str.contains("Club Friendly", case=False)].copy()
    h["date"] = pd.to_datetime(h["date"]).dt.normalize()
    h = h[h["date"] < D].sort_values("date")
    hi90 = (h["metersCoveredHighSpeedRunningKm"] + h["metersCoveredSprintingKm"]) / h["minutesPlayed"] * 90
    mesure = h["kilometersCovered"].notna() & (h["minutesPlayed"] >= 45)
    intens = []
    for k in range(len(h)):
        ref = hi90[:k][mesure.iloc[:k].values].tail(15)
        ok = pd.notna(hi90.iloc[k]) and h["minutesPlayed"].iloc[k] >= 20 and len(ref) >= 5
        intens.append(float(np.clip(hi90.iloc[k] / ref.median(), *NF_INTENSITE)) if ok else 1.0)
    h["intensite"] = intens
    h = h[h["date"] >= D - pd.Timedelta(days=jours)]
    iso = lambda t: None if pd.isna(t) else pd.Timestamp(t).isoformat()
    return {"hist": [[f"{d:%Y-%m-%d}", float(m), float(i)] for d, m, i in zip(h["date"], h["minutesPlayed"], h["intensite"])],
            "bless": [[iso(x["debut"]), iso(x["fin"]), None if pd.isna(x["duree"]) else int(x["duree"])]
                      for _, x in bj.iterrows() if pd.isna(x["fin"]) or x["fin"] >= D - pd.Timedelta(days=jours)]}


FICHIER_CLASSEMENT = "classement_l1.csv"


def classement_l1(cal):
    """
    Classement de Ligue 1 d'après Sofascore (gardé dans classement_l1.csv ; si Sofascore ne répond pas,
    on relit le dernier enregistré). Renvoie un DataFrame rang, equipe, points, joues, maj — ou None.
    """
    l1 = cal[cal["competition"].astype(str).str.startswith("Ligue 1")]
    try:
        ev = o.get(f"/event/{int(l1.iloc[-1]['event_id'])}")["event"]
        ut, sid = ev["tournament"]["uniqueTournament"]["id"], ev["season"]["id"]
        lignes = o.get(f"/unique-tournament/{ut}/season/{sid}/standings/total")["standings"][0]["rows"]
        t = pd.DataFrame([{"rang": x["position"], "equipe": x["team"]["name"], "equipe_id": x["team"]["id"],
                           "points": x["points"], "joues": x["matches"]} for x in lignes])
        t["maj"] = pd.Timestamp.now().strftime("%Y-%m-%d %H:%M")
        t.to_csv(FICHIER_CLASSEMENT, sep=";", index=False)
        return t
    except Exception as e:
        print("  Classement indisponible :", e)
        return pd.read_csv(FICHIER_CLASSEMENT, sep=";") if os.path.exists(FICHIER_CLASSEMENT) else None


# ---------------------------------------------------------------------------
# Suspensions pour le prochain match
# ---------------------------------------------------------------------------
FICHIER_CARTONS = "cartons_rouges.csv"      # cartons rouges lus dans les incidents Sofascore (gardés en mémoire)
MOTS_SUSPENSION = r"\b(?:suspen\w*|red card|yellow cards?|cards?|cartons?|rouge|jaunes?|ban(?:ned)?)\b"


def _base_competition(c):
    return str(c).split(",")[0].strip()


def cartons_rouges(event_id):
    """{joueur_id: 'rouge' | 'deux jaunes'} d'un match terminé (incidents Sofascore, gardés dans cartons_rouges.csv)."""
    event_id = int(event_id)
    if os.path.exists(FICHIER_CARTONS):
        c = pd.read_csv(FICHIER_CARTONS, sep=";")
        c = c[c["event_id"] == event_id]
        if len(c):
            return {int(j): t for j, t in zip(c["joueur_id"], c["type"]) if j != -1}
    try:
        inc = o.get(f"/event/{event_id}/incidents").get("incidents", [])
    except Exception as e:
        print("  Incidents indisponibles pour", event_id, ":", e)
        return {}
    res = {}
    for x in inc:
        if x.get("incidentType") == "card" and x.get("incidentClass") in ("red", "yellowRed") and x.get("player"):
            res[int(x["player"]["id"])] = "rouge" if x["incidentClass"] == "red" else "deux jaunes"
    lignes = pd.DataFrame([{"event_id": event_id, "joueur_id": j, "type": t} for j, t in res.items()]
                          or [{"event_id": event_id, "joueur_id": -1, "type": ""}])
    if os.path.exists(FICHIER_CARTONS):
        lignes = pd.concat([pd.read_csv(FICHIER_CARTONS, sep=";"), lignes])
    lignes.to_csv(FICHIER_CARTONS, sep=";", index=False)
    return res


def suspendus(prochain, termines):
    """
    Joueurs suspendus pour le prochain match : {joueur_id: (motif, détail)}.
    1. carton rouge (ou deux jaunes) lors du dernier match de la même compétition ;
    2. joueurs absents pour suspension dans la liste Sofascore du prochain match (cumul de jaunes, sanction prolongée).
    """
    res = {}
    comp = _base_competition(prochain["competition"])
    avant = termines[termines["competition"].map(_base_competition) == comp]
    if len(avant):
        m = avant.iloc[-1]
        for pid, t in cartons_rouges(m["event_id"]).items():
            res[pid] = ("Suspendu (carton rouge)", f"Expulsé ({t}) contre {m['adversaire']} en {comp}")
    try:
        lu = o.get(f"/event/{int(prochain['event_id'])}/lineups")
        cote = "home" if prochain["domicile"] else "away"
        for x in lu.get(cote, {}).get("missingPlayers", []):
            texte = " ".join(str(x.get(k, "")) for k in ("type", "reason", "description")).lower()
            if x.get("player") and (str(x.get("reason")) == "3" or re.search(MOTS_SUSPENSION, texte)):
                res.setdefault(int(x["player"]["id"]), ("Suspendu", f"Absent pour suspension selon Sofascore ({x.get('description') or x.get('reason')})"))
            elif x.get("player"):
                print(f"  Sofascore, absent du prochain match : {x['player'].get('name')} · {texte}")
    except Exception as e:
        print("  Liste des absents Sofascore indisponible :", e)
    return res
