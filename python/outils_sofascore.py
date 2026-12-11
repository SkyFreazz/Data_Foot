"""
Outils de collecte Sofascore pour la base de données PSG.

Ce fichier est importé par les deux notebooks (collecte_initiale et mise_a_jour).
Il doit se trouver dans le même dossier qu'eux.
Si tu le modifies, fais Kernel > Restart dans le notebook pour que la modification soit prise en compte.
"""

import time
from datetime import datetime, date

import pandas as pd
from curl_cffi import requests

# ---------------------------------------------------------------------------
# Réglages
# ---------------------------------------------------------------------------

BASE_URL = "https://www.sofascore.com/api/v1"
PSG_ID = 1644
DATE_DEBUT = date(2023, 7, 1)          # arrivée de Luis Enrique
FICHIER_BASE = "psg_base_matchs.csv"
FICHIER_EXCEL = "psg_base_matchs_excel.csv"
FICHIER_BACKUP = "psg_base_matchs_backup.csv"

HEADERS = {
    "Referer": "https://www.sofascore.com/",
    "Origin": "https://www.sofascore.com",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "fr-FR,fr;q=0.9",
}

# Colonnes physiques fournies par Sofascore
COLONNES_PHYSIQUES = [
    "minutesPlayed",
    "kilometersCovered",
    "metersCoveredRunningKm",
    "metersCoveredHighSpeedRunningKm",
    "metersCoveredSprintingKm",
    "numberOfSprints",
    "topSpeed",
]

# Mémoire des matchs déjà téléchargés (chaque match n'est demandé qu'une fois)
cache_lineups = {}
cache_incidents = {}


# ---------------------------------------------------------------------------
# Accès à l'API
# ---------------------------------------------------------------------------

def get(path):
    """Envoie une requête à Sofascore et renvoie la réponse JSON."""
    r = requests.get(BASE_URL + path, headers=HEADERS, impersonate="chrome", timeout=15)
    if r.status_code != 200:
        print("Code :", r.status_code, r.text[:300])
    r.raise_for_status()
    time.sleep(1)  # 1 requête par seconde pour ne pas se faire bloquer
    return r.json()


def effectif(team_id=PSG_ID):
    """Renvoie l'effectif actuel sous forme {identifiant: nom}."""
    squad = get(f"/team/{team_id}/players")
    return {p["player"]["id"]: p["player"]["name"] for p in squad["players"]}


# ---------------------------------------------------------------------------
# Stats d'un joueur dans un match
# ---------------------------------------------------------------------------

def minutes_via_incidents(event_id, pid, titulaire):
    """
    Calcule les minutes à partir des remplacements, quand Sofascore n'a pas de stats.
    Approximation : match de 90 minutes, temps additionnel et cartons rouges non comptés.
    """
    if event_id not in cache_incidents:
        try:
            cache_incidents[event_id] = get(f"/event/{event_id}/incidents").get("incidents", [])
        except Exception:
            cache_incidents[event_id] = []

    entree = 0 if titulaire else None
    sortie = 90
    for inc in cache_incidents[event_id]:
        if inc.get("incidentType") == "substitution":
            if inc.get("playerIn", {}).get("id") == pid:
                entree = inc.get("time", 0)
            if inc.get("playerOut", {}).get("id") == pid:
                sortie = inc.get("time", 90)

    if entree is None:
        return 0  # remplaçant jamais entré en jeu
    return max(min(sortie, 90) - min(entree, 90), 0)


def stats_dans_match(event_id, pid):
    """
    Renvoie les stats du joueur pour ce match.
      None -> Sofascore n'a pas la composition du match
      {}   -> le joueur n'était pas sur la feuille de match
    """
    if event_id not in cache_lineups:
        try:
            cache_lineups[event_id] = get(f"/event/{event_id}/lineups")
        except Exception as e:
            print("  Pas de compo pour ce match :", e)
            cache_lineups[event_id] = None

    lu = cache_lineups[event_id]
    if lu is None:
        return None

    for side in ("home", "away"):
        for p in lu.get(side, {}).get("players", []):
            if p["player"]["id"] == pid:
                st = {k: v for k, v in p.get("statistics", {}).items() if not isinstance(v, dict)}
                if "minutesPlayed" in st:
                    st["minutes_source"] = "stats"
                else:
                    titulaire = not p.get("substitute", False)
                    st["minutesPlayed"] = minutes_via_incidents(event_id, pid, titulaire)
                    st["minutes_source"] = "incidents"
                return st
    return {}


# ---------------------------------------------------------------------------
# Historique d'un joueur
# ---------------------------------------------------------------------------

def historique_joueur(pid, nom, depuis=DATE_DEBUT, pages_max=20):
    """Tous les matchs terminés du joueur depuis une date, avec ses stats."""
    lignes = []
    for page in range(pages_max):
        try:
            data = get(f"/player/{pid}/events/last/{page}")
        except Exception as e:
            print("Arrêt :", e)
            break

        trop_ancien = False
        for ev in data.get("events", []):
            d = datetime.fromtimestamp(ev["startTimestamp"]).date()
            if d < depuis:
                trop_ancien = True
                continue
            if ev.get("status", {}).get("type") != "finished":
                continue

            st = stats_dans_match(ev["id"], pid)
            ligne = {
                "joueur": nom,
                "joueur_id": pid,
                "date": d,
                "saison": ev.get("season", {}).get("name"),
                "competition": ev["tournament"]["name"],
                "domicile": ev["homeTeam"]["name"],
                "exterieur": ev["awayTeam"]["name"],
                "event_id": ev["id"],
                "compo_dispo": st is not None,
            }
            if st == {}:
                ligne["minutesPlayed"] = 0
                ligne["minutes_source"] = "absent"
            elif st:
                ligne.update(st)
            lignes.append(ligne)

        print(f"{nom} : page {page} traitée, {len(lignes)} matchs retenus")
        if trop_ancien or not data.get("hasNextPage"):
            break

    if not lignes:
        return pd.DataFrame()
    return pd.DataFrame(lignes).sort_values("date")


# ---------------------------------------------------------------------------
# Enregistrement
# ---------------------------------------------------------------------------

def enregistrer(base):
    """Enregistre la base (version Python + version Excel)."""
    base.to_csv(FICHIER_BASE, index=False)
    base.to_csv(FICHIER_EXCEL, index=False, sep=";", decimal=",", encoding="utf-8-sig")


def couverture(base, depuis="2024-07-01", min_matchs=5):
    """Pourcentage de matchs joués avec données physiques, par compétition."""
    jouees = base[(base["minutesPlayed"] > 0) & (pd.to_datetime(base["date"]) >= depuis)].copy()
    jouees["physique_dispo"] = jouees["kilometersCovered"].notna()
    print("Matchs joués depuis", depuis, ":", len(jouees))
    print("Avec données physiques :", round(jouees["physique_dispo"].mean() * 100), "%")
    tab = jouees.groupby("competition")["physique_dispo"].agg(matchs="count", pourcentage="mean")
    tab["pourcentage"] = (tab["pourcentage"] * 100).round(0)
    return tab[tab["matchs"] >= min_matchs].sort_values("matchs", ascending=False)
