"""
Collecte de l'historique des blessures des joueurs du PSG sur Transfermarkt.

Utilisation (dans un notebook ou un terminal, depuis le dossier data_sofascore) :
    import outils_transfermarkt as tm
    tm.maj_blessures()          # effectif actuel + historique des blessures de chaque joueur

Fichiers produits :
    joueurs_transfermarkt.csv   : correspondance nom Sofascore ↔ identifiant Transfermarkt
    blessures_transfermarkt.csv : une ligne par blessure (joueur, saison, blessure, début, fin, jours, matchs manqués)

Transfermarkt n'a pas d'API publique : on lit les pages HTML, lentement (une page toutes les 3 s).
"""

import os
import re
import time
import unicodedata

import pandas as pd
from curl_cffi import requests

SITE = "https://www.transfermarkt.fr"
PSG_TM = 583                                    # identifiant du PSG sur Transfermarkt
FICHIER_JOUEURS = "joueurs_transfermarkt.csv"
FICHIER_BLESSURES = "blessures_transfermarkt.csv"
FICHIER_DEBUG = "_transfermarkt_debug.html"     # dernière page lue, pour comprendre un éventuel souci
PAUSE = 3                                       # secondes entre deux pages

MOIS = {"janv": 1, "jan": 1, "févr": 2, "fevr": 2, "fév": 2, "feb": 2, "mars": 3, "mar": 3, "avr": 4, "apr": 4,
        "mai": 5, "may": 5, "juin": 6, "jun": 6, "juil": 7, "jul": 7, "août": 8, "aout": 8, "aug": 8,
        "sept": 9, "sep": 9, "oct": 10, "nov": 11, "déc": 12, "dec": 12}


def _soupe(html):
    try:
        from bs4 import BeautifulSoup
    except ImportError:
        raise ImportError("Il manque BeautifulSoup : lance « pip install beautifulsoup4 » dans le terminal.")
    return BeautifulSoup(html, "html.parser")


def page(chemin):
    """Télécharge une page de Transfermarkt (avec l'empreinte d'un vrai navigateur)."""
    r = requests.get(SITE + chemin, impersonate="chrome", timeout=30,
                     headers={"Accept-Language": "fr-FR,fr;q=0.9"})
    time.sleep(PAUSE)
    with open(FICHIER_DEBUG, "w", encoding="utf-8") as f:
        f.write(r.text)
    if r.status_code != 200:
        raise RuntimeError(f"Transfermarkt a répondu {r.status_code} pour {chemin}")
    return r.text


def _nfc(x):
    return unicodedata.normalize("NFC", str(x)).strip()


def _sans_accents(x):
    return "".join(c for c in unicodedata.normalize("NFD", str(x)) if unicodedata.category(c) != "Mn").lower().strip()


def date_fr(txt):
    """'20/10/2026', '20.10.2026', '20 oct. 2026' ou 'Oct 20, 2026' → Timestamp (NaT si vide ou '?')."""
    t = str(txt).strip().lower().replace(",", " ").replace(".", " ")
    if not t or t in {"-", "?", "nan"}:
        return pd.NaT
    m = re.match(r"^(\d{1,2})[/\s](\d{1,2})[/\s](\d{4})$", re.sub(r"\s+", " ", t))
    if m:
        return pd.Timestamp(int(m[3]), int(m[2]), int(m[1]))
    morceaux = t.split()
    jour = mois = an = None
    for x in morceaux:
        if x.isdigit():
            if len(x) == 4:
                an = int(x)
            elif jour is None:
                jour = int(x)
        elif mois is None:
            for k, v in MOIS.items():
                if x.startswith(k):
                    mois = v
                    break
    if jour and mois and an:
        return pd.Timestamp(an, mois, jour)
    return pd.NaT


def effectif_tm(saison=None):
    """Joueurs de l'effectif du PSG sur Transfermarkt : nom, identifiant, slug (morceau d'adresse)."""
    if saison is None:
        auj = pd.Timestamp.today()
        saison = auj.year if auj.month >= 7 else auj.year - 1
    s = _soupe(page(f"/paris-saint-germain/kader/verein/{PSG_TM}/saison_id/{saison}"))
    joueurs = {}
    for a in s.select("table.items td.hauptlink a[href*='/profil/spieler/']"):
        m = re.match(r"^/([^/]+)/profil/spieler/(\d+)", a.get("href", ""))
        nom = a.get_text(" ", strip=True)
        if m and nom:
            joueurs[int(m[2])] = {"nom_tm": _nfc(nom), "tm_id": int(m[2]), "slug": m[1]}
    if not joueurs:
        raise RuntimeError(f"Aucun joueur trouvé sur la page de l'effectif (voir {FICHIER_DEBUG}).")
    return pd.DataFrame(joueurs.values())


def blessures_joueur(tm_id, slug, pages_max=10):
    """Historique des blessures d'un joueur (toutes les pages)."""
    lignes, vues = [], set()
    for n in range(1, pages_max + 1):
        s = _soupe(page(f"/{slug}/verletzungen/spieler/{tm_id}" + (f"/page/{n}" if n > 1 else "")))
        tab = s.select_one("table.items")
        if tab is None:
            break
        nouvelles = 0
        for tr in tab.select("tbody > tr"):
            td = [c.get_text(" ", strip=True) for c in tr.find_all("td", recursive=False)]
            if len(td) < 5:
                continue
            cle = tuple(td)
            if cle in vues:
                continue
            vues.add(cle)
            nouvelles += 1
            jours = re.sub(r"\D", "", td[4])
            manques = re.sub(r"\D", "", td[5]) if len(td) > 5 else ""
            lignes.append({"saison": td[0], "blessure": td[1], "debut": date_fr(td[2]), "fin": date_fr(td[3]),
                           "jours": int(jours) if jours else None,
                           "matchs_manques": int(manques) if manques else 0})
        if nouvelles == 0 or not s.select_one("li.tm-pagination__list-item--icon-next-page a"):
            break
    return pd.DataFrame(lignes)


def en_cours(bl, jour=None):
    """Blessure en cours à une date : commencée, et fin inconnue ou pas encore atteinte."""
    jour = pd.Timestamp(jour) if jour is not None else pd.Timestamp.today().normalize()
    debut, fin = pd.to_datetime(bl["debut"]), pd.to_datetime(bl["fin"])
    return (debut <= jour) & (fin.isna() | (fin > jour))


def associer_noms(eff_tm, noms_base):
    """Relie chaque joueur Transfermarkt au nom utilisé dans la base Sofascore (accents et prénoms ignorés)."""
    idx = {_sans_accents(n): n for n in noms_base}
    nom_famille = {}
    for n in noms_base:
        nom_famille.setdefault(_sans_accents(n).split()[-1], []).append(n)
    sortie = []
    for _, j in eff_tm.iterrows():
        k = _sans_accents(j["nom_tm"])
        trouve = idx.get(k)
        if trouve is None:
            cands = nom_famille.get(k.split()[-1], [])
            trouve = cands[0] if len(cands) == 1 else None
        sortie.append(trouve)
    eff_tm = eff_tm.copy()
    eff_tm["joueur"] = sortie
    return eff_tm


def maj_blessures(noms_base=None):
    """Met à jour joueurs_transfermarkt.csv et blessures_transfermarkt.csv pour l'effectif actuel."""
    if noms_base is None and os.path.exists("psg_base_matchs.csv"):
        b = pd.read_csv("psg_base_matchs.csv", usecols=["joueur"])
        noms_base = sorted(set(b["joueur"].map(_nfc)))          # tous les joueurs de la base, partis compris
    eff = effectif_tm()
    print(f"{len(eff)} joueurs dans l'effectif Transfermarkt")
    eff = associer_noms(eff, noms_base or [])
    # correspondances corrigées à la main dans le fichier : on les garde
    if os.path.exists(FICHIER_JOUEURS):
        ancien = pd.read_csv(FICHIER_JOUEURS, sep=";", dtype={"joueur": str})
        manuel = ancien.dropna(subset=["joueur"]).set_index("tm_id")["joueur"]
        eff["joueur"] = [manuel[i] if i in manuel.index else j for i, j in zip(eff["tm_id"], eff["joueur"])]
    eff.to_csv(FICHIER_JOUEURS, sep=";", index=False)
    non_relies = eff[eff["joueur"].isna()]["nom_tm"].tolist()
    if non_relies:
        print("Pas trouvés dans la base Sofascore (à corriger dans joueurs_transfermarkt.csv, colonne joueur) :",
              ", ".join(non_relies))

    toutes = []
    for i, j in enumerate(eff.itertuples(), 1):
        try:
            bl = blessures_joueur(j.tm_id, j.slug)
        except Exception as e:
            print(f"  {j.nom_tm} : erreur ({e})")
            continue
        print(f"  [{i}/{len(eff)}] {j.nom_tm} : {len(bl)} blessure(s)")
        if len(bl):
            bl.insert(0, "joueur", j.joueur if isinstance(j.joueur, str) else j.nom_tm)
            bl.insert(1, "tm_id", j.tm_id)
            toutes.append(bl)
    if not toutes:
        print("Aucune blessure récupérée : regarde", FICHIER_DEBUG)
        return None
    res = pd.concat(toutes, ignore_index=True)
    res["en_cours"] = en_cours(res)
    res.to_csv(FICHIER_BLESSURES, sep=";", index=False, date_format="%Y-%m-%d")
    print(f"{len(res)} blessures enregistrées dans {FICHIER_BLESSURES} "
          f"({int(res['en_cours'].sum())} en cours)")
    return res
