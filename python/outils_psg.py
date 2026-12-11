"""
Communiqués médicaux du PSG (psg.fr) : qui est indisponible avant chaque match, d'après le club lui-même.

Utilisation (notebook du dossier data_sofascore) :
    import outils_psg as p
    p.maj_points_medicaux()          # récupère les nouveaux communiqués (fil RSS + plan du site)
    p.indisponibles("2026-12-05")    # joueurs cités dans le(s) dernier(s) point(s) médical(aux) avant cette date

Fichiers produits :
    points_medicaux.csv   : un communiqué par ligne (url, date, titre, texte)
    mentions_medicales.csv: une ligne par joueur cité (date, joueur, phrase, statut)
"""
import html as html_lib
import os
import re
import time
import unicodedata

import pandas as pd
from curl_cffi import requests

SITE = "https://www.psg.fr"
RSS = "https://api.psg.fr/football-masculin/"
FICHIER_COMMUNIQUES = "points_medicaux.csv"
FICHIER_MENTIONS = "mentions_medicales.csv"
DEBUG = "_psg_debug"
PAUSE = 1.5
MOTS_URL = re.compile(r"/content/[^\"'<>\s]*(point-medical|communique-medical|le-point-medical|rapport-medical)[^\"'<>\s]*")


def page(url):
    r = requests.get(url if url.startswith("http") else SITE + url, impersonate="chrome", timeout=30,
                     headers={"Accept-Language": "fr-FR,fr;q=0.9"})
    time.sleep(PAUSE)
    return r.status_code, r.text


def _sans_accents(x):
    return "".join(c for c in unicodedata.normalize("NFD", str(x)) if unicodedata.category(c) != "Mn").lower()


# ---------------------------------------------------------------- trouver les communiqués
def urls_rss():
    code, xml = page(RSS)
    os.makedirs(DEBUG, exist_ok=True)
    open(f"{DEBUG}/rss.xml", "w", encoding="utf-8").write(xml)
    urls = set()
    for item in re.findall(r"<item>(.*?)</item>", xml, flags=re.S):
        lien = re.search(r"<link>(.*?)</link>", item, flags=re.S)
        titre = re.search(r"<title>(.*?)</title>", item, flags=re.S)
        t = _sans_accents(html_lib.unescape(titre.group(1))) if titre else ""
        if lien and ("medical" in t or MOTS_URL.search(lien.group(1))):
            urls.add(lien.group(1).strip().replace("https://www.psg.fr", ""))
    return urls


def urls_plan_du_site(max_fichiers=40):
    """Parcourt sitemap.xml (et ses sous-plans) pour retrouver les anciens communiqués."""
    urls, a_lire, lus = set(), [SITE + "/sitemap.xml"], 0
    while a_lire and lus < max_fichiers:
        code, xml = page(a_lire.pop(0))
        lus += 1
        if code != 200:
            continue
        for loc in re.findall(r"<loc>(.*?)</loc>", xml):
            loc = loc.strip()
            if loc.endswith(".xml") or "sitemap" in loc.split("/")[-1]:
                a_lire.append(loc)
            elif MOTS_URL.search(loc) and "/en/" not in loc and "/es/" not in loc and "/pt/" not in loc:
                urls.add(loc.replace("https://www.psg.fr", ""))
    return urls


# ---------------------------------------------------------------- lire un communiqué
def lire_communique(url):
    code, h = page(url)
    if code != 200:
        return None
    date = re.search(r'"datePublished":"([^"]+)"', h)
    titre = re.search(r"<title>(.*?)</title>", h, flags=re.S)
    # le texte est dans les paragraphes « richtext » (bloc rendu par le serveur)
    blocs = re.findall(r'<div class="richtext[^"]*">(.*?)</div>', h, flags=re.S)
    paras = []
    for b in blocs:
        for p in re.findall(r"<p[^>]*>(.*?)</p>", b, flags=re.S):
            t = html_lib.unescape(re.sub(r"<[^>]+>", "", p)).strip(" -–•\n\t")
            if t:
                paras.append(t)
    return {"url": url, "date": date.group(1)[:19] if date else None,
            "titre": html_lib.unescape(titre.group(1)).strip() if titre else "", "texte": "\n".join(paras)}


# ---------------------------------------------------------------- qui est cité, avec quel statut
REGLES_STATUT = [  # (statut, motifs), dans l'ordre de priorité ; texte sans accents
    ("disponible", [r"(reprend|repris|retrouve|reintegre)[^.]{0,40}(avec le groupe|collectif|le groupe)",
                    r"est apte", r"s'entraine avec le groupe", r"de retour a l'entrainement collectif"]),
    ("incertain", [r"incertain", r"sera evalue", r"a evaluer", r"en fonction de"]),
    ("indisponible", [r"soins", r"protocole", r"individuel", r"indisponible", r"reeducation", r"repos", r"chirurg",
                      r"opere", r"malade", r"forfait", r"absent", r"lesion", r"entorse", r"blessure", r"gene",
                      r"suspendu", r"quitter"]),
]


def statut_phrase(phrase):
    t = _sans_accents(phrase).replace("’", "'")
    for statut, motifs in REGLES_STATUT:
        if any(re.search(m, t) for m in motifs):
            return statut
    return "indisponible"


def joueurs_cites(texte, noms):
    """(joueur, phrase, statut) pour chaque joueur de la liste cité dans le communiqué."""
    res = []
    for phrase in texte.split("\n"):
        p = _sans_accents(phrase)
        for nom in noms:
            n = _sans_accents(nom)
            nom_famille = n.split(" ", 1)[-1] if " " in n else n
            if n in p or re.search(r"\b" + re.escape(nom_famille) + r"\b", p):
                res.append((nom, phrase, statut_phrase(phrase)))
    return res


def maj_points_medicaux(noms=None, historique=False):
    """Ajoute les nouveaux communiqués. historique=True parcourt aussi le plan du site (plus long, une fois)."""
    if noms is None:
        b = pd.read_csv("psg_base_matchs.csv", usecols=["joueur"])
        noms = sorted(set(b["joueur"].map(lambda x: unicodedata.normalize("NFC", str(x)))))
    deja = pd.read_csv(FICHIER_COMMUNIQUES, sep=";") if os.path.exists(FICHIER_COMMUNIQUES) else \
        pd.DataFrame(columns=["url", "date", "titre", "texte"])
    urls = urls_rss()
    print(f"Fil RSS : {len(urls)} communiqué(s) médical(aux)")
    if historique:
        plan = urls_plan_du_site()
        print(f"Plan du site : {len(plan)} communiqué(s) médical(aux)")
        urls |= plan
    nouveaux = [u for u in sorted(urls) if u not in set(deja["url"])]
    lignes = []
    for i, u in enumerate(nouveaux, 1):
        c = lire_communique(u)
        if c and c["texte"]:
            lignes.append(c)
        print(f"  [{i}/{len(nouveaux)}] {u} : {'ok' if c and c['texte'] else 'texte introuvable'}")
    tout = pd.concat([deja, pd.DataFrame(lignes)], ignore_index=True).drop_duplicates("url")
    tout = tout.sort_values("date")
    tout.to_csv(FICHIER_COMMUNIQUES, sep=";", index=False)
    mentions = [{"date": c["date"], "url": c["url"], "general": est_general(c["titre"]), "joueur": j,
                 "phrase": ph, "statut": s}
                for _, c in tout.iterrows() for j, ph, s in joueurs_cites(str(c["texte"]), noms)]
    pd.DataFrame(mentions).to_csv(FICHIER_MENTIONS, sep=";", index=False)
    print(f"{len(tout)} communiqués enregistrés ({len(lignes)} nouveaux), {len(mentions)} mentions de joueurs.")
    return tout


AUTRES_EQUIPES = re.compile(r"feminin|women|handball|judo|esport|formation|u19|jeunes")
EXPIRATION_J = 21        # une mention non renouvelée depuis 3 semaines n'est plus prise en compte


def est_general(titre):
    """Point médical d'avant-match (liste complète) ou communiqué ponctuel sur un ou deux joueurs."""
    t = _sans_accents(titre)
    return "avant" in t and "concernant" not in t


def etat_medical(date_match):
    """
    État de chaque joueur avant un match, en rejouant les communiqués dans l'ordre :
    - un communiqué ponctuel (« concernant X », « après tel match ») ne change que les joueurs cités ;
    - un point médical d'avant-match donne la liste complète : un joueur qui n'y figure plus est rétabli.
    """
    cols = ["joueur", "statut", "phrase", "date", "depuis"]
    if not os.path.exists(FICHIER_COMMUNIQUES):
        return pd.DataFrame(columns=cols)
    com = pd.read_csv(FICHIER_COMMUNIQUES, sep=";", parse_dates=["date"]).sort_values("date")
    men = pd.read_csv(FICHIER_MENTIONS, sep=";", parse_dates=["date"]) if os.path.exists(FICHIER_MENTIONS) else \
        pd.DataFrame(columns=["url", "joueur", "phrase", "statut"])
    D = pd.Timestamp(date_match)
    com = com[~com["url"].str.contains(AUTRES_EQUIPES)]          # football masculin seulement
    etat = {}
    for _, c in com[com["date"] < D].iterrows():
        cites = men[men["url"] == c["url"]]
        if est_general(c["titre"]):
            for j in [j for j in etat if j not in set(cites["joueur"])]:
                etat.pop(j)
        for _, x in cites.iterrows():
            if x["statut"] == "disponible":
                etat.pop(x["joueur"], None)
            else:
                depuis = etat.get(x["joueur"], {}).get("depuis", c["date"])
                etat[x["joueur"]] = {"joueur": x["joueur"], "statut": x["statut"], "phrase": x["phrase"],
                                     "date": c["date"], "depuis": depuis}
    etat = {j: e for j, e in etat.items() if (D - e["date"]).days <= EXPIRATION_J}
    return pd.DataFrame(list(etat.values()), columns=cols)


def indisponibles(date_match, date_match_precedent=None):
    """Joueurs indisponibles ou incertains avant un match, d'après les communiqués du club."""
    return etat_medical(date_match)


def episodes():
    """
    Périodes d'indisponibilité d'après les communiqués (joueur, blessure, debut, fin ; fin vide = en cours),
    en rejouant tous les communiqués du football masculin dans l'ordre.
    """
    cols = ["joueur", "blessure", "debut", "fin"]
    if not os.path.exists(FICHIER_COMMUNIQUES):
        return pd.DataFrame(columns=cols)
    com = pd.read_csv(FICHIER_COMMUNIQUES, sep=";", parse_dates=["date"]).sort_values("date")
    com = com[~com["url"].str.contains(AUTRES_EQUIPES)]
    men = pd.read_csv(FICHIER_MENTIONS, sep=";")
    ouverts, fermes = {}, []

    def fermer(j, fin):
        e = ouverts.pop(j)
        fermes.append({**e, "fin": fin})

    for _, c in com.iterrows():
        # mentions trop anciennes : on clôt l'épisode peu après la dernière mention
        for j in [j for j, e in ouverts.items() if (c["date"] - e["derniere"]).days > EXPIRATION_J]:
            fermer(j, ouverts[j]["derniere"] + pd.Timedelta(days=3))
        cites = men[men["url"] == c["url"]]
        if est_general(c["titre"]):
            for j in [j for j in ouverts if j not in set(cites["joueur"])]:
                fermer(j, c["date"])
        for _, x in cites.iterrows():
            if x["statut"] == "disponible":
                if x["joueur"] in ouverts:
                    fermer(x["joueur"], c["date"])
            elif x["joueur"] in ouverts:
                ouverts[x["joueur"]]["derniere"] = c["date"]
            else:
                ouverts[x["joueur"]] = {"joueur": x["joueur"], "blessure": x["phrase"], "debut": c["date"],
                                        "derniere": c["date"]}
    aujourd_hui = pd.Timestamp.today()
    for j in list(ouverts):
        e = ouverts[j]
        if (aujourd_hui - e["derniere"]).days > EXPIRATION_J:
            fermer(j, e["derniere"] + pd.Timedelta(days=3))
        else:
            fermer(j, pd.NaT)
    ep = pd.DataFrame(fermes, columns=cols + ["derniere"]).drop(columns="derniere")
    ep["source"] = "PSG"
    return ep


def blessures_combinees(fichier_tm="blessures_transfermarkt.csv", duree_longue_j=28):
    """
    Communiqués du PSG (source principale, à jour avant chaque match) + longues blessures Transfermarkt
    (au moins 4 semaines ou date de retour inconnue), que le club ne répète pas toujours dans ses points médicaux.
    Même format que blessures_transfermarkt.csv : joueur, blessure, debut, fin.
    """
    ep = episodes()
    if os.path.exists(fichier_tm):
        tm = pd.read_csv(fichier_tm, sep=";")
        tm["debut"], tm["fin"] = pd.to_datetime(tm["debut"]), pd.to_datetime(tm["fin"])
        auj = pd.Timestamp.today().normalize()
        # longues blessures seulement : 4 semaines ou plus (ou en cours depuis plus de 4 semaines) ;
        # les absences courtes et les retours viennent des communiqués du club, plus à jour
        longues = tm[((tm["fin"] - tm["debut"]).dt.days >= duree_longue_j)
                     | (tm["fin"].isna() & ((auj - tm["debut"]).dt.days >= duree_longue_j))]
        longues = longues[["joueur", "blessure", "debut", "fin"]].assign(source="Transfermarkt")
        ep = pd.concat([ep, longues], ignore_index=True)
    ep["joueur"] = ep["joueur"].map(lambda x: unicodedata.normalize("NFC", str(x)))
    return ep
